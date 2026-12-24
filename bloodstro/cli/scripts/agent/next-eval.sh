#!/bin/bash
# Blood 0.0.22 vs 0.0.19, step 2 (after next-build.sh): unit tests with 0.0.22, a fresh seed per toolchain from the
# same tree, alternating `perf.sh cold` runs, a --self-profile of each seeded site compile, e2e with 0.0.22
set -u
B=/home/ubuntu/.cache/bs-build
T19=$B/tree; T22=$B/tree-next
in22() { ( . $B/blood-next/env.sh; "$@" ); }
in19() { ( export PATH=/home/ubuntu/.blood/bin:$PATH; "$@" ); }
echo "== unit tests 0.0.22"; in22 sh -c "cd $B/ws-next && blood test 2>&1 | grep -E 'passed|failed|FAIL|assert|error' | tail -8"
echo "== seeds"
in19 sh -c "cd $T19 && BLOODSTRO_SEED=$B/seed BLOODSTRO=$T19/bloodstro/cli/out/bloodstro bash bloodstro/cli/scripts/seed.sh 2>&1 | tail -1"
in22 sh -c "cd $T22 && BLOODSTRO_SEED=$B/seed-22 BLOODSTRO=$T22/bloodstro/cli/out/bloodstro bash bloodstro/cli/scripts/seed.sh 2>&1 | tail -1"
prof() { # $1 tag, $2 seed, $3 perf dir
  local G=$3/site/.bloodstro/gen D=$B/prof-$1; rm -rf $D; mkdir -p $D; cp -a $2/site-extras $D/db
  (cd $G && XDG_CACHE_HOME=$3/xdg /usr/bin/time -f "$1 site compile alone: wall %e cpu %U+%S rss %M KB" blood --db $D/db --store-branch site --self-profile build site.main -o $D/site --dev 2>&1 | grep -E "site compile alone|^check |^stage |^fallback_full_stage|^emit |^close |^rss:" | cut -c1-200)
}
for r in 1 2; do
  echo "== cold run $r 0.0.19"; in19 sh -c "cd $T19 && BS=$T19/bloodstro/cli/out/bloodstro BLOODSTRO_SEED=$B/seed BUDGET=0 TAIL=0 bash bloodstro/cli/scripts/perf.sh cold $B/perf19 2>&1 | grep -E '^wall|budget|failed|rror' | cut -c1-200"
  echo "== cold run $r 0.0.22"; in22 sh -c "cd $T22 && BS=$T22/bloodstro/cli/out/bloodstro BLOODSTRO_SEED=$B/seed-22 BUDGET=0 TAIL=0 bash bloodstro/cli/scripts/perf.sh cold $B/perf22 2>&1 | grep -E '^wall|budget|failed|rror' | cut -c1-200"
done
echo "== site compile profiles"
in19 prof 19 $B/seed $B/perf19
in22 prof 22 $B/seed-22 $B/perf22
echo "== e2e 0.0.22"; in22 sh -c "cd $T22 && E2E_TMP=$B/e2e-next bash bloodstro/cli/fixtures/e2e.sh 2>&1 | grep -E 'FAIL|checks' | tail -15"
