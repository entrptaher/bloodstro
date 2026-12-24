#!/bin/bash
# static build of the e2e fixture (as e2e does it): which .br/.gz files a default static build writes
set -u
export PATH=$HOME/.blood/bin:$PATH ESBUILD=$(ls ~/.npm/_npx/*/node_modules/esbuild/bin/esbuild | head -1)
B=$HOME/.cache/bs-build; T=$B/tree
/home/ubuntu/dev/bloodstro/cli/scripts/agent/tree.sh >/dev/null
rm -f $T/bloodstro/cli/out/bloodstro
(cd $T && BS_WS=$B/ws bash bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|" | tail -2)
S=$B/sbr; rm -rf $S $S.store; cp -r $T/bloodstro/cli/fixtures/site $S; rm -rf $S/.bloodstro $S/dist
sed -i 's/output: .Server,\?/output: .Static,/;s/output: .Server$/output: .Static/' $S/bloodstro.config.blood
cd $S && BLOODSTRO_STORE=$S.store BLOODSTRO_SEED=$B/seed $T/bloodstro/cli/out/bloodstro build > $S.log 2>&1; echo "build rc $?"
find dist -name '*.br' -o -name '*.gz' | head; grep -i "precompress\|500" $S.log | head -5
