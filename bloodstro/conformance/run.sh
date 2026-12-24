#!/usr/bin/env bash
# Black-box conformance suite for Bloodstro. Exits non-zero on any failure.
#   bash conformance/run.sh            build the CLI privately, run every area
#   ONLY=routing,render bash ...       run selected areas (file names in areas/)
#   NOBUILD=1                          reuse conformance/out/bloodstro
set -u
export PATH=$HOME/.blood/bin:$PATH
HERE=$(cd "$(dirname "$0")" && pwd)
export BS_WS=${BS_WS:-$HOME/.cache/bs-conf-ws}
mkdir -p "$HERE/out" "$BS_WS"
cp -f "$HERE/../package.lock" "$BS_WS/package.lock" 2>/dev/null
if [ -z "${NOBUILD:-}" ]; then
  for i in 1 2 3 4; do
    nice -n 10 bash "$HERE/../cli/scripts/build.sh" >"$HERE/out/cli-build.log" 2>&1
    [ -x "$BS_WS/cli/out/bloodstro" ] && grep -q '^ok: built' "$HERE/out/cli-build.log" && break
    grep -q superseded "$HERE/out/cli-build.log" || break
    sleep 3
  done
  grep -q '^ok: built' "$HERE/out/cli-build.log" || { cat "$HERE/out/cli-build.log"; echo "CLI build failed"; exit 2; }
  cp -f "$BS_WS/cli/out/bloodstro" "$HERE/out/bloodstro"
fi
export BLOODSTRO="$HERE/out/bloodstro"
python3 "$HERE/run.py"
