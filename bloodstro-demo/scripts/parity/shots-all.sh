#!/usr/bin/env bash
# usage: shots-all.sh   full-page + 390px screenshot pairs of every showcase page, from the builds the demo checks leave in
# $BS_DEMO_WS (demo-conf/dist, astro-conf/dist-static, demo-ssr, astro-conf/dist-ssr, astro-directives/dist).
# Servers on $BS_DEMO_PORT..+4 (default 4440), stopped by PID.
# browser work happens only in the lead's final visual phase (RESUME.md PHASES)
[ "${BS_VISUAL:-}" = 1 ] || { echo "shots-all.sh: skipped (browser phase; set BS_VISUAL=1)"; exit 0; }
W=${BS_DEMO_WS:-$HOME/.cache/bs-demo}; B=${BS_DEMO_PORT:-4440}; export BS_DEMO_WS=$W; PY=/home/ubuntu/dev/bloodstro/islands/.venv/bin/python; T=/home/ubuntu/dev/bloodstro-demo/scripts/parity/fullshot.py
BS=${BLOODSTRO:-$W/fw/cli/out/bloodstro}; [ -x "$BS" ] || BS=/home/ubuntu/dev/bloodstro/cli/out/bloodstro
pids=()
(cd $W/demo-conf && exec setsid $BS preview --port $((B+0)) >/dev/null 2>&1) & pids+=($!)
(cd $W && exec setsid python3 -c "
import sys; sys.path.insert(0,'/home/ubuntu/dev/bloodstro/conformance'); sys.path.insert(0,'/home/ubuntu/dev/bloodstro/conformance/areas')
import _demo, time; _demo.StaticServer('$W/astro-conf/dist-static', $((B+1))); time.sleep(900)" >/dev/null 2>&1) & pids+=($!)
(cd $W/demo-ssr && exec setsid $BS preview --port $((B+2)) >/dev/null 2>&1) & pids+=($!)
(cd $W/astro-conf && PORT=$((B+3)) HOST=127.0.0.1 exec setsid node dist-ssr/server/entry.mjs >/dev/null 2>&1) & pids+=($!)
sleep 4
/home/ubuntu/dev/_work/bin/bsrun $PY $T http://127.0.0.1:$((B+0)) http://127.0.0.1:$((B+1)) home=/ transitions=/transitions transitions-detail=/transitions/mixing-components-and-data \
  routes=/routes routes-rest=/routes/x/y paginate=/paginate/2 i18n-en=/hello i18n-fr=/fr/hello scripts=/scripts \
  data=/data hooks=/hooks fonts=/fonts slots=/slots styles=/styles styles-plain=/styles/plain gallery=/gallery gallery-notes=/gallery/notes docs=/docs docs-guide=/docs/guides/routing
# the directives twin is its own Astro project (astro-compare/directives-twin): its dist on $((B+4))
(cd $W && exec setsid python3 -c "
import sys; sys.path.insert(0,'/home/ubuntu/dev/bloodstro/conformance'); sys.path.insert(0,'/home/ubuntu/dev/bloodstro/conformance/areas')
import _demo, time; _demo.StaticServer('$W/astro-directives/dist', $((B+4))); time.sleep(600)" >/dev/null 2>&1) & pids+=($!)
sleep 2
/home/ubuntu/dev/_work/bin/bsrun $PY $T http://127.0.0.1:$((B+0)) http://127.0.0.1:$((B+4)) directives=/directives
/home/ubuntu/dev/_work/bin/bsrun $PY $T http://127.0.0.1:$((B+2)) http://127.0.0.1:$((B+3)) cookies=/cookies contact=/contact middleware=/middleware island=/island session=/session live=/live cache=/cache
for pid in $(ss -ltnp | grep -E ":($B|$((B+1))|$((B+2))|$((B+3))|$((B+4)))\b" | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u) "${pids[@]}"; do kill $pid 2>/dev/null; done
sleep 1; ss -ltn | grep -cE ":($B|$((B+1))|$((B+2))|$((B+3))|$((B+4)))\b"
