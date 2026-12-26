#!/usr/bin/env bash
# usage: scripts/build.sh [static|server]  (the demo's build.sh interface, for bench/final.sh --quick)
set -eu
export PATH="$HOME/.blood/bin:$PATH"
BS=${BLOODSTRO:-bloodstro}
cd "$(dirname "$0")/.."
if [ "${1:-static}" = server ]; then exec "$BS" build --output server; fi
exec "$BS" build
