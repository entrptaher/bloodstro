#!/bin/bash
set -u
export PATH=$HOME/.blood/bin:$PATH
cd ~/.cache/bs-build/tree && E2E_TMP=$HOME/.cache/bs-build/e2e bash bloodstro/cli/fixtures/e2e.sh 2>&1 | grep -E "FAIL|checks" | tail -10
cd ~/.cache/bs-build/tree/bloodstro/conformance && BLOODSTRO=$HOME/.cache/bs-build/tree/bloodstro/cli/out/bloodstro CONF_TMP=$HOME/.cache/bs-build/conf CONF_PORT_BASE=4432 CONF_PORT_SPAN=6 ONLY=build_cli python3 run.py 2>&1 | tail -2
