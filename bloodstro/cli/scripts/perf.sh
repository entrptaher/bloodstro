#!/usr/bin/env bash
# Cold-build profile like bench/final.py: private copy of bloodstro-demo, private BLOODSTRO_STORE and XDG_CACHE_HOME
# (only downloaded `pkgs` are kept). Prints user+sys CPU, max RSS and wall, plus the load average.
# usage: perf.sh [cold|warm|edit|textedit|sizes|units] [workdir]   (env BS=bloodstro binary, BLOODSTRO_HOME=framework tree, SITE=project)
# sizes: generate a demo snapshot with sync, measure site/**/*.blood, and test the regression ceilings.
# units: also profile blood check per source file. UNIT_FILES=site/routes.blood,site/main.blood selects a subset.
# Both modes write W/units.tsv. The default 120/16 KiB optimization budgets are checked separately.
# edit appends a comment as in the original benchmark. textedit changes the About heading,
# then checks the rendered demo contains the new text. Both modes reuse the previous cold run.
# devedit: what a user feels in `bloodstro dev` (bench/SCOREBOARD.md row 14, same method as cli/scripts/devedit.sh): start
# dev on the project, change the <h1> text of about.bstro ${EDITS:-4} times and time each edit until the new text is
# served; over budget when the slowest edit > ${EDIT_BUDGET:-0.5} s. Sets up a fresh site like cold (dev starts cold too).
# devstart: bench/SCOREBOARD.md row 15 like bench/run.py: ${RUNS:-3} cold starts of `bloodstro dev` (project cache, store
# and blood cache removed before each, downloaded pkgs kept, the seed as configured) timed from spawn to the first 200 on
# /, then one restart with unchanged sources; over budget when the median cold start > ${START_BUDGET:-3} s.
# phases: docs/PARITY_PLAN.md L131 bench page: a cold build and a one-page edit rebuild of the demo and of its Astro
# 7.5.3 twin (private copy of astro-compare at HEAD, node_modules hard-linked), each under phasemon.py (CPU and RSS per
# phase); writes ${PHASES_OUT:-<framework>/cli/BUILD_PHASES.md} and .json via phases_page.py. Not a budget check.
# Exits 1 when the build is over budget (docs/PARITY_PLAN.md build budgets): cold user+sys CPU > ${CPU_BUDGET:-5} s or
# peak RSS > ${RSS_BUDGET_MB:-450} MB; edit/warm wall > ${EDIT_BUDGET:-0.5} s; disk (store + blood cache without package
# sources + the project's .bloodstro) > ${DISK_BUDGET_MB:-600} MB. BUDGET=0 only reports.
# The old CLI kept island and lock caches next to the store, so the store lives in $W/cache/store and cold removes $W/cache.
set -eu
export PATH=$HOME/.blood/bin:$PATH
FW=$(cd "$(dirname "$0")/../.." && pwd)
BS=${BS:-$FW/cli/out/bloodstro}
mode=${1:-cold}
W=${2:-$HOME/.cache/bs-build/perf}
SITE=${SITE:-}   # default: bloodstro-demo as committed at HEAD (uncommitted changes are not measured)
mkdir -p "$W"
if [ "$mode" = sizes ] || [ "$mode" = units ]; then
  set -o pipefail
  W=$(cd "$W" && pwd)
  R=$(mktemp -d "$W/generated.XXXXXX")
  trap 'rm -rf -- "$R"' EXIT
  mkdir -p "$R/site" "$R/helper" "$R/checks"
  export BLOODSTRO_HOME=${BLOODSTRO_HOME:-$FW} BLOODSTRO_STORE="$R/store" BLOOD_JOBS=${BLOOD_JOBS:-1}
  command -v esbuild >/dev/null || export ESBUILD=${ESBUILD:-$(ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)}
  if [ -n "$SITE" ]; then
    rsync -a --exclude dist --exclude .bloodstro --exclude .ssr "$SITE/" "$R/site/"
  else
    REPO=${REPO:-$(cd "$FW/.." && pwd)}
    REV=$(git -C "$REPO" rev-parse HEAD)
    echo "demo revision $REV"
    git -C "$REPO" archive "$REV" bloodstro-demo | tar -x -C "$R/site" --strip-components=1
  fi
  (cd "$R/site" && "$BS" sync)
  export DEMO_GEN="$R/site/.bloodstro/gen"
  selected=""
  if [ "$mode" = units ]; then
    selected=${UNIT_FILES:-all}
    (cd "$DEMO_GEN" && blood pkg lock --offline)
  fi
  cp -r "$FW/cli/scripts/units/src" "$FW/cli/scripts/units/package.blood" "$R/helper/"
  cd "$R/helper"
  blood --db "$W/unit-helper-db" run bloodstro.unit_report.main -- "$DEMO_GEN" "$R/checks" "$selected" >"$R/units.tsv" || {
    cat "$R/units.tsv" >&2
    exit 2
  }
  mv "$R/units.tsv" "$W/units.tsv"
  echo "unit report: $W/units.tsv"
  if [ -z "$SITE" ]; then
    BLOOD_NO_VERDICT_CACHE=1 blood --db "$W/unit-helper-db" test bloodstro.unit_report
  fi
  if ! awk -F '	' -v total="${GEN_BUDGET_KB:-120}" -v largest="${UNIT_BUDGET_KB:-16}" '
      NR > 1 { bytes += $2; if ($2 > peak) peak = $2 }
      END { exit !(bytes <= 1024 * total && peak <= 1024 * largest) }' "$W/units.tsv"; then
    echo "OVER: generated site exceeds the ${GEN_BUDGET_KB:-120} KiB total or ${UNIT_BUDGET_KB:-16} KiB per-file target"
    [ "${BUDGET:-1}" = 0 ] || exit 1
  fi
  exit 0
fi
if [ "$mode" = cold ] || [ "$mode" = devedit ] || [ "$mode" = devstart ] || [ "$mode" = phases ]; then
  rm -rf "$W/site" "$W/cache" "$W/xdg"
  mkdir -p "$W/xdg/blood" "$W/site"
  if [ -n "$SITE" ]; then
    rsync -a --exclude dist --exclude .bloodstro --exclude .ssr "$SITE/" "$W/site/"
  else
    git -C "${REPO:-$(cd "$(dirname "$0")/../../.." && pwd)}" archive HEAD bloodstro-demo | tar -x -C "$W/site" --strip-components=1
  fi
  # PKGS: where the downloaded package trees come from (read only)
  rsync -a --exclude '.*blood-tmp-*' "${PKGS:-$HOME/.cache/blood/pkgs}" "$W/xdg/blood/"
fi
export BLOODSTRO_STORE="$W/cache/store" XDG_CACHE_HOME="$W/xdg"
# the demo has `<script lang="ts">`, which needs esbuild; same lookup as bloodstro-demo/scripts/build.sh (npx copy)
command -v esbuild >/dev/null || export ESBUILD=${ESBUILD:-$(ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)}
cd "$W/site"
# spawn `bloodstro dev` on port $P (pid in DP); UP = seconds until / answers 200
dev_up() {
  local t0 i
  t0=$(date +%s.%N); DT0=$t0
  nice -n 10 "$BS" dev --port "$P" > "$W/dev.log" 2>&1 &
  DP=$!
  for i in $(seq 1 6000); do [ "$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$P/")" = 200 ] && break; sleep 0.02; done
  [ "$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$P/")" = 200 ] || { tail -20 "$W/dev.log" >&2; echo "dev did not start" >&2; return 2; }
  UP=$(awk "BEGIN{printf \"%.2f\", $(date +%s.%N)-$t0}")
}
dev_down() {
  set +e; kill "$DP" 2>/dev/null; sleep 1; pkill -P "$DP" 2>/dev/null; kill $(cat "$W"/site/.bloodstro/*.pid 2>/dev/null) 2>/dev/null
  for i in $(seq 1 100); do curl -s -o /dev/null "http://127.0.0.1:$P/" || break; sleep 0.1; done
  curl -s -o /dev/null "http://127.0.0.1:$P/" && { echo "port $P still answers after stopping dev" >&2; exit 2; }; set -e
}
if [ "$mode" = phases ]; then
  HERE=$FW/cli/scripts
  MON="python3 $HERE/phasemon.py"
  OUTMD=${PHASES_OUT:-$FW/cli/BUILD_PHASES.md}
  REPO=${REPO:-$(cd "$(dirname "$0")/../../.." && pwd)}
  rm -f "$W"/phases-*.json
  lb=$(cut -d' ' -f1-3 /proc/loadavg)
  BLOODSTRO_TIMING=1 $MON --kind bloodstro --out "$W/phases-bloodstro-cold.json" -- nice -n 10 "$BS" build >/dev/null || echo "bloodstro cold build failed (see $W/phases-bloodstro-cold.json)" >&2
  printf '\n<!-- %s -->\n' "$RANDOM" >> src/pages/about.bstro
  BLOODSTRO_TIMING=1 $MON --kind bloodstro --out "$W/phases-bloodstro-edit.json" -- nice -n 10 "$BS" build >/dev/null || echo "bloodstro edit build failed" >&2
  if [ "${ASTRO:-1}" = 1 ]; then
    A="$W/astro"; rm -rf "$A"; mkdir -p "$A"
    git -C "$REPO" archive HEAD astro-compare | tar -x -C "$A" --strip-components=1
    cp -al "$REPO/astro-compare/node_modules" "$A/node_modules"   # hard links: Astro's writes (.astro, .vite) stay in the copy
    rm -rf "$A/node_modules/.astro" "$A/node_modules/.vite" "$A/.astro"
    (cd "$A" && $MON --kind astro --out "$W/phases-astro-cold.json" -- nice -n 10 ./node_modules/.bin/astro build >/dev/null) || echo "astro cold build failed" >&2
    printf '\n<!-- %s -->\n' "$RANDOM" >> "$A/src/pages/about.astro"
    (cd "$A" && $MON --kind astro --out "$W/phases-astro-edit.json" -- nice -n 10 ./node_modules/.bin/astro build >/dev/null) || echo "astro edit build failed" >&2
  fi
  python3 "$HERE/phases_page.py" --meta "$W/phases-meta.json" "$lb" "$(git -C "$REPO" rev-parse --short HEAD)" "$(blood --version | head -1)" "$(node --version 2>/dev/null)"
  python3 "$HERE/phases_page.py" "$W" "$OUTMD" "${OUTMD%.md}.json"
  sed -n '/^## Totals/,/^## Cold/p' "$OUTMD" | head -8
  echo "wrote $OUTMD"
  exit 0
fi
if [ "$mode" = devstart ]; then
  P=${DEV_PORT:-4419}; DP=0
  trap 'dev_down' EXIT
  echo "load before: $(cut -d' ' -f1-3 /proc/loadavg)"
  times=""
  for n in $(seq 1 "${RUNS:-3}"); do
    rm -rf "$W/site/.bloodstro" "$W/site/dist" "$W/cache"
    find "$W/xdg/blood" -mindepth 1 -maxdepth 1 ! -name pkgs -exec rm -rf {} +
    dev_up || exit 2
    d=$UP
    # a cold start may serve / from the quick build first (dev.blood quick_generation): wait for every route too,
    # so the next start can reuse this session's binary
    for i in $(seq 1 6000); do grep -q 'started in [0-9]* ms' "$W/dev.log" && break; sleep 0.05; done
    full=$(awk "BEGIN{printf \"%.2f\", $(date +%s.%N)-$DT0}")
    echo "cold start $n: $d s to the first 200 on /, all routes after $full s, /about/ $(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$P/about/") ($(grep -o 'serving / in [0-9]* ms' "$W/dev.log"); $(grep -o 'started in [0-9]* ms' "$W/dev.log"))"
    grep -E '^\s*\[' "$W/dev.log" | head -12 || true
    times="$times $d"
    dev_down
  done
  dev_up || exit 2
  r=$UP
  echo "restart, sources unchanged: $r s ($(grep -o 'started in [0-9]* ms' "$W/dev.log"); $(grep -c 'blood build skipped' "$W/dev.log") blood build skipped)"
  dev_down
  echo "load after: $(cut -d' ' -f1-3 /proc/loadavg)"
  med=$(echo $times | tr ' ' '\n' | sort -n | awk '{a[NR]=$1} END {print (NR%2) ? a[(NR+1)/2] : (a[NR/2]+a[NR/2+1])/2}')
  over=""
  awk "BEGIN{exit !($med > ${START_BUDGET:-3})}" && over=" OVER: median ${med}s > ${START_BUDGET:-3}s;"
  echo "budget (devstart): cold start -> first 200 median ${med}s (runs:$times), restart ${r}s$over"
  [ -z "$over" ] || [ "${BUDGET:-1}" = 0 ] || exit 1
  exit 0
fi
if [ "$mode" = devedit ]; then
  P=${DEV_PORT:-4419}
  echo "load before: $(cut -d' ' -f1-3 /proc/loadavg)"
  t0=$(date +%s.%N)
  nice -n 10 "$BS" dev --port "$P" > "$W/dev.log" 2>&1 &
  DP=$!
  trap 'set +e; kill $DP 2>/dev/null; sleep 1; pkill -P $DP 2>/dev/null; kill $(cat "$W"/site/.bloodstro/*.pid 2>/dev/null) 2>/dev/null; true' EXIT
  for i in $(seq 1 1200); do curl -s -o /dev/null "localhost:$P/about/" && break; sleep 0.25; done
  curl -s -o /dev/null "localhost:$P/about/" || { tail -20 "$W/dev.log"; echo "dev did not start"; exit 2; }
  echo "dev ready in $(awk "BEGIN{printf \"%.2f\", $(date +%s.%N)-$t0}") s"
  times=""
  for n in $(seq 1 "${EDITS:-4}"); do
    sleep 2
    tok="EDIT$RANDOM$n"
    t1=$(date +%s.%N)
    sed -i "0,/<h1>[^<]*<\/h1>/s//<h1>About $tok<\/h1>/" src/pages/about.bstro
    for i in $(seq 1 1500); do curl -sL "localhost:$P/about" | grep -q "$tok" && break; sleep 0.02; done
    curl -sL "localhost:$P/about" | grep -q "$tok" || { tail -20 "$W/dev.log"; echo "edit $n never served"; exit 2; }
    d=$(awk "BEGIN{printf \"%.2f\", $(date +%s.%N)-$t1}")
    echo "edit $n: $d s"
    times="$times $d"
  done
  echo "load after: $(cut -d' ' -f1-3 /proc/loadavg)"
  echo "dev log: $(grep -c 'blood build skipped' "$W/dev.log") of ${EDITS:-4} rebuilds skipped blood build"
  max=$(echo $times | tr ' ' '\n' | sort -n | tail -1)
  med=$(echo $times | tr ' ' '\n' | sort -n | awk '{a[NR]=$1} END {print (NR%2) ? a[(NR+1)/2] : (a[NR/2]+a[NR/2+1])/2}')
  over=""
  awk "BEGIN{exit !($max > ${EDIT_BUDGET:-0.5})}" && over=" OVER: slowest ${max}s > ${EDIT_BUDGET:-0.5}s;"
  echo "budget (devedit): edit -> served median ${med}s, slowest ${max}s (${EDITS:-4} edits)$over"
  [ -z "$over" ] || [ "${BUDGET:-1}" = 0 ] || exit 1
  exit 0
fi
edit_heading=""
if [ "$mode" = edit ]; then
  printf '\n<!-- %s -->\n' "$RANDOM" >> src/pages/about.bstro
elif [ "$mode" = textedit ]; then
  grep -q '<h1>About[^<]*</h1>' src/pages/about.bstro || { echo "textedit needs an About heading" >&2; exit 2; }
  edit_heading="<h1>About $(date +%s%N)</h1>"
  sed -i "s|<h1>About[^<]*</h1>|$edit_heading|" src/pages/about.bstro
fi
echo "load before: $(cut -d' ' -f1-3 /proc/loadavg)"
OUT=$(BLOODSTRO_TIMING=1 /usr/bin/time -f 'wall %e s  user %U s  sys %S s  cpu %U+%S  maxrss %M KB' nice -n 10 "$BS" build ${BUILD_ARGS:-} 2>&1 >/dev/null) || { echo "$OUT" | tail -20; echo "build failed"; exit 2; }
if [ -n "$edit_heading" ] && [ -z "$SITE" ] && [ -z "${BUILD_ARGS:-}" ]; then
  grep -Fq "$edit_heading" dist/about/index.html || { echo "stale output for edited About page" >&2; exit 2; }
fi
echo "$OUT" | tail -${TAIL:-25}
echo "load after: $(cut -d' ' -f1-3 /proc/loadavg)"
L=$(echo "$OUT" | grep '^wall ' | tail -1)
read -r wall user sys rss <<<"$(echo "$L" | awk '{print $2, $5, $8, $13}')"
cpu=$(awk "BEGIN{print $user + $sys}")
rss_mb=$((rss / 1024))
disk=$(du -sb --exclude=pkgs "$W/cache" "$W/xdg" "$W/site/.bloodstro" 2>/dev/null | awk '{s+=$1} END {print int(s/1048576)}')
gen_kb=$(find "$W/site/.bloodstro/gen/site" -name '*.blood' -printf '%s\n' 2>/dev/null | awk '{s+=$1} END {print int((s+1023)/1024)}')
unit_kb=$(find "$W/site/.bloodstro/gen/site" -name '*.blood' -printf '%s\n' 2>/dev/null | sort -n | tail -1 | awk '{print int(($1+1023)/1024)}')
over=""
[ "${gen_kb:-0}" -gt "${GEN_BUDGET_KB:-120}" ] && over="$over generated ${gen_kb}KiB > ${GEN_BUDGET_KB:-120}KiB;"
[ "${unit_kb:-0}" -gt "${UNIT_BUDGET_KB:-16}" ] && over="$over largest unit ${unit_kb}KiB > ${UNIT_BUDGET_KB:-16}KiB;"
[ "$disk" -gt "${DISK_BUDGET_MB:-600}" ] && over="$over disk ${disk}MB > ${DISK_BUDGET_MB:-600}MB;"
if [ "$mode" = cold ]; then
  awk "BEGIN{exit !($cpu > ${CPU_BUDGET:-5})}" && over="$over cpu ${cpu}s > ${CPU_BUDGET:-5}s;"
  [ "$rss_mb" -gt "${RSS_BUDGET_MB:-450}" ] && over="$over rss ${rss_mb}MB > ${RSS_BUDGET_MB:-450}MB;"
else
  awk "BEGIN{exit !($wall > ${EDIT_BUDGET:-0.5})}" && over="$over wall ${wall}s > ${EDIT_BUDGET:-0.5}s;"
fi
echo "budget ($mode): cpu ${cpu}s, rss ${rss_mb}MB, wall ${wall}s, disk ${disk}MB, generated ${gen_kb}KiB (largest unit ${unit_kb}KiB)${over:+ OVER:$over}"
[ -z "$over" ] || [ "${BUDGET:-1}" = 0 ] || exit 1
