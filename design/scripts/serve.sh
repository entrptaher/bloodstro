#!/usr/bin/env bash
# serve.sh start|stop : preview of ~/.cache/bs-design/demo on 4480 and the twin on 4481
W=$HOME/.cache/bs-design
if [ "$1" = start ]; then
 (cd $W/demo && setsid $HOME/.cache/bs-demo/fw/cli/out/bloodstro preview --port 4480 >/dev/null 2>&1 &)
 (cd $W/astro/dist-static && setsid python3 -m http.server 4481 >/dev/null 2>&1 &); sleep 3
else for pid in $(ss -ltnp | grep -E ':448[01]\b' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u); do kill $pid; done; fi
