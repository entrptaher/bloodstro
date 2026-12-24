#!/bin/bash
cd ~/.cache/bs-perf/site/.ssr/dist
setsid taskset -c 0-2 ./${BIN:-server-fast} --port 4500 >/dev/null 2>&1 & SP=$!
sleep 1.5
W=$(ps -eo pid,pgid,args | awk -v p=$SP '$2==p && /--worker/ && !/sh -c/{print $1}')
(taskset -c 3-5 wrk -t2 -c32 -d9s http://127.0.0.1:4500${1:-/} >/dev/null &); sleep 2
sudo -n perf record -F 1999 -g -p $W -o ~/.cache/bs-perf/perf.data -- sleep 4 >/dev/null 2>&1
sleep 4; kill -- -$SP; sudo chown ubuntu ~/.cache/bs-perf/perf.data
perf report -i ~/.cache/bs-perf/perf.data --no-children --stdio -g none --sort symbol 2>&1 | grep -v "^#" | grep -v "^$" | head -${N:-30} | cut -c1-150
