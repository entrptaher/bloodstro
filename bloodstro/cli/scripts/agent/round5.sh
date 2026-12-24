#!/bin/bash
# tree + rt-sitemap/rt-precompress applied to the tree's rt, CLI build, unit tests, e2e, perf.sh devstart (seed-tree)
set -u
export PATH=$HOME/.blood/bin:$PATH
/home/ubuntu/dev/bloodstro/cli/scripts/agent/tree.sh >/dev/null || { echo "TREE FAIL"; exit 1; }
T=$HOME/.cache/bs-build/tree
for p in rt-sitemap rt-precompress; do python3 $T/bloodstro/cli/scripts/patches/$p.py $T/bloodstro/rt/src; done
rm -f $T/bloodstro/cli/out/bloodstro
cd $T && BS_WS=$HOME/.cache/bs-build/ws bash bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|" | tail -8
[ -x $T/bloodstro/cli/out/bloodstro ] || { echo "NO BINARY"; exit 1; }
(cd ~/.cache/bs-build/ws && blood test 2>&1 | grep -E "passed|failed|FAIL|assert" | tail -6)
cd $T && E2E_TMP=$HOME/.cache/bs-build/e2e bash bloodstro/cli/fixtures/e2e.sh 2>&1 | grep -E "FAIL|checks|precompress" | tail -10
cd $T && BLOODSTRO_SEED=$HOME/.cache/bs-build/seed-tree BLOODSTRO_TIMING=1 BS=$T/bloodstro/cli/out/bloodstro BUDGET=0 bash bloodstro/cli/scripts/perf.sh devstart
