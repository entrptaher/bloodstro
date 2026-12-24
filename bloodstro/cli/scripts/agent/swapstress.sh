#!/bin/bash
# dev swap race (ZERO-GAPS #19/#19b): 8 request loops (a new connection per request) across N rebuilds of a
# `bloodstro new` site; prints the request count and curl exit codes != 0 (expected: none).
# BS=<cli> [N=10] [P=4434] [LOAD=0: number of busy loops to run meanwhile] bash swapstress.sh
set -u
export PATH=$HOME/.blood/bin:$PATH
BS=${BS:?}; N=${N:-10}; P=${P:-4434}; LOAD=${LOAD:-0}
C=$HOME/.cache/bs-build/swapcache; W=$HOME/.cache/bs-build/swap
# private store and blood cache (pkgs copied from the shared one, read only), kept between runs
mkdir -p "$C/xdg/blood" "$C/store"
rsync -a --exclude '.*blood-tmp-*' "$HOME/.cache/blood/pkgs" "$C/xdg/blood/"
export BLOODSTRO_STORE=$C/store XDG_CACHE_HOME=$C/xdg
rm -rf "$W"; mkdir -p "$W"; "$BS" new "$W/site" >/dev/null 2>&1; cd "$W/site" || exit 2
LP=""
for k in $(seq 1 "$LOAD"); do ( while [ ! -e "$W/stop" ]; do :; done ) & LP="$LP $!"; done
"$BS" dev --port "$P" > "$W/dev.log" 2>&1 & DP=$!
cleanup() { touch "$W/stop"; kill -TERM $DP 2>/dev/null; wait $DP 2>/dev/null; for p in $LP; do kill $p 2>/dev/null; done; }
trap cleanup EXIT
for i in $(seq 1 3000); do
  [ "$(curl -s --max-time 2 -o /dev/null -w '%{http_code}' localhost:$P/)" = 200 ] && break
  kill -0 $DP 2>/dev/null || { tail -5 "$W/dev.log"; echo "dev exited"; exit 2; }
  grep -q '^error' "$W/dev.log" && { tail -20 "$W/dev.log"; echo "build failed"; exit 2; }
  sleep 0.1
done
[ "$(curl -s --max-time 2 -o /dev/null -w '%{http_code}' localhost:$P/)" = 200 ] || { tail -5 "$W/dev.log"; echo "dev did not start"; exit 2; }
for k in 1 2 3 4 5 6 7 8; do ( while [ ! -e "$W/stop" ]; do curl -s -o /dev/null --max-time 10 -w '%{http_code}' http://127.0.0.1:$P/; echo " $? $(date +%s.%N)"; done ) > "$W/poll$k.txt" 2>&1 & done
for n in $(seq 1 "$N"); do
  c=$(grep -c '^rebuilt\|^started' "$W/dev.log")
  sed -i "0,/<h1[^>]*>[^<]*/s//&x/" src/pages/index.bstro
  for i in $(seq 1 1200); do [ "$(grep -c '^rebuilt\|^started' "$W/dev.log")" -gt "$c" ] && break; sleep 0.1; done
  sleep 0.5
done
touch "$W/stop"; sleep 1
cleanup; trap - EXIT
fails=$(cat "$W"/poll*.txt | awk '$2!=0{print $1"/"$2}' | sort | uniq -c | tr '\n' ' ')
echo "requests: $(cat "$W"/poll*.txt | wc -l), rebuilds: $(grep -c '^rebuilt' "$W/dev.log"), load loops: $LOAD, failures by curl exit: ${fails:-none}"
[ -z "$fails" ] && [ "$(grep -c '^rebuilt' "$W/dev.log")" -ge "$N" ]
