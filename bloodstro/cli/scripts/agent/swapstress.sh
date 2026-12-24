#!/bin/bash
# dev swap race: 8 request loops (new connection per request) across N rebuilds; prints curl exit codes != 0
set -u
export PATH=$HOME/.blood/bin:$PATH
BS=${BS:?}; N=${N:-10}; P=${P:-4434}; W=~/.cache/bs-build/swap
export BLOODSTRO_STORE=$HOME/.cache/bs-build/perf1/cache/store XDG_CACHE_HOME=$HOME/.cache/bs-build/perf1/xdg
rm -rf $W; mkdir -p $W; "$BS" new $W/site >/dev/null 2>&1; cd $W/site
"$BS" dev --port $P > $W/dev.log 2>&1 & DP=$!
for i in $(seq 1 1500); do [ "$(curl -s -o /dev/null -w '%{http_code}' localhost:$P/)" = 200 ] && break; sleep 0.1; done
for k in 1 2 3 4 5 6 7 8; do ( while [ ! -e $W/stop ]; do curl -s -o /dev/null --max-time 10 -w '%{http_code}' http://127.0.0.1:$P/; echo " $? $(date +%s.%N)"; done ) > $W/poll$k.txt 2>&1 & done
for n in $(seq 1 $N); do
  c=$(grep -c '^rebuilt\|^started' $W/dev.log)
  sed -i "0,/<h1[^>]*>[^<]*/s//&x/" src/pages/index.bstro
  for i in $(seq 1 600); do [ $(grep -c '^rebuilt\|^started' $W/dev.log) -gt $c ] && break; sleep 0.1; done
  sleep 0.5
done
touch $W/stop; sleep 1
kill -TERM $DP; wait $DP 2>/dev/null
echo "requests: $(cat $W/poll*.txt | wc -l), rebuilds: $(grep -c '^rebuilt' $W/dev.log), failures by curl exit: $(cat $W/poll*.txt | awk '$2!=0{print $1"/"$2}' | sort | uniq -c | tr '\n' ' ')"
