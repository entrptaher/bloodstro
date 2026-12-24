#!/bin/bash
BUN=~/.cache/bs-perf/bun/bin/bun
R=~/.cache/bs-perf/site/.ssr/dist/client
for spec in "A5 fetch-handler|$BUN /home/ubuntu/dev/bench/bun-static.js $R 4570" "A5 static routes|$BUN $HOME/.cache/bs-perf/bun-routes.js $R 4570" "Bloodstro 1 worker|$HOME/.cache/bs-perf/site/.ssr/dist/server --shards 1 --port 4570"; do
  name=${spec%%|*}; cmd=${spec#*|}
  setsid taskset -c 0-2 $cmd >/dev/null 2>&1 & SP=$!
  sleep 2
  for p in /_bs/0872b56a1d.css /fonts/anton-400.woff2; do
    r=$(taskset -c 3-5 wrk -t2 -c32 -d8s --latency http://127.0.0.1:4570$p | egrep "Requests/sec|99%" | tr -s ' ' | tr '\n' ' ')
    echo "$name $p: $r"
  done
  kill -- -$SP; sleep 1
done
