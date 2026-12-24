#!/bin/bash
# tree build + unit tests + e2e + compiler_check conformance (private tree)
set -u
export PATH=$HOME/.blood/bin:$PATH
/home/ubuntu/dev/bloodstro/cli/scripts/agent/tree.sh >/dev/null || { echo "TREE FAIL"; exit 1; }
cd ~/.cache/bs-build/tree && BS_WS=$HOME/.cache/bs-build/ws bash bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|" | tail -3
[ -x ~/.cache/bs-build/tree/bloodstro/cli/out/bloodstro ] || { echo "NO BINARY"; exit 1; }
(cd ~/.cache/bs-build/ws && blood test 2>&1 | grep -E "passed|failed|FAIL" | tail -5)
cd ~/.cache/bs-build/tree && E2E_TMP=$HOME/.cache/bs-build/e2e bash bloodstro/cli/fixtures/e2e.sh 2>&1 | grep -E "FAIL|checks" | tail -15
cd ~/.cache/bs-build/tree/bloodstro/conformance && for a in compiler_check build_cli; do BLOODSTRO=$HOME/.cache/bs-build/tree/bloodstro/cli/out/bloodstro CONF_TMP=$HOME/.cache/bs-build/conf CONF_PORT_BASE=4432 CONF_PORT_SPAN=6 ONLY=$a python3 run.py 2>&1 | tail -3; done
