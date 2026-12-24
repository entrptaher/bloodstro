#!/bin/bash
# Blood 0.0.22 evaluation, step 4: rebuild the CLI in tree-next (keeps its edits), unit tests, e2e
set -u
. /home/ubuntu/.cache/bs-build/blood-next/env.sh
B=$REAL_HOME/.cache/bs-build; T=$B/tree-next
rm -f $T/bloodstro/cli/out/bloodstro
(cd $T && BS_WS=$B/ws-next bash bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|$" | tail -4)
[ -x $T/bloodstro/cli/out/bloodstro ] || { echo "CLI FAILED"; exit 1; }
(cd $B/ws-next && blood test 2>&1 | grep -E "passed=|refused [a-z]" | head -6 | cut -c1-300)
cd $T && BLOODSTRO_SEED=$B/seed-22 E2E_TMP=$B/e2e-next bash bloodstro/cli/fixtures/e2e.sh 2>&1 | grep -E "FAIL|checks|error" | tail -20 | cut -c1-300
