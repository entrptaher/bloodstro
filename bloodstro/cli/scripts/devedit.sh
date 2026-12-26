#!/usr/bin/env bash
# dev text-edit latency on a private copy of bloodstro-demo: edit about.bstro text, time until the new text is served
set -u
REPO=${REPO:-$(cd "$(dirname "$0")/../../.." && pwd)}
W=${TMPDIR:-$HOME/.cache}/bloodstro-devedit; P=${PORT:-4416}
rm -rf $W; mkdir -p $W; git -C "$REPO" archive ${REV:-HEAD} bloodstro-demo | tar -x -C $W --strip-components=1
command -v esbuild >/dev/null || export ESBUILD=$(ls $HOME/.npm/_npx/*/node_modules/esbuild/bin/esbuild | head -1)
cd $W
nice -n 10 $BLOODSTRO dev --port $P > $W/dev.log 2>&1 &
DP=$!
for i in $(seq 1 600); do curl -s -o /dev/null localhost:$P/about/ && break; sleep 0.5; done
for n in 1 2 3 4; do
  sleep 2
  tok="EDIT$RANDOM$n"
  t0=$(date +%s.%N)
  python3 - "$tok" <<'PY'
import sys,re
p='src/pages/about.bstro'; t=open(p).read()
t=re.sub(r'<h1>[^<]*</h1>', '<h1>About '+sys.argv[1]+'</h1>', t, count=1)
open(p,'w').write(t)
PY
  for i in $(seq 1 400); do curl -s localhost:$P/about | grep -q "$tok" && break; sleep 0.02; done
  t1=$(date +%s.%N)
  echo "edit $n: $(awk "BEGIN{printf \"%.2f\", $t1-$t0}") s"
done
kill $DP; sleep 1; pkill -P $DP 2>/dev/null; kill $(cat $W/.bloodstro/*.pid 2>/dev/null) 2>/dev/null
grep -c "blood build skipped" $W/dev.log
