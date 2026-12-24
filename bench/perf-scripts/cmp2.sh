#!/bin/bash
D=~/.cache/bs-perf/site/.ssr/dist
cd $D; setsid ./server --port 4501 >/dev/null 2>&1 & A=$!
cd ~/.cache/bs-perf/solo; setsid ./app --port 4502 >/dev/null 2>&1 & B=$!
sleep 2
for p in / /about /blog /blog/why-static-first /search /gallery /fonts /_bs/0872b56a1d.css /fonts/anton-400.woff2 /favicon.svg /nope.css; do
  for ae in "" "gzip" "br, gzip"; do
    x=$(curl -s -D- -H "accept-encoding: $ae" localhost:4501$p | grep -avi "^date:\|x-request-id" | md5sum); y=$(curl -s -D- -H "accept-encoding: $ae" localhost:4502$p | grep -avi "^date:\|x-request-id" | md5sum)
    [ "$x" = "$y" ] && echo "same $p [$ae]" || echo "DIFF $p [$ae]"
  done
done
E=$(curl -sI localhost:4502/_bs/0872b56a1d.css | grep -i etag | tr -d '\r' | cut -d' ' -f2); curl -s -o /dev/null -w "304 check: %{http_code}\n" -H "If-None-Match: $E" localhost:4502/_bs/0872b56a1d.css
kill -- -$A -$B
