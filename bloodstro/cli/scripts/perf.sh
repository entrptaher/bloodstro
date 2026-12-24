#!/usr/bin/env bash
# Cold-build profile like bench/final.py: private copy of bloodstro-demo, private BLOODSTRO_STORE and XDG_CACHE_HOME
# (only downloaded `pkgs` are kept). Prints user+sys CPU, max RSS and wall, plus the load average.
# usage: perf.sh [cold|warm|edit] [workdir]   (env BS=bloodstro binary, BLOODSTRO_HOME=framework tree, SITE=project)
# Exits 1 when the build is over budget (PARITY_PLAN round 3): cold user+sys CPU > ${CPU_BUDGET:-5} s or peak RSS
# > ${RSS_BUDGET_MB:-450} MB; edit/warm wall > ${EDIT_BUDGET:-0.5} s; disk (store + blood cache without package
# sources + the project's .bloodstro) > ${DISK_BUDGET_MB:-600} MB. BUDGET=0 only reports.
# The old CLI kept island and lock caches next to the store, so the store lives in $W/cache/store and cold removes $W/cache.
set -eu
export PATH=$HOME/.blood/bin:$PATH
FW=$(cd "$(dirname "$0")/../.." && pwd)
BS=${BS:-$FW/cli/out/bloodstro}
mode=${1:-cold}
W=${2:-$HOME/.cache/bs-build/perf}
SITE=${SITE:-}   # default: bloodstro-demo as committed at HEAD (other agents' work in progress is not measured)
mkdir -p "$W"
if [ "$mode" = cold ]; then
  rm -rf "$W/site" "$W/cache" "$W/xdg"
  mkdir -p "$W/xdg/blood" "$W/site"
  if [ -n "$SITE" ]; then
    rsync -a --exclude dist --exclude .bloodstro --exclude .ssr "$SITE/" "$W/site/"
  else
    git -C "${REPO:-/home/ubuntu/dev}" archive HEAD bloodstro-demo | tar -x -C "$W/site" --strip-components=1
  fi
  rsync -a --exclude '.*blood-tmp-*' "$HOME/.cache/blood/pkgs" "$W/xdg/blood/"
fi
export BLOODSTRO_STORE="$W/cache/store" XDG_CACHE_HOME="$W/xdg"
# the demo has `<script lang="ts">`, which needs esbuild; same lookup as bloodstro-demo/scripts/build.sh (npx copy)
command -v esbuild >/dev/null || export ESBUILD=${ESBUILD:-$(ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)}
cd "$W/site"
if [ "$mode" = edit ]; then
  printf '\n<!-- %s -->\n' "$RANDOM" >> src/pages/about.bstro
fi
echo "load before: $(cut -d' ' -f1-3 /proc/loadavg)"
OUT=$(BLOODSTRO_TIMING=1 /usr/bin/time -f 'wall %e s  user %U s  sys %S s  cpu %U+%S  maxrss %M KB' nice -n 10 "$BS" build ${BUILD_ARGS:-} 2>&1 >/dev/null) || { echo "$OUT" | tail -20; echo "build failed"; exit 2; }
echo "$OUT" | tail -${TAIL:-25}
echo "load after: $(cut -d' ' -f1-3 /proc/loadavg)"
L=$(echo "$OUT" | grep '^wall ' | tail -1)
read -r wall user sys rss <<<"$(echo "$L" | awk '{print $2, $5, $8, $13}')"
cpu=$(awk "BEGIN{print $user + $sys}")
rss_mb=$((rss / 1024))
disk=$(du -sb --exclude=pkgs "$W/cache" "$W/xdg" "$W/site/.bloodstro" 2>/dev/null | awk '{s+=$1} END {print int(s/1048576)}')
gen_kb=$(find "$W/site/.bloodstro/gen/site" -name '*.blood' -printf '%s\n' 2>/dev/null | awk '{s+=$1} END {print int(s/1024)}')
unit_kb=$(find "$W/site/.bloodstro/gen/site" -name '*.blood' -printf '%s\n' 2>/dev/null | sort -n | tail -1 | awk '{print int($1/1024)}')
over=""
[ "${gen_kb:-0}" -gt "${GEN_BUDGET_KB:-120}" ] && over="$over generated ${gen_kb}KB > ${GEN_BUDGET_KB:-120}KB;"
[ "${unit_kb:-0}" -gt "${UNIT_BUDGET_KB:-16}" ] && over="$over largest unit ${unit_kb}KB > ${UNIT_BUDGET_KB:-16}KB;"
[ "$disk" -gt "${DISK_BUDGET_MB:-600}" ] && over="$over disk ${disk}MB > ${DISK_BUDGET_MB:-600}MB;"
if [ "$mode" = cold ]; then
  awk "BEGIN{exit !($cpu > ${CPU_BUDGET:-5})}" && over="$over cpu ${cpu}s > ${CPU_BUDGET:-5}s;"
  [ "$rss_mb" -gt "${RSS_BUDGET_MB:-450}" ] && over="$over rss ${rss_mb}MB > ${RSS_BUDGET_MB:-450}MB;"
else
  awk "BEGIN{exit !($wall > ${EDIT_BUDGET:-0.5})}" && over="$over wall ${wall}s > ${EDIT_BUDGET:-0.5}s;"
fi
echo "budget ($mode): cpu ${cpu}s, rss ${rss_mb}MB, wall ${wall}s, disk ${disk}MB, generated ${gen_kb}KB (largest unit ${unit_kb}KB)${over:+ OVER:$over}"
[ -z "$over" ] || [ "${BUDGET:-1}" = 0 ] || exit 1
