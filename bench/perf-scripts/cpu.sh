#!/bin/bash
cd ~/.cache/bs-perf/site/.ssr/dist
setsid taskset -c 0-2 ./server --shards 1 --port 4560 >/dev/null 2>&1 & SP=$!
sleep 2
W=$(ps -eo pid,pgid,args | awk -v p=$SP '$2==p && /--worker/ && !/sh -c/{print $1}')
a=($(awk '{print $14,$15}' /proc/$W/stat))
taskset -c 3-5 wrk -t2 -c32 -d6s http://127.0.0.1:4560/_bs/0872b56a1d.css | egrep "Requests/sec"
b=($(awk '{print $14,$15}' /proc/$W/stat))
echo "worker cpu over 6 s: user $((b[0]-a[0])) sys $((b[1]-a[1])) jiffies (600 = one full core)"
kill -- -$SP
