#!/usr/bin/env bash
# usage: conf.sh demo_xxx   runs one demo conformance area standalone in a build slot (bsrun) and writes
# $BS_DEMO_WS/results/demo_xxx.json for scripts/parity.py.
# env: BS_DEMO_WS (default ~/.cache/bs-demo), BS_DEMO_PORT (default 4440, uses 4 ports), BLOODSTRO (CLI; default the workspace's
# own build in $BS_DEMO_WS/fw/cli/out/bloodstro, else /home/ubuntu/dev/bloodstro/cli/out/bloodstro), ESBUILD (found under ~/.npm/_npx).
WS=${BS_DEMO_WS:-$HOME/.cache/bs-demo}
export BS_DEMO_WS=$WS PATH=$HOME/.blood/bin:$PATH BLOOD_JOBS=2
# the db tool (bloodstro/db/scripts/build.sh, built on the first server build) gets its own workspace and compile store, not db-agent's
# ~/.cache/bs-db/{ws,store} (their store returned a bsdb compiled from their working tree)
export DB_WS=${DB_WS:-$WS/dbws} DB_STORE=${DB_STORE:-$WS/dbstore}
# db/scripts/build.sh keeps an existing package.lock; the framework tree under test changes, so lock it again
rm -f "$DB_WS/package.lock"
# bsdb builds its per-site tool in $BLOODSTRO_STORE/dbtool/ws, one directory for every framework copy on the machine (another
# agent's working-tree bsdb rewrites it). $WS/store links every shared store entry except a private dbtool/ (set up below).
if [ -z "${BLOODSTRO_STORE:-}" ]; then
  S=$WS/store; mkdir -p "$S/dbtool"
  for e in "$HOME"/.cache/bloodstro/store/*; do n=${e##*/}; [ "$n" = dbtool ] || [ -e "$S/$n" ] || ln -s "$e" "$S/$n"; done
  export BLOODSTRO_STORE=$S
fi
[ -n "${ESBUILD:-}" ] || export ESBUILD=$(command -v esbuild || ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)
if [ -z "${BLOODSTRO:-}" ]; then
  if [ -x "$WS/fw/cli/out/bloodstro" ]; then export BLOODSTRO=$WS/fw/cli/out/bloodstro BLOODSTRO_HOME=$WS/fw; else export BLOODSTRO=/home/ubuntu/dev/bloodstro/cli/out/bloodstro; fi
fi
mkdir -p "$WS/results"
rm -f "$WS/results/$1.json"   # a crashed run must not leave the previous (stale) result behind
cd /home/ubuntu/dev/bloodstro/conformance/areas
# prints "pass/total fail=N skip=N" as the last line; exit 0 only when nothing failed and nothing crashed (skips are not failures)
/home/ubuntu/dev/_work/bin/bsrun python3 -c "
import sys, os, json; sys.path.insert(0,'..'); sys.path.insert(0,'.')
import lib, $1 as d
for s in d.suites(): s.run()
hp = os.path.join('$WS', 'fw', 'HEAD')
head = open(hp).read().strip() if os.path.exists(hp) else os.path.basename(os.environ['BLOODSTRO'])
R = lib.RESULTS
json.dump(dict(area='$1', head=head, results=[dict(name=r['name'], ok=r['ok'], skip=bool(r.get('skip'))) for r in R]), open(os.path.join('$WS', 'results', '$1.json'), 'w'), indent=1)
sk = sum(1 for r in R if r.get('skip')); ps = sum(1 for r in R if r['ok'] and not r.get('skip')); fl = len(R) - ps - sk
print('%d/%d fail=%d skip=%d' % (ps, len(R) - sk, fl, sk))
sys.exit(1 if fl else 0)"
