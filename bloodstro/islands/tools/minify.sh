#!/usr/bin/env bash
# tools/minify.sh OUT [SRC=bloodstro-islands.js]: minifies assets/SRC to OUT. Uses esbuild from PATH, $ESBUILD, or npx.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$1"
SRC="${2:-bloodstro-islands.js}"
ESB="${ESBUILD:-$(command -v esbuild || true)}"
if [ -z "$ESB" ]; then ESB="npx --yes esbuild@0.25"; fi
$ESB "assets/$SRC" --minify --target=es2022 --format=esm --legal-comments=none --outfile="$OUT" --log-level=warning
