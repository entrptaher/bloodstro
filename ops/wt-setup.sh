#!/usr/bin/env bash
# Usage from a Bloodstro worktree:  source ops/wt-setup.sh <agent-name>
# Gives the worktree private build/store/e2e dirs and shared read-only deps, then builds extras JS assets.
set -eu
NAME=${1:?agent name}
ROOT=$(git rev-parse --show-toplevel)
MAIN=/data/workspace/dev
export PATH="$HOME/.bun/bin:$HOME/.local/bin:$HOME/.blood/bin:$PATH"
export BLOOD_CACHE_MAX_GB=10
export BS_AGENT="$NAME"
export BS_ROOT="$HOME/.cache/bs-$NAME"
export BS_WS="$BS_ROOT/ws"
export BLOODSTRO_STORE="$BS_ROOT/store"
export E2E_TMP="$BS_ROOT/e2e"
export CONF_RUN_ID="wt-$NAME"
# XDG_CACHE_HOME must NOT be overridden: blood package provenance receipts live in ~/.cache/blood.
mkdir -p "$BS_ROOT" "$BS_WS" "$BLOODSTRO_STORE" "$E2E_TMP"
if [ ! -e "$ROOT/_work" ] && [ -d "$MAIN/_work" ]; then
    ln -s "$MAIN/_work" "$ROOT/_work"
elif [ -d "$ROOT/_work" ] && [ ! -e "$ROOT/_work/bin" ] && [ -d "$MAIN/_work/bin" ]; then
    ln -s "$MAIN/_work/bin" "$ROOT/_work/bin"
fi
if [ ! -e "$ROOT/astro-compare/node_modules" ] && [ -d "$MAIN/astro-compare/node_modules" ]; then
    ln -s "$MAIN/astro-compare/node_modules" "$ROOT/astro-compare/node_modules"
fi
bash "$ROOT/bloodstro/extras/scripts/build-assets.sh"

cat > "$BS_ROOT/env.sh" <<EOF
export PATH="\$HOME/.bun/bin:\$HOME/.local/bin:\$HOME/.blood/bin:\$PATH"
export BLOOD_CACHE_MAX_GB=10
export BS_AGENT="$NAME"
export BS_ROOT="$BS_ROOT"
export BS_WS="$BS_WS"
export BLOODSTRO_STORE="$BLOODSTRO_STORE"
export E2E_TMP="$E2E_TMP"
export CONF_RUN_ID="$CONF_RUN_ID"
EOF
