#!/usr/bin/env bash
# bundles src/blood.js (raw WebGL2, no dependencies) into dist/blood.js
set -euo pipefail
cd "$(dirname "$0")"
ESB=${ESBUILD:-$(ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)}
[ -n "$ESB" ] || ESB=npx
# the bundle has no imports, so NODE_PATH stays unset unless a caller points at modules on purpose
if [ -n "${BS_BLOOD_MODULES:-}" ]; then export NODE_PATH="$BS_BLOOD_MODULES"; fi
mkdir -p dist
"$ESB" src/blood.js --bundle --minify --format=esm --target=es2022 --legal-comments=none --outfile=dist/blood.js --log-level=warning
ls -l dist/blood.js | awk '{print $5" bytes raw"}'
gzip -9c dist/blood.js | wc -c | awk '{print $1" bytes gzip"}'
