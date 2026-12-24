#!/bin/bash
# dev restart with unchanged sources: CLI from the tree with dev.blood at HEAD ("before") vs the tree ("after")
set -u
export PATH=$HOME/.blood/bin:$PATH
O=$HOME/.cache/bs-build/tree-old
if [ -z "${KEEP_OLD:-}" ]; then
rm -rf $O; cp -a $HOME/.cache/bs-build/tree $O
git -C /home/ubuntu/dev show HEAD:bloodstro/cli/src/dev.blood > $O/bloodstro/cli/src/dev.blood
rm -f $O/bloodstro/cli/out/bloodstro
(cd $O && BS_WS=$HOME/.cache/bs-build/ws-old bash bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|" | tail -2)
fi
[ -x $O/bloodstro/cli/out/bloodstro ] || { echo NO OLD BINARY; exit 1; }
cd $HOME/.cache/bs-build/perf/site
export BLOODSTRO_STORE=$HOME/.cache/bs-build/perf/cache/store XDG_CACHE_HOME=$HOME/.cache/bs-build/perf/xdg BLOODSTRO_SEED=$HOME/.cache/bs-build/seed-tree ESBUILD=$(ls ~/.npm/_npx/*/node_modules/esbuild/bin/esbuild | head -1)
for b in ${ORDER:-tree tree-old tree-old tree tree}; do
  # PROD=1: a production `bloodstro build` of the project before each dev start
  [ -n "${PROD:-}" ] && BLOODSTRO_HOME=$HOME/.cache/bs-build/tree/bloodstro $HOME/.cache/bs-build/$b/bloodstro/cli/out/bloodstro build > /dev/null 2>&1
  t0=$(date +%s.%N)
  (BLOODSTRO_HOME=$HOME/.cache/bs-build/tree/bloodstro setsid $HOME/.cache/bs-build/$b/bloodstro/cli/out/bloodstro dev --port 4419 > $HOME/.cache/bs-build/rs.log 2>&1 & echo $! > $HOME/.cache/bs-build/rs.pid)
  for i in $(seq 1200); do [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:4419/)" = 200 ] && break; sleep 0.05; done
  echo "$b: up after $(awk "BEGIN{printf \"%.2f\", $(date +%s.%N)-$t0}") s; $(grep -o 'blood build skipped' $HOME/.cache/bs-build/rs.log)"
  sleep 1; kill -- -$(cat $HOME/.cache/bs-build/rs.pid); sleep 2
done
