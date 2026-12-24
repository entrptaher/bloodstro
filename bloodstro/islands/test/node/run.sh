#!/usr/bin/env bash
# Non-browser loader test: builds the demo's islands with the current client runtime (tools/weight.sh) and drives the
# shipped lean loader over a fake DOM in node. usage: test/node/run.sh [OUT] (default ~/.cache/bs-islands-node)
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT=${1:-$HOME/.cache/bs-islands-node}
bash tools/weight.sh "$OUT" >/dev/null
node test/node/loader_smoke.mjs "$PWD/assets/bloodstro-islands.min.js" "$OUT/wasm/ThemeToggle.wasm"
echo "ok: lean loader hydrates and replays the island history"
# a page module with three islands: ThemeToggle is export 2 (islands/src/entry.blood entry_exports_many)
if [ -n "${PAGE_MODULE:-}" ]; then node test/node/loader_smoke.mjs "$PWD/assets/bloodstro-islands.min.js" "$PAGE_MODULE" "#2"; echo "ok: page module export #2"; fi
