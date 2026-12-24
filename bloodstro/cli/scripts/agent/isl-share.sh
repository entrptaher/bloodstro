#!/bin/bash
set -u
/home/ubuntu/dev/bloodstro/cli/scripts/agent/tree.sh >/dev/null || exit 1
cd ~/.cache/bs-build/tree && BS_WS=$HOME/.cache/bs-build/ws bash bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|" | tail -2
cd ~/.cache/bs-build/tree && BS=$HOME/.cache/bs-build/tree/bloodstro/cli/out/bloodstro BLOODSTRO_SEED=$HOME/.cache/bs-build/seed BUDGET=0 bash bloodstro/cli/scripts/perf.sh cold 2>&1 | tail -25
