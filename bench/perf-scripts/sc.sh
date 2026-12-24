#!/bin/bash
cd ~/.cache/bs-perf/site/.ssr/dist
setsid taskset -c 0-2 ./server --shards 1 --port 4561 >/dev/null 2>&1 & SP=$!
sleep 2
W=$(ps -eo pid,pgid,args | awk -v p=$SP '$2==p && /--worker/ && !/sh -c/{print $1}')
(taskset -c 3-5 wrk -t2 -c32 -d6s http://127.0.0.1:4561/_bs/0872b56a1d.css >/dev/null &)
sleep 1; sudo -n timeout 3 strace -c -p $W 2>&1 | head -14
sleep 3; kill -- -$SP
