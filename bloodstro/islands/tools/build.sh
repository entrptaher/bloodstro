#!/usr/bin/env bash
# Builds the island wasm modules and the minified loader into OUT (default: build/_bs).
# Usage: tools/build.sh [OUT]
# Needs: blood (PATH), wasm-ld; optional wasm-opt (binaryen) and esbuild for size; set BS_NO_OPT=1 to skip them.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
OUT="${1:-build/_bs}"
mkdir -p "$OUT"
for n in counter theme_toggle search; do
  blood build "examples/$n/wasm" --target wasm32-unknown-unknown --emit cdylib --opt z -o "$OUT/$n.wasm" >/dev/null
  if [ -z "${BS_NO_OPT:-}" ] && command -v wasm-opt >/dev/null; then
    wasm-opt -Oz --all-features --strip-debug --strip-producers "$OUT/$n.wasm" -o "$OUT/$n.wasm.tmp" && mv "$OUT/$n.wasm.tmp" "$OUT/$n.wasm"
  fi
done
tools/minify.sh "$OUT/bloodstro-islands.js"
cp "$OUT/bloodstro-islands.js" assets/bloodstro-islands.min.js   # committed, so the cli can embed it without Node
ls -l "$OUT"
