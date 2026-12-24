#!/bin/bash
# usage: prof.sh PATH [shards] ; env PERF=1 to perf-record workers
cd ~/.cache/bs-perf/site/.ssr/dist
setsid taskset -c 0-2 ./${BIN:-server} --port 4500 ${2:+--shards $2} >/dev/null 2>&1 & SP=$!
for i in $(seq 50); do curl -s -o /dev/null localhost:4500/ && break; sleep 0.1; done
curl -s -o /dev/null -w "first %{http_code} %{time_total}\n" localhost:4500$1
if [ -n "$PERF" ]; then ( sleep 3; W=$(pgrep -f -- "--worker $SP" | head -50 | tr '\n' ',' | sed 's/,$//'); perf record -F 999 -g -p $W -o ~/.cache/bs-perf/perf.data -- sleep 4 >/dev/null 2>&1 ) & fi
taskset -c 3-5 wrk -t2 -c32 -d10s --latency http://127.0.0.1:4500$1 | egrep "50%|99%|Requests/sec|Non-2xx"
wait %2 2>/dev/null
echo "rss(KB) workers+sup: $(for p in $SP $(pgrep -f -- "--worker $SP"); do awk '/VmRSS/{print $2}' /proc/$p/status; done | tr '\n' ' ')"
echo "procs: $(pgrep -f -- "--worker $SP" | wc -l)"
kill -- -$SP 2>/dev/null; sleep 0.5; pkill -f -- "--worker $SP"
