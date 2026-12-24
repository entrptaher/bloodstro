#!/bin/bash
# seeded cold site compile of the perf workspace with per-stage RSS (BLOOD=compiler)
set -u
export PATH=$HOME/.blood/bin:$PATH
C=~/.cache/bs-build/sprof; rm -rf $C; mkdir -p $C
cp -r ~/.cache/bs-build/perf/site/.bloodstro/gen $C/gen
cp -r ${SEEDPATH:-~/.cache/bloodstro/seed/${SEEDDB:-site-extras}} $C/db
# private blood cache (pkgs + the seed's k2-std), so objects can only come from the seed database
mkdir -p $C/xdg/blood; rsync -a --exclude '.*blood-tmp-*' ~/.cache/blood/pkgs $C/xdg/blood/
cp -r ${KSTD:-~/.cache/bloodstro/seed/k2-std} $C/xdg/blood/k2-std
export XDG_CACHE_HOME=$C/xdg
cd $C/gen
/usr/bin/time -f "wall %e cpu %U+%S rss %M KB" ${BLOOD:-blood} --db $C/db --self-profile-json build site.main -o $C/out ${BUILD_FLAGS:-} > $C/p.json 2> $C/p.log
tail -1 $C/p.log
python3 - $C/p.log <<'P'
import json,sys,re
t=open(sys.argv[1]).read()
i=t.find('{"profile"'); d=json.JSONDecoder().raw_decode(t[i:])[0]
for s in d['stages']:
    print("%-20s %8.0f ms  rss %+6d MB  peak %s" % (s['stage'], s['total_ns']/1e6, s.get('rss_delta_bytes',0)>>20, (s.get('rss_peak_bytes') or 0)>>20))
for k in d:
    if k not in ('stages',): print(k, str(d[k])[:300])
P
