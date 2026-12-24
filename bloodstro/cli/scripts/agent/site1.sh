#!/bin/sh
# one cold seeded site compile of the perf demo; env passes through
export PATH=$HOME/.blood/bin:$PATH XDG_CACHE_HOME=$HOME/.cache/bs-build/perf/xdg
S=$HOME/dev/bloodstro/cli/out/seed; P=$HOME/.cache/bs-build/perf
cd $P/site/.bloodstro/gen && rm -rf $P/t-site && cp -a $S/site $P/t-site
/usr/bin/time -f "$*: wall %e user %U sys %S maxrss %M KB" nice -n 10 blood --db $P/t-site --store-branch site build site.main -o $P/t.bin --dev 2>&1 | grep -E "wall|error" 
rm -rf $P/t-site $P/t.bin
