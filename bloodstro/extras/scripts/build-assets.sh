#!/usr/bin/env bash
# Minifies assets/bs-router.js and assets/bs-prefetch.js into assets/dist/ (committed) and prints sizes.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:-assets/dist}; mkdir -p "$OUT"
ESB="${ESBUILD:-$(command -v esbuild || true)}"; [ -n "$ESB" ] || ESB="npx --yes esbuild@0.25"
for f in bs-router bs-prefetch; do
  $ESB assets/$f.js --minify --target=es2022 --format=iife --legal-comments=none --outfile="$OUT/$f.min.js" --log-level=warning
  echo "$f.min.js raw=$(wc -c < $OUT/$f.min.js) gzip=$(gzip -9c $OUT/$f.min.js | wc -c) brotli=$(brotli -c -q 11 $OUT/$f.min.js | wc -c)"
done
