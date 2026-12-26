#!/usr/bin/env bash
# Builds the wasm islands, loader and test site, then runs the Playwright (Python) browser tests.
# One-time setup:  python3 -m venv .venv && .venv/bin/pip install playwright && .venv/bin/playwright install --with-deps chromium
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$HOME/.blood/bin:$PATH"
# browser work runs only in the final visual phase (the browser test phase)
[ "${BS_VISUAL:-}" = 1 ] || { echo "skipped: browser tests run with BS_VISUAL=1 (final visual phase)"; exit 0; }
[ -x .venv/bin/python ] || { echo "missing .venv (see header)"; exit 2; }
# lean = the shipped loader (lifecycle scenarios skipped); full = the long loader, every scenario
blood build examples/site -o build/site >/dev/null
BS_LOADER=lean tools/build.sh build/_bs >/dev/null
.venv/bin/python test/browser/run.py --site build/site --root build/_bs --lean "$@"
BS_LOADER=full tools/build.sh build/_bs >/dev/null
exec .venv/bin/python test/browser/run.py --site build/site --root build/_bs "$@"
