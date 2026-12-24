#!/bin/bash
# --self-profile of the dev site compile (`blood build site.main --dev`) of the perf demo on a fresh copy of a seed db
# usage: devprof.sh [seed dir]   (after `perf.sh devstart|cold` left ~/.cache/bs-build/perf/site/.bloodstro/gen)
set -u
export PATH=$HOME/.blood/bin:$PATH XDG_CACHE_HOME=$HOME/.cache/bs-build/perf/xdg
SEED=${1:-$HOME/.cache/bs-build/seed-tree}; G=$HOME/.cache/bs-build/perf/site/.bloodstro/gen; T=$HOME/.cache/bs-build/devprof
rm -rf $T; mkdir -p $T; cp -a $SEED/site-extras $T/db
cd $G && /usr/bin/time -f "wall %e cpu %U+%S rss %M KB" blood --db $T/db --store-branch site --self-profile build site.main -o $T/site --dev 2>&1 | grep -v "^ *|" | head -45
