#!/bin/bash
# extras split measurement, step 1: a starter project built with the private tree's CLI (its generated workspace)
set -u
export PATH=$HOME/.blood/bin:$PATH ESBUILD=$(ls ~/.npm/_npx/*/node_modules/esbuild/bin/esbuild | head -1)
B=$HOME/.cache/bs-build; T=$B/tree; S=$B/split
rm -rf $S; mkdir -p $S
cd $S && $T/bloodstro/cli/out/bloodstro new site > new.log 2>&1; echo "new rc $?"
cd $S/site && BLOODSTRO_STORE=$S/store BLOODSTRO_SEED=$B/seed /usr/bin/time -f "build wall %e cpu %U+%S rss %M KB" $T/bloodstro/cli/out/bloodstro build > ../build.log 2>&1; echo "build rc $?"; tail -1 ../build.log
ls .bloodstro/gen/_fw; grep -rl "bloodstro.extras" src | head -3
