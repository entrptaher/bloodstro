#!/usr/bin/env bash
# The final benchmark in one command, for an idle machine:
#   bench/final.sh                 full run (about 1 to 1.5 h): both twins from a clean `git archive HEAD` checkout
#   bench/final.sh --quick         dry run on the tiny fixture (bench/fixture/tiny), short runs, gates never wait;
#                                  proves the pipeline end to end, its numbers mean nothing
#   bench/final.sh --write-demo    also copy results/bench.json into both sites' src/data/bench.json
#   bench/final.sh --track stock|tuned|both   (default both) which Astro track(s) to run, each with its own result JSON
# Tracks (ZERO-GAPS #44, #45): 'stock' = Bloodstro against stock Astro (A1 Node) and the competitor variants A2..A6 (Bun build, Bun runtime,
# community adapter, `bun build --compile`, Bun static, `--compile --aot` with --trim/--minify/--aot-order); results/final.json, bench.json,
# bench.md. 'tuned' = Bloodstro against the tuned Astro deployment (bench/astro-tuned/README.md: clusters on Node 24 / Bun 1.5 / Bun AOT,
# precompressed static); results/final-tuned.json, bench-tuned.json, bench-tuned.md. results/SCOREBOARD.md has one section per track and
# every row is Bloodstro against the best Astro of that track. Bun: BUN=~/.bun/bin/bun (1.5.x, `bun --version` is recorded in the JSON).
# Steps: refuse unless the machine is idle (1-min load <= 0.5, no other agent's builds, tests, servers or build locks);
# snapshot HEAD into work/head; build the bloodstro CLI from that snapshot; run final.py (cold/warm/edit builds with
# wall, CPU and peak RSS; SSR time to ready, first byte p50/p95, latency and RSS under load with wrk and oha; deploy size
# with and without precompressed copies; per-page HTML/CSS/JS/wasm weight in Chromium; dev edit-to-served);
# render RESULTS.md (render.py); write results/bench.json + results/bench.md (export.py).
# Exit status: non-zero when the machine is not idle (2), a tool is missing (2), or a correctness check fails.
# Tunables (env): RUNS BUILD_RUNS DUR WARM DEV_RUNS, ONLY=astro|bloodstro, SKIP=build,dev,static,ssr,weight,lighthouse,variants.
# Competitors: Astro on Node (A1) plus, from astro_variants.py, Astro built with Bun (A2), the node adapter and @nurodev/astro-bun on the Bun
# runtime (A3), `bun build --compile` with and without --minify --bytecode (A4) and the static build on Bun.serve (A5); export.py scores
# Bloodstro against the best of them per row.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
cd "$HERE"
export PATH="$HOME/.blood/bin:$PATH:/usr/sbin"
export BUN="${BUN:-$HOME/.bun/bin/bun}"
export BENCH_PORT_ASTRO="${BENCH_PORT_ASTRO:-4500}" BENCH_PORT_BLOOD="${BENCH_PORT_BLOOD:-4505}"
QUICK=0; WRITE_DEMO=0; TRACKS="stock tuned"
while [ $# -gt 0 ]; do
  a="$1"; shift
  case "$a" in
    --quick) QUICK=1 ;;
    --track|--tracks) case "${1:-}" in stock) TRACKS=stock ;; tuned) TRACKS=tuned ;; both) TRACKS="stock tuned" ;; *) echo "--track(s) needs stock, tuned or both" >&2; exit 2 ;; esac; shift ;;
    --write-demo) WRITE_DEMO=1 ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "unknown argument: $a" >&2; exit 2 ;;
  esac
done

# ---------------------------------------------------------------- idle machine check
busy=""
load1=$(cut -d' ' -f1 /proc/loadavg)
awk "BEGIN{exit !($load1 > 0.5)}" && busy="$busy\n  1-min load average is $load1 (must be <= 0.5)"
# other agents' heavy work: compiles, tests, conformance, dev/preview servers, browsers, package installs
others=$(ps -eo pid=,ppid=,args= | awk -v me=$$ '
  $1 == me || $2 == me { next }
  /blood (build|test|check)|bloodstro (build|dev|preview|check)|dist\/server( |$)|bin\/site( |$)|astro (build|dev|preview)|npm (ci|install|run)|e2e\.sh|test\.sh|conformance\/run|run\.py|chrome|playwright|esbuild|tailwindcss|wrk |oha / { print }' \
  | grep -v -e "awk -v me" -e "final.sh" | head -10)
[ -n "$others" ] && busy="$busy\n  other processes are running:\n$(echo "$others" | sed 's/^/    /')"
for l in /tmp/bloodstro-build.lock /tmp/bloodstro-build.1.lock /tmp/bloodstro-build.2.lock; do
  [ -e "$l" ] || continue
  if ! flock -n "$l" true 2>/dev/null; then busy="$busy\n  build lock $l is held (an agent is building)"; fi
done
if [ -n "$busy" ]; then
  if [ $QUICK = 1 ]; then
    printf "note: a full run would refuse now:%b\n(--quick continues anyway)\n" "$busy" >&2
  else
    printf "refusing to benchmark, the machine is not idle:%b\nStop the other agents and wait until the load settles.\n" "$busy" >&2
    exit 2
  fi
fi

# ---------------------------------------------------------------- tools
mkdir -p results work tools
if [ ! -x tools/oha ]; then
  curl -sSfL -o tools/oha https://github.com/hatoo/oha/releases/download/v1.17.0/oha-linux-amd64 && chmod +x tools/oha || { echo "cannot install oha" >&2; exit 2; }
fi
# Bun (the Astro competitors A2..A6 and the tuned track): Bun 1.5 from ~/.bun/bin/bun (A6 needs `bun build --compile --aot`, new in 1.5);
# the system bun may be older. BUN=/path overrides; without 1.5 the Bun variants are left out of the run, never silently run on an old bun.
export BUN_HOME="${BUN_HOME:-$HOME/.cache/bs-perf/bun}"
if [ -z "${BUN:-}" ]; then
  if [ -x "$HOME/.bun/bin/bun" ]; then BUN="$HOME/.bun/bin/bun"; else BUN=$(command -v bun || true); [ -n "$BUN" ] || BUN="$BUN_HOME/bin/bun"; fi
fi
export BUN
if [ ! -x "$BUN" ]; then
  mkdir -p "$BUN_HOME/bin" && curl -sSfL -o "$BUN_HOME/bun.zip" https://github.com/oven-sh/bun/releases/latest/download/bun-linux-x64.zip \
    && (cd "$BUN_HOME" && unzip -qo bun.zip && mv bun-linux-x64/bun bin/bun && chmod +x bin/bun && rm -rf bun.zip bun-linux-x64) \
    || { echo "cannot install bun (set SKIP=variants to leave the Bun competitors out)" >&2; [[ ",${SKIP:-}," == *,variants,* ]] || exit 2; }
fi
BUN_VERSION=$("$BUN" --version 2>/dev/null || echo none)
echo "bun $BUN_VERSION ($BUN)" >&2
case "$BUN_VERSION" in 1.[5-9]*|[2-9].*) ;; *) echo "bun $BUN_VERSION has no --aot (needs 1.5+); A6 and the tuned Bun AOT variants will report a failure" >&2 ;; esac
# Node 24 for the tuned track's Node cluster (the build still runs on the system node, like A1)
export NODE24="${NODE24:-$HOME/.cache/bs-perf/node24/node_modules/.bin/node}"
if [ ! -x "$NODE24" ] && [[ " $TRACKS " == *" tuned "* ]]; then
  npm install --prefix "$HOME/.cache/bs-perf/node24" --no-audit --no-fund --silent node@24 >/dev/null 2>&1 || echo "note: could not install node@24; the tuned Node variant runs on $(node -v)" >&2
fi
for t in nginx wrk node taskset curl rsync python3 blood git flock unzip; do command -v $t >/dev/null || { echo "missing tool: $t" >&2; exit 2; }; done
[ -d node_modules/playwright ] || npm ci --silent
[ -d "$ROOT/astro-compare/node_modules/astro" ] || (cd "$ROOT/astro-compare" && npm ci --silent)

# ---------------------------------------------------------------- clean HEAD snapshot + CLI from it
export BENCH_WORK="${BENCH_WORK:-$HERE/work}"
mkdir -p "$BENCH_WORK"
SRC_REV="${BENCH_SRC_REV:-HEAD}"
REV=$(git -C "$ROOT" rev-parse --short "$SRC_REV")
DIRTY=$(git -C "$ROOT" status --porcelain -- bloodstro bloodstro-demo astro-compare | wc -l)
echo "benchmarking $SRC_REV ($REV) (working tree has $DIRTY uncommitted changes in the benchmarked dirs; they are not measured)" >&2
H="$BENCH_WORK/head"
rm -rf "$H"; mkdir -p "$H"
git -C "$ROOT" archive "$SRC_REV" bloodstro bloodstro-demo astro-compare bench/proof | tar -x -C "$H" || { echo "git archive failed" >&2; exit 2; }
# built assets git does not track (extras/scripts/build-assets.sh output)
[ -d "$ROOT/bloodstro/extras/assets/dist" ] && rsync -a "$ROOT/bloodstro/extras/assets/dist/" "$H/bloodstro/extras/assets/dist/"
if [ -n "${BLOODSTRO_PREBUILT:-}" ]; then
  mkdir -p "$H/bloodstro/cli/out"
  cp -a "$BLOODSTRO_PREBUILT" "$H/bloodstro/cli/out/bloodstro"
  [ -d "$(dirname "$BLOODSTRO_PREBUILT")/seed" ] && cp -a "$(dirname "$BLOODSTRO_PREBUILT")/seed" "$H/bloodstro/cli/out/seed"
  echo "using prebuilt bloodstro CLI from $BLOODSTRO_PREBUILT" >&2
else
  echo "building the bloodstro CLI from the snapshot" >&2
  BS_WS="$BENCH_WORK/cli-ws" nice -n 0 bash "$H/bloodstro/cli/scripts/build.sh" > "$BENCH_WORK/cli-build.log" 2>&1 \
    || { tail -20 "$BENCH_WORK/cli-build.log" >&2; echo "CLI build failed" >&2; exit 2; }
fi
export BLOODSTRO="$H/bloodstro/cli/out/bloodstro" BLOODSTRO_HOME="$H/bloodstro" BENCH_SRC="$H" BENCH_REV="$REV"
# the seed is part of the toolchain install (cli/scripts/seed.sh), built from the same snapshot
if [ -d "$H/bloodstro/cli/out/seed" ] && [ -n "${BLOODSTRO_PREBUILT:-}" ]; then
  echo "using prebuilt seed from $BLOODSTRO_PREBUILT" >&2
else
  echo "building the seed from the snapshot" >&2
  BLOODSTRO_SEED="$H/bloodstro/cli/out/seed" NO_USER_SEED=1 bash "$H/bloodstro/cli/scripts/seed.sh" > "$BENCH_WORK/seed.log" 2>&1 \
    || { tail -20 "$BENCH_WORK/seed.log" >&2; echo "seed build failed" >&2; exit 2; }
fi
export BLOODSTRO_SEED="$H/bloodstro/cli/out/seed"

if [ $QUICK = 1 ]; then
  export QUICK=1 BENCH_DRY=1 BENCH_FIXTURE="$HERE/fixture/tiny" SKIP="${SKIP:-lighthouse}"
fi

# ---------------------------------------------------------------- measure, render, export
# a quick run writes results/final*.json and bench*.json in place, then copies quick-*.json aside; keep any real full-run files
BACKUP="$BENCH_WORK/quick-prev-results"
rm -rf "$BACKUP"; mkdir -p "$BACKUP"
for f in results/final.json results/final-tuned.json results/bench.json results/bench-tuned.json results/bench.md results/bench-tuned.md RESULTS.md RESULTS-tuned.md results/SCOREBOARD.md; do
  [ -e "$f" ] && cp -a "$f" "$BACKUP/" || true
done
rc=0
for T in $TRACKS; do
  echo "=== track: $T ===" >&2
  TRACK=$T python3 final.py; r=$?
  [ $rc = 0 ] && rc=$r
  if [ $T = tuned ]; then SUF=-tuned; else SUF=; fi
  python3 render.py "results/final$SUF.json" "RESULTS$SUF.md" || rc=$((rc==0 ? 3 : rc))
  TRACK=$T python3 export.py $([ $WRITE_DEMO = 1 ] && echo --write-demo) || rc=$((rc==0 ? 4 : rc))
done
python3 scoreboard.py $([ $QUICK = 1 ] && echo "--quick-note" "QUICK RUN on the tiny fixture, 2 s loads, NOT an idle machine: the numbers mean nothing, only the pipeline is proven") || rc=$((rc==0 ? 5 : rc))
if [ $QUICK = 1 ]; then
  # the quick run's output is kept under results/quick-*.json, marked not idle (load average and busy processes recorded)
  python3 - "$REV" "$load1" <<'PY'
import json, sys, time, os
rev, load1 = sys.argv[1], sys.argv[2]
stamp = time.strftime('%Y%m%d-%H%M', time.gmtime())
for name, fin in (('stock', 'final.json'), ('tuned', 'final-tuned.json')):
    p = f'results/{fin}'
    if not os.path.exists(p):
        continue
    R = json.load(open(p))
    R['run'] = {'quick': True, 'idle_machine': False, 'load1_at_start': load1, 'head': rev, 'note': 'dry run on the tiny fixture at low load, 2 s per load test, other agents active: numbers are not measurements'}
    json.dump(R, open(f'results/quick-{name}-{stamp}.json', 'w'), indent=1)
    print(f'wrote results/quick-{name}-{stamp}.json')
PY
  cp results/SCOREBOARD.md "results/quick-scoreboard-$(date -u +%Y%m%d-%H%M).md"
  # restore whatever full-run outputs existed before --quick (quick-*.json files stay in results/)
  for f in results/final.json results/final-tuned.json results/bench.json results/bench-tuned.json results/bench.md results/bench-tuned.md RESULTS.md RESULTS-tuned.md results/SCOREBOARD.md; do
    bn=$(basename "$f")
    if [ -e "$BACKUP/$bn" ]; then cp -a "$BACKUP/$bn" "$f"; else rm -f "$f"; fi
  done
fi
echo "final.sh exit status: $rc (results/final.json, final-tuned.json, SCOREBOARD.md, RESULTS.md, results/bench.json, results/bench.md)"
exit $rc
