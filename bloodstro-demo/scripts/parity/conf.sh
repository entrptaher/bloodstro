#!/usr/bin/env bash
# usage: conf.sh demo_xxx   runs one demo conformance area standalone in a build slot (bsrun) and writes
# $BS_DEMO_WS/results/demo_xxx.json for scripts/parity.py.
# env: BS_DEMO_WS (default ~/.cache/bs-demo), BS_DEMO_PORT (default 4440, uses 4 ports), BLOODSTRO (CLI; default the workspace's
# own build in $BS_DEMO_WS/fw/cli/out/bloodstro, else /home/ubuntu/dev/bloodstro/cli/out/bloodstro), ESBUILD (found under ~/.npm/_npx).
WS=${BS_DEMO_WS:-$HOME/.cache/bs-demo}
export BS_DEMO_WS=$WS PATH=$HOME/.blood/bin:$PATH BLOOD_JOBS=2
[ -n "${ESBUILD:-}" ] || export ESBUILD=$(command -v esbuild || ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)
if [ -z "${BLOODSTRO:-}" ]; then
  if [ -x "$WS/fw/cli/out/bloodstro" ]; then export BLOODSTRO=$WS/fw/cli/out/bloodstro BLOODSTRO_HOME=$WS/fw; else export BLOODSTRO=/home/ubuntu/dev/bloodstro/cli/out/bloodstro; fi
fi
mkdir -p "$WS/results"
cd /home/ubuntu/dev/bloodstro/conformance/areas
/home/ubuntu/dev/_work/bin/bsrun python3 -c "
import sys, os, json; sys.path.insert(0,'..'); sys.path.insert(0,'.')
import lib, $1 as d
for s in d.suites(): s.run()
hp = os.path.join('$WS', 'fw', 'HEAD')
head = open(hp).read().strip() if os.path.exists(hp) else os.path.basename(os.environ['BLOODSTRO'])
json.dump(dict(area='$1', head=head, results=[dict(name=r['name'], ok=r['ok']) for r in lib.RESULTS]), open(os.path.join('$WS', 'results', '$1.json'), 'w'), indent=1)
print(sum(r['ok'] for r in lib.RESULTS), '/', len(lib.RESULTS))"
