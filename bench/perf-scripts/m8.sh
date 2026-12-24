#!/bin/bash
cd ~/.cache/bs-perf
(cd dist8-before && setsid ./server --shards 1 --port 4583 >/dev/null 2>&1 &)
(cd dist8-after && setsid ./server --shards 1 --port 4584 >/dev/null 2>&1 &)
sleep 2.5
rm -rf crawldiff8; python3 crawlcmp.py 4583 4584 crawldiff8 | tail -3
pkill -f "^./server --shards 1 --port 458[34]$"; sleep 1.5
for v in before after before after; do
  (cd dist8-$v && setsid taskset -c 0-2 ./server --shards 3 --port 4585 >/dev/null 2>&1 &); sleep 2.5
  echo "$v 3 workers / $(taskset -c 3-5 wrk -t2 -c32 -d8s --latency http://127.0.0.1:4585/ | egrep 'Requests/sec|50%|99%' | tr -s ' ' | tr '\n' ' ')"
  echo "$v 3 workers /blog/why-static-first $(taskset -c 3-5 wrk -t2 -c32 -d8s --latency http://127.0.0.1:4585/blog/why-static-first | egrep 'Requests/sec|99%' | tr -s ' ' | tr '\n' ' ')"
  pkill -f "^./server --shards 3 --port 4585$"; sleep 2
done
