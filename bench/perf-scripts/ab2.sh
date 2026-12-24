#!/bin/bash
cd ~/.cache/bs-perf
for v in A B; do
  (cd dist-$v && setsid taskset -c 0-2 ./server --shards 1 --port 4577 >/dev/null 2>&1 &) ; sleep 2
  for p in / /about /blog /blog/why-static-first /blog/callouts-in-mdx /search /rss.xml /api/posts.json /tags/css /blog/page/2; do curl -s localhost:4577$p | md5sum | cut -c1-8 | tr '\n' ' '; done; echo " <- $v md5s"
  pkill -f "^./server --shards 1 --port 4577"; sleep 1; pkill -f -- "--port 4577 --worker"; sleep 1
done
for v in A B A B; do
  (cd dist-$v && setsid taskset -c 0-2 ./server --shards 1 --port 4578 >/dev/null 2>&1 &) ; sleep 2
  echo "$v $(taskset -c 3-5 wrk -t2 -c32 -d8s --latency http://127.0.0.1:4578/ | egrep 'Requests/sec|99%' | tr -s ' ' | tr '\n' ' ')"
  pkill -f "^./server --shards 1 --port 4578"; sleep 1; pkill -f -- "--port 4578 --worker"; sleep 1
done
