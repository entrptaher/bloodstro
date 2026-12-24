#!/usr/bin/env bash
# usage: conf.sh demo_xxx   runs one demo conformance area standalone under the build lock
export PATH=$HOME/.blood/bin:$PATH BLOOD_JOBS=2 ESBUILD=/home/ubuntu/.npm/_npx/d487fa8369b05107/node_modules/esbuild/bin/esbuild BLOODSTRO=$HOME/.cache/bs-demo/fw/cli/out/bloodstro
cd /home/ubuntu/dev/bloodstro/conformance/areas
/home/ubuntu/dev/_work/bin/bsrun python3 -c "
import sys; sys.path.insert(0,'..'); sys.path.insert(0,'.')
import lib, $1 as d
for s in d.suites(): s.run()
import json, os, subprocess
head = open(os.path.expanduser('~/.cache/bs-demo/fw/HEAD')).read().strip()
json.dump(dict(area='$1', head=head, results=[dict(name=r['name'], ok=r['ok']) for r in lib.RESULTS]), open(os.path.expanduser('~/.cache/bs-demo/results/$1.json'), 'w'), indent=1)
print(sum(r['ok'] for r in lib.RESULTS), '/', len(lib.RESULTS))"
