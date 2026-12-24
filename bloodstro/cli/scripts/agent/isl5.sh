#!/bin/bash
# builds the 5 demo islands from a fresh seed isl database; env passes through (BLOOD_THREADS etc)
P=$HOME/.cache/bs-build/perf; export PATH=$HOME/.blood/bin:$PATH XDG_CACHE_HOME=$P/xdg
cd $P/site/.bloodstro/isl && rm -rf $P/t-isl && cp -a $HOME/.cache/bs-build/seed/isl $P/t-isl
/usr/bin/time -f "$1 5 islands: wall %e user %U sys %S rss %M" bash -c 'for t in 0 1 2 3 4; do cp entry/exports.$t.txt entry/exports.blood; blood --db '$P'/t-isl --store-branch isl build entry --target wasm32-unknown-unknown --emit cdylib --opt z -o '$P'/t$t.wasm >/dev/null 2>&1 || echo fail $t; done'
rm -rf $P/t-isl
