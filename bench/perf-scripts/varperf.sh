#!/bin/bash
cd /home/ubuntu/dev/bench
for n in default opt3 lto pgo pgo-lto; do
  DUR=6 WARM=2 COLD=3 python3 perf.py --label "variant-$n" --cwd ~/.cache/bs-perf/site/.ssr/dist --cmd "./server-$n --shards 1" --path / --path /_bs/0872b56a1d.css --out ~/.cache/bs-perf/variants.json
done
