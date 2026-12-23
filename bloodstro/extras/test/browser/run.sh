#!/usr/bin/env bash
# Minifies the router and prefetch scripts, then runs the Playwright (Python) tests.
# Setup once (shared with islands): python3 -m venv ../islands/.venv && ../islands/.venv/bin/pip install playwright && ../islands/.venv/bin/playwright install chromium
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=${PY:-../islands/.venv/bin/python}
OUT=${BS_ASSETS_OUT:-/tmp/bs-extras-assets}
mkdir -p "$OUT"
ESB="${ESBUILD:-$(command -v esbuild || true)}"; [ -n "$ESB" ] || ESB="npx --yes esbuild@0.25"
for f in bs-router bs-prefetch; do
  $ESB assets/$f.js --minify --target=es2022 --format=iife --legal-comments=none --outfile="$OUT/$f.js" --log-level=warning
done
exec $PY test/browser/run.py --assets "$OUT" "$@"
