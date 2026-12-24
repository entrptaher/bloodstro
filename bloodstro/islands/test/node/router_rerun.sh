#!/usr/bin/env bash
# Router re-run test (router_rerun.mjs) over a built demo dist; jsdom is installed once into $JSDOM_DIR (default ~/.cache/bs-islands-node-deps).
# usage: test/node/router_rerun.sh <demo dist>
set -euo pipefail
DIST=${1:?usage: router_rerun.sh <demo dist>}
export JSDOM_DIR=${JSDOM_DIR:-$HOME/.cache/bs-islands-node-deps}
if [ ! -d "$JSDOM_DIR/node_modules/jsdom" ]; then mkdir -p "$JSDOM_DIR" && (cd "$JSDOM_DIR" && npm init -y >/dev/null && npm i --silent jsdom >/dev/null); fi
node "$(dirname "$0")/router_rerun.mjs" "$DIST"
