#!/bin/bash
# upper bound of what removing the per-request body clone saves: build the same server with the clone done twice
export PATH=$HOME/.blood/bin:$PATH BLOODSTRO_STORE=$HOME/.cache/bs-perf/store XDG_CACHE_HOME=$HOME/.cache/bs-perf/xdg
G=~/.cache/bs-perf/site/.ssr/.bloodstro/gen; D=~/.cache/bs-perf/dist8-after
F=$G/_fw/rt/src/assets.blood; cp $F /tmp/bsperf-assets.orig
python3 - "$F" <<'PY'
import sys
p=sys.argv[1]; s=open(p).read()
old="    http.Response { status: 200, content_type: a.content_type.clone(), headers: v.headers.clone(), body: .Bytes(v.body.clone()) }"
new="    let extra = v.body.clone()\n    let n2 = extra.len()\n    let b2 = v.body.clone()\n    http.Response { status: if n2 > 0 || b2.len() == 0 { 200 } else { 201 }, content_type: a.content_type.clone(), headers: v.headers.clone(), body: .Bytes(b2) }"
assert old in s; open(p,'w').write(s.replace(old,new))
PY
cd $G && blood build site.main -o $D/server-2clone 2>&1 | tail -1
cp /tmp/bsperf-assets.orig $F; rm /tmp/bsperf-assets.orig
cd $D; C=$(ls -S client/_bs/*.css | grep -v "\.br$\|\.gz$" | head -1 | sed 's#^client##')
for w in 1 3; do for b in server server-2clone server server-2clone; do
  setsid taskset -c 0-2 ./$b --shards $w --port 4586 >/dev/null 2>&1 & SP=$!; sleep 2.5
  for p in $C /fonts/anton-400.woff2; do echo "$w worker(s) $b $p $(taskset -c 3-5 wrk -t2 -c32 -d6s --latency http://127.0.0.1:4586$p | egrep 'Requests/sec|99%' | tr -s ' ' | tr '\n' ' ')"; done
  kill -- -$SP; sleep 1.5
done; done
