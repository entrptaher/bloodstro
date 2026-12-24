#!/usr/bin/env bash
# Cold-build profile like bench/final.py: private copy of bloodstro-demo, private BLOODSTRO_STORE and XDG_CACHE_HOME
# (only downloaded `pkgs` are kept). Prints user+sys CPU, max RSS and wall, plus the load average.
# usage: perf.sh [cold|warm|edit] [workdir]   (env BS=bloodstro binary, BLOODSTRO_HOME=framework tree, SITE=project)
# The old CLI kept island and lock caches next to the store, so the store lives in $W/cache/store and cold removes $W/cache.
set -eu
export PATH=$HOME/.blood/bin:$PATH
FW=$(cd "$(dirname "$0")/../.." && pwd)
BS=${BS:-$FW/cli/out/bloodstro}
mode=${1:-cold}
W=${2:-$HOME/.cache/bs-build/perf}
SITE=${SITE:-/home/ubuntu/dev/bloodstro-demo}
mkdir -p "$W"
if [ "$mode" = cold ]; then
  rm -rf "$W/site" "$W/cache" "$W/xdg"
  mkdir -p "$W/xdg/blood" "$W/site"
  rsync -a --exclude dist --exclude .bloodstro --exclude .ssr "$SITE/" "$W/site/"
  rsync -a --exclude '.*blood-tmp-*' "$HOME/.cache/blood/pkgs" "$W/xdg/blood/"
fi
export BLOODSTRO_STORE="$W/cache/store" XDG_CACHE_HOME="$W/xdg"
cd "$W/site"
if [ "$mode" = edit ]; then
  printf '\n<!-- %s -->\n' "$RANDOM" >> src/pages/about.bstro
fi
echo "load before: $(cut -d' ' -f1-3 /proc/loadavg)"
BLOODSTRO_TIMING=1 /usr/bin/time -f 'wall %e s  user %U s  sys %S s  cpu %U+%S  maxrss %M KB' nice -n 10 "$BS" build ${BUILD_ARGS:-} 2>&1 >/dev/null | tail -${TAIL:-25}
echo "load after: $(cut -d' ' -f1-3 /proc/loadavg)"
