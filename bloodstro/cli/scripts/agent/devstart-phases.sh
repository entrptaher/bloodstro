#!/bin/bash
# SHIM=1: blood calls go through cli/scripts/agent/shim/blood (time + self profile into $W/blood-calls)
# one cold `bloodstro dev` start of the HEAD demo with BLOODSTRO_TIMING phases (like perf.sh devstart)
set -u
export PATH=${SHIM:+/data/workspace/dev/bloodstro/cli/scripts/agent/shim:}$HOME/.bun/bin:$HOME/.local/bin:$HOME/.blood/bin:$PATH
BS=/data/workspace/dev/bloodstro/cli/out/bloodstro; W=$HOME/.cache/bs-build/ds; P=4437
if [ ! -d $W/site ]; then mkdir -p $W/site; git -C /data/workspace/dev archive HEAD bloodstro-demo | tar -x -C $W/site --strip-components=1; fi
rm -rf $W/site/.bloodstro $W/site/dist $W/cache $W/xdg $W/blood-calls; mkdir -p $W/xdg/blood
rsync -a --exclude '.*blood-tmp-*' $HOME/.cache/bs-build/swapcache/xdg/blood/pkgs $W/xdg/blood/
export BLOODSTRO_STORE=$W/cache/store XDG_CACHE_HOME=$W/xdg BLOODSTRO_TIMING=1
command -v esbuild >/dev/null || export ESBUILD=$(ls $HOME/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)
cd $W/site
t0=$(date +%s.%N)
"$BS" dev --port $P > $W/dev.log 2>&1 & DP=$!
for i in $(seq 1 3000); do [ "$(curl -s --max-time 2 -o /dev/null -w '%{http_code}' 127.0.0.1:$P/)" = 200 ] && break; sleep 0.02; done
echo "first 200: $(awk "BEGIN{print $(date +%s.%N)-$t0}") s"
for i in $(seq 1 1500); do grep -q '^started' $W/dev.log && break; sleep 0.1; done
echo "all routes: $(awk "BEGIN{print $(date +%s.%N)-$t0}") s"
kill -TERM $DP; wait $DP 2>/dev/null
cat $W/dev.log | grep -v "^\S* \[" | head -40
