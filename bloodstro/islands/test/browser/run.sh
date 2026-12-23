#!/usr/bin/env bash
# Builds the wasm islands, loader and test site, then runs the Playwright (Python) browser tests.
# One-time setup:  python3 -m venv .venv && .venv/bin/pip install playwright && .venv/bin/playwright install --with-deps chromium
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$HOME/.blood/bin:$PATH"
[ -x .venv/bin/python ] || { echo "missing .venv (see header)"; exit 2; }
tools/build.sh build/_bs >/dev/null
blood build examples/site -o build/site >/dev/null
exec .venv/bin/python test/browser/run.py --site build/site --root build/_bs "$@"
