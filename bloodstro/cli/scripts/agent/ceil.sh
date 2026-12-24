#!/bin/bash
# BLOOD=<compiler binary> (default `blood`); ceiling of the incremental-staging win: seeded cold site compile vs. same compile on a warm db with a body-only edit
set -u
export PATH=$HOME/.blood/bin:$PATH
P=~/.cache/bs-build/perf; C=~/.cache/bs-build/ceil${BLOOD:+-patched}; rm -rf $C; mkdir -p $C
cp -r $P/site/.bloodstro/gen $C/gen
cd $C/gen
prof() { /usr/bin/time -f "$1 wall %e cpu %U+%S rss %M KB" ${BLOOD:-blood} --db $C/db --self-profile-json build site.main -o $C/out-$1 > $C/$1.json 2> $C/$1.log; tail -1 $C/$1.log; python3 -c "
import json,sys
d=json.load(open('$C/$1.json'))
def walk(o):
  if isinstance(o,dict):
    for k,v in o.items():
      if k=='fallback': print('  fallback',v)
      walk(v)
  elif isinstance(o,list):
    for v in o: walk(v)
walk(d)" 2>&1 | sort | uniq -c | head; }
# 1: seeded cold (seed db copy, content-addressed hard links not needed here)
cp -r ~/.cache/bs-build/seed/site-extras $C/db
prof cold
# 2: same project again, no change
prof same
# 3: body-only edit of one page fn
f=site/c/pages__styles__plain.blood; echo "edit $f"
sed -i '0,/Plain HTML | Field/s/Plain HTML | Field/Plain HTML! | Field/' "$f"; grep -c 'Plain HTML!' "$f"
prof body
# 4: one new plain fn in an existing file (born declaration outside an added file)
printf '\npub fn bs_probe_x() -> u64 { 3 }\n' >> site/c/pages__styles__plain.blood
prof newfn
# 5: one new file holding one plain fn (the admitted case)
printf 'namespace site.c.bs_probe_file\n\npub fn bs_probe_y() -> u64 { 4 }\n' > site/c/bs_probe_file.blood
prof newfile
