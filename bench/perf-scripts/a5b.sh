#!/bin/bash
BUN=~/.cache/bs-perf/bun/bin/bun; R=~/.cache/bs-perf/dist-B/client
for spec in "Bun routes 1 proc|$BUN /home/ubuntu/dev/bench/bun-static.js $R 4580 routes" "Bun routes 3 procs|env BUN_PROCS=3 $BUN /home/ubuntu/dev/bench/bun-static.js $R 4580 routes" "Bloodstro 3 workers|$HOME/.cache/bs-perf/dist-B/server --shards 3 --port 4580"; do
  name=${spec%%|*}; cmd=${spec#*|}
  setsid taskset -c 0-2 $cmd >/dev/null 2>&1 & SP=$!
  sleep 2.5
  curl -s -o /dev/null -w "check %{http_code} " localhost:4580/fonts/anton-400.woff2; curl -s -o /dev/null -w "%{http_code}\n" localhost:4580/_bs/c27bdb6681.css
  for p in /_bs/c27bdb6681.css /fonts/anton-400.woff2; do
    echo "$name $p: $(taskset -c 3-5 wrk -t2 -c32 -d8s --latency http://127.0.0.1:4580$p | egrep 'Requests/sec|99%' | tr -s ' ' | tr '\n' ' ')"
  done
  kill -- -$SP; sleep 1.5
done
