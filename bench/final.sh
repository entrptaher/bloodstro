#!/usr/bin/env bash
# The final benchmark in one command, for an idle machine:
#   bench/final.sh                 full run (about 1 to 1.5 h): both twins from a clean `git archive HEAD` checkout
#   bench/final.sh --quick         dry run on the tiny fixture (bench/fixture/tiny), short runs, gates never wait;
#                                  proves the pipeline end to end, its numbers mean nothing
#   bench/final.sh --write-demo    also copy results/bench.json into both sites' src/data/bench.json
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
export PATH="$HOME/.blood/bin:$PATH"
QUICK=0; WRITE_DEMO=0
for a in "$@"; do
  case "$a" in
    --quick) QUICK=1 ;;
    --write-demo) WRITE_DEMO=1 ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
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
# Bun (the Astro competitors A2..A5, astro_variants.py): installed per user from the official release, nothing outside BUN_HOME is touched
# A system-wide bun (command -v bun, e.g. /usr/local/bin/bun on the 16-core machine) is used as is; BUN=/path overrides.
export BUN_HOME="${BUN_HOME:-$HOME/.cache/bs-perf/bun}"
if [ -z "${BUN:-}" ]; then BUN=$(command -v bun || true); [ -n "$BUN" ] || BUN="$BUN_HOME/bin/bun"; fi
export BUN
if [ ! -x "$BUN" ]; then
  mkdir -p "$BUN_HOME/bin" && curl -sSfL -o "$BUN_HOME/bun.zip" https://github.com/oven-sh/bun/releases/latest/download/bun-linux-x64.zip \
    && (cd "$BUN_HOME" && unzip -qo bun.zip && mv bun-linux-x64/bun bin/bun && chmod +x bin/bun && rm -rf bun.zip bun-linux-x64) \
    || { echo "cannot install bun (set SKIP=variants to leave the Bun competitors out)" >&2; [[ ",${SKIP:-}," == *,variants,* ]] || exit 2; }
fi
for t in nginx wrk node taskset curl rsync python3 blood git flock unzip; do command -v $t >/dev/null || { echo "missing tool: $t" >&2; exit 2; }; done
[ -d node_modules/playwright ] || npm ci --silent
[ -d "$ROOT/astro-compare/node_modules/astro" ] || (cd "$ROOT/astro-compare" && npm ci --silent)

# ---------------------------------------------------------------- clean HEAD snapshot + CLI from it
REV=$(git -C "$ROOT" rev-parse --short HEAD)
DIRTY=$(git -C "$ROOT" status --porcelain -- bloodstro bloodstro-demo astro-compare | wc -l)
echo "benchmarking HEAD $REV (working tree has $DIRTY uncommitted changes in the benchmarked dirs; they are not measured)" >&2
H="$HERE/work/head"
rm -rf "$H"; mkdir -p "$H"
git -C "$ROOT" archive HEAD bloodstro bloodstro-demo astro-compare bench/proof | tar -x -C "$H" || { echo "git archive failed" >&2; exit 2; }
# built assets git does not track (extras/scripts/build-assets.sh output)
[ -d "$ROOT/bloodstro/extras/assets/dist" ] && rsync -a "$ROOT/bloodstro/extras/assets/dist/" "$H/bloodstro/extras/assets/dist/"
echo "building the bloodstro CLI from the snapshot" >&2
BS_WS="$HERE/work/cli-ws" nice -n 0 bash "$H/bloodstro/cli/scripts/build.sh" > "$HERE/work/cli-build.log" 2>&1 \
  || { tail -20 "$HERE/work/cli-build.log" >&2; echo "CLI build failed" >&2; exit 2; }
export BLOODSTRO="$H/bloodstro/cli/out/bloodstro" BLOODSTRO_HOME="$H/bloodstro" BENCH_SRC="$H" BENCH_REV="$REV"
# the seed is part of the toolchain install (cli/scripts/seed.sh), built from the same snapshot
echo "building the seed from the snapshot" >&2
BLOODSTRO_SEED="$H/bloodstro/cli/out/seed" NO_USER_SEED=1 bash "$H/bloodstro/cli/scripts/seed.sh" > "$HERE/work/seed.log" 2>&1 \
  || { tail -20 "$HERE/work/seed.log" >&2; echo "seed build failed" >&2; exit 2; }
export BLOODSTRO_SEED="$H/bloodstro/cli/out/seed"

if [ $QUICK = 1 ]; then
  export QUICK=1 BENCH_DRY=1 BENCH_FIXTURE="$HERE/fixture/tiny" SKIP="${SKIP:-lighthouse}"
fi

# ---------------------------------------------------------------- measure, render, export
python3 final.py; rc=$?
python3 render.py || rc=$((rc==0 ? 3 : rc))
python3 export.py $([ $WRITE_DEMO = 1 ] && echo --write-demo) || rc=$((rc==0 ? 4 : rc))
echo "final.sh exit status: $rc (results/final.json, RESULTS.md, results/bench.json, results/bench.md)"
exit $rc
