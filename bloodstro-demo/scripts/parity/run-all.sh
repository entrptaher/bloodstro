#!/usr/bin/env bash
# usage: run-all.sh [area ...]   the whole parity refresh: every demo check (or the ones named), every screenshot pair, then
# src/data/parity.json for both twins. Same env as conf.sh (BS_DEMO_WS, BS_DEMO_PORT, BLOODSTRO). One build slot at a time.
# Honest totals: every number comes from the per-area result JSON that conf.sh writes after deleting the old one (a crashed area
# has no file and counts as CRASH, never as the last run's numbers). Checks that need a browser are SKIP unless BS_VISUAL=1 and
# are counted apart from pass and fail. Exit code: 0 only when no area failed or crashed (skips alone do not fail the run).
set -u
H=$(cd "$(dirname "$0")" && pwd)
WS=${BS_DEMO_WS:-$HOME/.cache/bs-demo}
areas=("$@")
[ ${#areas[@]} -gt 0 ] || REPO=$(cd "$H/../../.." && pwd)
[ ${#areas[@]} -gt 0 ] || areas=($(ls "$REPO/bloodstro/conformance/areas"/demo_*.py | xargs -n1 basename | sed 's/\.py$//'))
rc=0
mkdir -p "$WS/results"
for a in "${areas[@]}"; do
  bash "$H/conf.sh" "$a" >"$WS/results/$a.log" 2>&1 || true
done
# totals come only from the JSON files of the areas that were asked for
python3 - "$WS/results" "${areas[@]}" <<'PY' || rc=1
import json, os, sys
res, areas = sys.argv[1], sys.argv[2:]
P = F = S = 0; bad = []
for a in areas:
    p = os.path.join(res, a + ".json")
    if not os.path.exists(p):
        print("%-18s CRASH (no result file; see %s.log)" % (a, os.path.join(res, a))); bad.append(a); continue
    r = json.load(open(p))["results"]
    sk = sum(1 for x in r if x.get("skip")); ps = sum(1 for x in r if x["ok"] and not x.get("skip")); fl = len(r) - ps - sk
    P += ps; F += fl; S += sk
    tag = "FAIL" if fl else ("SKIP" if sk and not ps else "ok")
    print("%-18s %3d/%-3d fail=%d skip=%d %s" % (a, ps, ps + fl, fl, sk, tag))
    for x in r:
        if not x["ok"] and not x.get("skip"): print("    FAILED:", x["name"])
    if fl: bad.append(a)
print("TOTAL %d passed, %d failed, %d skipped, %d crashed (of %d areas; %d checks run)" % (P, F, S, sum(1 for a in bad if not os.path.exists(os.path.join(res, a + ".json"))), len(areas), P + F))
sys.exit(1 if bad else 0)
PY
bash "$H/shots-all.sh" || rc=1   # SKIP unless BS_VISUAL=1
python3 "$H/../parity.py" || rc=1   # repo files only from the default workspace (or add --write)
exit $rc
