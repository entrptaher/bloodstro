#!/bin/bash
set -u
export PATH=$HOME/.blood/bin:$PATH
C=~/.cache/bs-build/sprof; rm -rf $C; mkdir -p $C
cp -r ~/.cache/bs-build/perf/site/.bloodstro/gen $C/gen
cp -r ~/.cache/bloodstro/seed/site-extras $C/db
export XDG_CACHE_HOME=~/.cache/bs-build/perf/xdg
cd $C/gen
for step in check build; do
  if [ $step = check ]; then cmd="check site.main"; else cmd="build site.main -o $C/out"; fi
  /usr/bin/time -f "$step wall %e cpu %U+%S rss %M KB" blood --db $C/db --self-profile-json $cmd > $C/$step.json 2> $C/$step.log
  tail -1 $C/$step.log; grep -o '"fallback":"[a-z_]*"' $C/$step.log | sort | uniq -c
  python3 - $C/$step.log <<'P'
import json,sys
t=open(sys.argv[1]).read(); i=t.find('{"profile"')
if i<0: print(t[-500:]); sys.exit()
d=json.JSONDecoder().raw_decode(t[i:])[0]
print('  ', ' '.join("%s:%+d" % (s['stage'], s.get('rss_delta_bytes',0)>>20) for s in d['stages'] if abs(s.get('rss_delta_bytes',0))>>20 > 5))
P
done
