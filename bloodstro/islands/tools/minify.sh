#!/usr/bin/env bash
# Minifies assets/bloodstro-islands.js to the given path. Uses esbuild from PATH, $ESBUILD, or npx.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$1"
ESB="${ESBUILD:-$(command -v esbuild || true)}"
if [ -z "$ESB" ]; then ESB="npx --yes esbuild@0.25"; fi
$ESB assets/bloodstro-islands.js --minify --target=es2022 --format=esm --legal-comments=none --outfile="$OUT" --log-level=warning
