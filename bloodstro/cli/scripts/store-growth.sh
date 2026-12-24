#!/usr/bin/env bash
# Regression test for compile-store growth: runs the e2e suite twice (fresh scratch dir each time, as agents do) against
# a private store and fails when the second run leaves more than one extra project database behind.
# Scratch projects must not leak databases: e2e keeps its own in the scratch dir, and auto-prune removes databases
# whose project is gone. usage: store-growth.sh   (env BLOODSTRO=binary; takes two e2e runs)
set -uo pipefail
export PATH=$HOME/.blood/bin:$PATH
HERE=$(cd "$(dirname "$0")/.." && pwd)
S=${GROWTH_STORE:-$HOME/.cache/bs-build/growth-store}
rm -rf "$S"; mkdir -p "$S"
export BLOODSTRO_STORE=$S
unset E2E_TMP E2E_STORE PORT
count() { ls "$S/db" 2>/dev/null | wc -l; }
c0=$(count)
bash "$HERE/fixtures/e2e.sh" > "$S.run1.log" 2>&1; r1=$?
c1=$(count)
bash "$HERE/fixtures/e2e.sh" > "$S.run2.log" 2>&1; r2=$?
c2=$(count)
echo "databases: start $c0, after run 1 $c1, after run 2 $c2 (e2e: $(tail -1 "$S.run1.log"); $(tail -1 "$S.run2.log"))"
echo "store size: $(du -sh "$S" | cut -f1)"
fail=0
[ $((c2 - c1)) -le 1 ] || { echo "FAIL store grew by $((c2 - c1)) databases on the second run"; fail=1; }
[ "$c1" -le 2 ] || { echo "FAIL first run left $c1 databases (want <= 2: the fixture site and its islands)"; fail=1; }
[ $r1 -eq 0 ] && [ $r2 -eq 0 ] || echo "note: e2e failures (exit $r1/$r2) do not decide this test; see $S.run1.log / $S.run2.log"
[ $fail -eq 0 ] && { echo "ok store does not grow across e2e runs"; rm -rf "$S" "$S.run1.log" "$S.run2.log"; }
exit $fail
