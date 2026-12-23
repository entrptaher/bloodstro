#!/bin/bash
# usage: parity.sh <dir of md files>
IN=${1:-/home/ubuntu/dev/astro-compare/src/content/blog}
rm -rf /tmp/bs-in /tmp/bs-out /tmp/astro-out; mkdir -p /tmp/bs-in /tmp/astro-out
for f in $IN/*.md; do
  b=$(basename $f)
  python3 - "$f" "/tmp/bs-in/$b" <<'PY'
import sys,re
s=open(sys.argv[1]).read()
open(sys.argv[2],'w').write(s)
PY
done
cd /home/ubuntu/dev/_work/content
BS_DUMP_IN=/tmp/bs-in BS_DUMP_OUT=/tmp/bs-out ./t.sh test -k "dump rendered" 2>&1 | tail -3
cd /home/ubuntu/dev/astro-compare
for f in /tmp/bs-in/*.md; do
  b=$(basename $f)
  # strip frontmatter for the reference renderer
  python3 - "$f" > /tmp/body.md <<'PY'
import sys,re
s=open(sys.argv[1]).read()
m=re.match(r'^---\n.*?\n---\n',s,re.S)
print(s[m.end():] if m else s,end='')
PY
  node _ref_render.mjs /tmp/body.md > /tmp/astro-out/$b.html 2>/dev/null
  sed -i -e :a -e '/^\n*$/{$d;N;ba' -e '}' /tmp/astro-out/$b.html
  # normalise: drop code blocks (highlighter differs), trailing newlines
  python3 - /tmp/bs-out/$b.html /tmp/astro-out/$b.html $b <<'PY'
import sys,re
a=open(sys.argv[1]).read().rstrip('\n'); b=open(sys.argv[2]).read().rstrip('\n')
def norm(x):
    x=re.sub(r'<pre[^>]*>.*?</pre>','<PRE/>',x,flags=re.S)
    x=re.sub(r'<img [^>]*>','<IMG/>',x)
    return x
a,b=norm(a),norm(b)
if a==b: print("SAME ",sys.argv[3])
else:
    import difflib
    print("DIFF ",sys.argv[3])
    for l in list(difflib.unified_diff(b.split('\n'),a.split('\n'),'astro','bloodstro',lineterm='',n=0))[:14]: print("   ",l[:240])
PY
done
