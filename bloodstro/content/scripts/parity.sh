#!/bin/bash
# Compare Bloodstro's markdown HTML with Astro 7's for every .md file in a directory.
# Code blocks and images are masked (highlighter markup and image handling differ by design).
# Usage: parity.sh [dir]   (default: the Astro twin's blog content)
IN=${1:-$(cd "$(dirname "$0")/../../.." && pwd)/astro-compare/src/content/blog}
HERE=$(cd "$(dirname "$0")" && pwd)
rm -rf /tmp/bs-in /tmp/bs-out /tmp/astro-out; mkdir -p /tmp/bs-in /tmp/astro-out
cp "$IN"/*.md /tmp/bs-in/
BS_DUMP_IN=/tmp/bs-in BS_DUMP_OUT=/tmp/bs-out "$HERE/standalone.sh" test -k "dump rendered" 2>&1 | tail -1
same=0; diff=0
for f in /tmp/bs-in/*.md; do
  b=$(basename "$f")
  python3 - "$f" > /tmp/body.md <<'PY'
import sys,re
s=open(sys.argv[1]).read()
m=re.match(r'^---\n.*?\n---\n',s,re.S)
print(s[m.end():] if m else s,end='')
PY
  node "$HERE/parity_ref.mjs" /tmp/body.md > "/tmp/astro-out/$b.html" 2>"/tmp/astro-out/$b.headings.json"
  res=$(python3 - "/tmp/bs-out/$b.html" "/tmp/astro-out/$b.html" "/tmp/bs-out/$b.headings.json" "/tmp/astro-out/$b.headings.json" "$b" <<'PY'
import sys,re,json,difflib
a=open(sys.argv[1]).read().rstrip('\n'); b=open(sys.argv[2]).read().rstrip('\n')
def norm(x):
    x=re.sub(r'<pre[^>]*>.*?</pre>','<PRE/>',x,flags=re.S)
    return re.sub(r'<img [^>]*>','<IMG/>',x)
ha=json.load(open(sys.argv[3])); hb=json.load(open(sys.argv[4]))
ha=[(h['depth'],h['slug'],h['text']) for h in ha]; hb=[(h['depth'],h['slug'],h['text']) for h in hb]
a,b=norm(a),norm(b)
if a==b and ha==hb: print("SAME",sys.argv[5])
else:
    print("DIFF",sys.argv[5])
    for l in list(difflib.unified_diff(b.split('\n'),a.split('\n'),'astro','bloodstro',lineterm='',n=0))[:14]: print("   ",l[:240])
    if ha!=hb: print("    headings differ", hb, ha)
PY
)
  echo "$res"
done
