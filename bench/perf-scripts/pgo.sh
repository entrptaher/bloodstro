#!/bin/bash
set -x
D=~/.cache/bs-perf/site/.ssr/dist; V=~/.cache/bs-perf/var; rm -rf $V/prof; mkdir -p $V/prof
cd $D; cp $V/server-pgogen ./server-pgogen
LLVM_PROFILE_FILE=$V/prof/%p.profraw setsid taskset -c 0-2 ./server-pgogen --shards 1 --port 4530 >/dev/null 2>&1 & SP=$!
sleep 2
for p in / /blog /about /blog/why-static-first /_bs/0872b56a1d.css /fonts/anton-400.woff2; do taskset -c 3-5 wrk -t2 -c32 -d4s http://127.0.0.1:4530$p >/dev/null; done
kill -9 $SP; sleep 2; ls -la $V/prof
/usr/lib/llvm-21/bin/llvm-profdata merge -o $V/merged.profdata $V/prof/*.profraw && ls -la $V/merged.profdata
