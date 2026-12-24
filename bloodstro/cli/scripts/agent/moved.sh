#!/bin/bash
set -u
export PATH=$HOME/.blood/bin:$PATH ESBUILD=$(ls ~/.npm/_npx/*/node_modules/esbuild/bin/esbuild | head -1)
B=$HOME/.cache/bs-build/clean/bloodstro/cli/out/bloodstro; W=$HOME/.cache/bs-build/moved; rm -rf $W; mkdir -p $W
cp -r $HOME/.cache/bs-build/clean/bloodstro/cli/fixtures/site $W/site
cd $W/site && BLOODSTRO_HOME=$HOME/.cache/bs-build/clean/bloodstro $B build > $W/build.log 2>&1; echo "build rc $?"; ls dist | head
mv dist $W/deployed && rm -rf $W/site
cd / && $W/deployed/server --port 4437 > $W/srv.log 2>&1 & S=$!
for i in $(seq 60); do curl -s -o /dev/null localhost:4437/ && break; sleep 0.5; done
for p in / /about /blog /posts; do echo "$p $(curl -s -o /dev/null -w '%{http_code}' -H 'Host: localhost' localhost:4437$p)"; done
kill $S; sleep 1; pkill -f "deployed/server" ; grep -i "content store\|error" $W/srv.log | head -3
