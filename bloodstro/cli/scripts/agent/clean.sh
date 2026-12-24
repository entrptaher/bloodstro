#!/bin/bash
# clean HEAD checkout (git archive only), build CLI, run build_cli + build_deploy
set -u
export PATH=$HOME/.blood/bin:$PATH
C=$HOME/.cache/bs-build/clean; rm -rf $C; mkdir -p $C
git -C ~/dev archive HEAD bloodstro workspace.blood package.lock 2>/dev/null | tar -x -C $C 2>/dev/null || git -C ~/dev archive HEAD bloodstro | tar -x -C $C
git -C ~/dev rev-parse --short HEAD > $C/HEAD
rsync -a ~/dev/bloodstro/extras/assets/dist/ $C/bloodstro/extras/assets/dist/
cd $C && BS_WS=$HOME/.cache/bs-build/clean-ws bash bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|" | tail -2
B=$C/bloodstro/cli/out/bloodstro; [ -x $B ] || { echo NO BINARY; exit 1; }
cd $C/bloodstro/conformance && BLOODSTRO=$B CONF_TMP=$HOME/.cache/bs-build/conf-clean CONF_PORT_BASE=4432 CONF_PORT_SPAN=6 ONLY=build_cli,build_deploy python3 run.py 2>&1 | tail -4
cp FAILURES.md $HOME/.cache/bs-build/clean-FAILURES.md
