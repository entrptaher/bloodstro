#!/bin/bash
# Blood 0.0.22 evaluation, step 1: copy of the private tree in tree-next, CLI built with the private 0.0.22
# (blood-next/env.sh); prints blood's errors
set -u
. /home/ubuntu/.cache/bs-build/blood-next/env.sh
B=$REAL_HOME/.cache/bs-build; T=$B/tree-next
[ -n "${KEEP:-}" ] || { rm -rf $T; cp -a $B/tree $T; rm -f $T/bloodstro/cli/out/bloodstro; }
blood --version
cd $T && BS_WS=$B/ws-next bash bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|$" | head -${LINES_OUT:-80}
[ -x $T/bloodstro/cli/out/bloodstro ] && echo "CLI BUILT" || echo "CLI FAILED"
