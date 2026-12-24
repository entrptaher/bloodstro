#!/bin/bash
# Blood 0.0.22 evaluation, step 3: refused/failed unit tests listed, e2e with the 0.0.22 CLI and seed
set -u
. /home/ubuntu/.cache/bs-build/blood-next/env.sh
B=$REAL_HOME/.cache/bs-build; T=$B/tree-next
(cd $B/ws-next && blood test 2>&1 | grep -iE "refused|rejected|failed|FAIL" | grep -v "failed=0" | head -20 | cut -c1-300)
cd $T && BLOODSTRO_SEED=$B/seed-22 E2E_TMP=$B/e2e-next bash bloodstro/cli/fixtures/e2e.sh 2>&1 | grep -E "FAIL|checks|error" | tail -20 | cut -c1-300
