#!/usr/bin/env bash
# One command: rebuild both sites (cold, warm, edit), serve them with one nginx config and their own servers, load-test,
# prove SSR renders per request, measure dev edit-to-served and the browser reload, write results/final.json and RESULTS.md.
# Exit status is non-zero when any correctness check fails (details in RESULTS.md "Correctness checks").
# Tunables (env): QUICK=1 smoke run; RUNS=5 BUILD_RUNS=10 DUR=10 WARM=5 DEV_RUNS=5; ONLY=astro|bloodstro; SKIP=build,dev,static,ssr,weight,lighthouse
# Run it alone: other CPU work (other agents' builds) shows up as "foreign cores" in the results and widens the ranges.
set -uo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.blood/bin:$PATH"
mkdir -p results work tools
if [ ! -x tools/oha ]; then
  curl -sSfL -o tools/oha https://github.com/hatoo/oha/releases/download/v1.17.0/oha-linux-amd64 && chmod +x tools/oha || { echo "cannot install oha" >&2; exit 2; }
fi
for t in nginx wrk node taskset curl rsync python3 blood; do command -v $t >/dev/null || { echo "missing tool: $t" >&2; exit 2; }; done
[ -d node_modules/playwright ] || npm ci --silent
(cd ../astro-compare && [ -d node_modules/astro ] || npm ci --silent)
python3 final.py; rc=$?
python3 render.py || rc=$((rc==0 ? 3 : rc))
echo "final.sh exit status: $rc"
exit $rc
