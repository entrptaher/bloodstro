#!/bin/bash
cd ~/.cache/bs-perf/site/.ssr/dist
for spec in "./server --shards 1" "./server --shards 1 --static --client client"; do
  setsid $spec --port 4553 >/dev/null 2>&1 & SP=$!
  sleep 2
  echo "== $spec"; ps -eo pid,pgid,rss,comm | awk -v p=$SP '$2==p {print $3, $4}'
  curl -s -o /dev/null localhost:4553/_bs/0872b56a1d.css; ps -eo pid,pgid,rss,comm | awk -v p=$SP '$2==p {print "after 1 req", $3, $4}' | tail -1
  kill -- -$SP; sleep 0.5
done
