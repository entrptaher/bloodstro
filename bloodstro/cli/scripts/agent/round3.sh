#!/bin/bash
set -u
export PATH=$HOME/.blood/bin:$PATH
/home/ubuntu/dev/bloodstro/cli/scripts/agent/tree.sh >/dev/null || { echo "TREE FAIL"; exit 1; }
python3 ~/.cache/bs-build/tree/bloodstro/cli/scripts/patches/rt-sitemap.py ~/.cache/bs-build/tree/bloodstro/rt/src
cd ~/.cache/bs-build/tree && BS_WS=$HOME/.cache/bs-build/ws bash bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|" | tail -15
[ -x ~/.cache/bs-build/tree/bloodstro/cli/out/bloodstro ] || { echo "NO BINARY"; exit 1; }
(cd ~/.cache/bs-build/ws && blood test 2>&1 | grep -E "passed|failed|FAIL|assert" | tail -8)
cd ~/.cache/bs-build/tree/bloodstro/conformance && for a in build_sitemap; do BLOODSTRO=$HOME/.cache/bs-build/tree/bloodstro/cli/out/bloodstro CONF_TMP=$HOME/.cache/bs-build/conf CONF_PORT_BASE=4432 CONF_PORT_SPAN=6 ONLY=$a python3 run.py 2>&1 | grep -v "^PASS" | tail -30; done
