#!/usr/bin/env bash
# usage: shots-all.sh   full-page + 390px screenshot pairs of every showcase page, from the builds the demo checks leave in
# ~/.cache/bs-demo (demo-conf/dist, astro-conf/dist-static, demo-ssr, astro-conf/dist-ssr). Servers on 4440-4443, stopped by PID.
W=~/.cache/bs-demo; PY=/home/ubuntu/dev/bloodstro/islands/.venv/bin/python; T=/home/ubuntu/dev/bloodstro-demo/scripts/parity/fullshot.py
BS=$W/fw/cli/out/bloodstro
pids=()
(cd $W/demo-conf && exec setsid $BS preview --port 4440 >/dev/null 2>&1) & pids+=($!)
(cd $W && exec setsid python3 -c "
import sys; sys.path.insert(0,'/home/ubuntu/dev/bloodstro/conformance'); sys.path.insert(0,'/home/ubuntu/dev/bloodstro/conformance/areas')
import _demo, time; _demo.StaticServer('$W/astro-conf/dist-static', 4441); time.sleep(900)" >/dev/null 2>&1) & pids+=($!)
(cd $W/demo-ssr && exec setsid $BS preview --port 4442 >/dev/null 2>&1) & pids+=($!)
(cd $W/astro-conf && PORT=4443 HOST=127.0.0.1 exec setsid node dist-ssr/server/entry.mjs >/dev/null 2>&1) & pids+=($!)
sleep 4
$PY $T http://127.0.0.1:4440 http://127.0.0.1:4441 home=/ transitions=/transitions transitions-detail=/transitions/mixing-components-and-data \
  routes=/routes routes-rest=/routes/x/y paginate=/paginate/2 i18n-en=/hello i18n-fr=/fr/hello scripts=/scripts \
  data=/data hooks=/hooks fonts=/fonts slots=/slots styles=/styles styles-plain=/styles/plain gallery=/gallery gallery-notes=/gallery/notes
# the directives twin is its own Astro project (astro-compare/directives-twin): its dist on 4444
(cd $W && exec setsid python3 -c "
import sys; sys.path.insert(0,'/home/ubuntu/dev/bloodstro/conformance'); sys.path.insert(0,'/home/ubuntu/dev/bloodstro/conformance/areas')
import _demo, time; _demo.StaticServer('$W/astro-directives/dist', 4444); time.sleep(600)" >/dev/null 2>&1) & pids+=($!)
sleep 2
$PY $T http://127.0.0.1:4440 http://127.0.0.1:4444 directives=/directives
$PY $T http://127.0.0.1:4442 http://127.0.0.1:4443 cookies=/cookies island=/island session=/session live=/live cache=/cache
for pid in $(ss -ltnp | grep -E ':444[0-4]\b' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u) "${pids[@]}"; do kill $pid 2>/dev/null; done
sleep 1; ss -ltn | grep -c ':444[0-3]\b'
