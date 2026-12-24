#!/usr/bin/env bash
# usage: run-all.sh [area ...]   the whole parity refresh: every demo check (or the ones named), every screenshot pair, then
# src/data/parity.json for both twins. Same env as conf.sh (BS_DEMO_WS, BS_DEMO_PORT, BLOODSTRO). One build slot at a time.
set -u
H=$(cd "$(dirname "$0")" && pwd)
areas=("$@")
[ ${#areas[@]} -gt 0 ] || areas=($(ls /home/ubuntu/dev/bloodstro/conformance/areas/demo_*.py | xargs -n1 basename | sed 's/\.py$//'))
for a in "${areas[@]}"; do echo "$a $(bash "$H/conf.sh" "$a" 2>&1 | tail -1)"; done
bash "$H/shots-all.sh"   # skipped unless BS_VISUAL=1
python3 "$H/../parity.py"   # repo files only from the default workspace (or add --write)
