#!/bin/bash
# Builds the blood compiler (dev build, docs/compiler-workflow.md) from ~/.cache/bs-build/blood-src (a copy of
# _ref/blood, MIT; LICENSE and THIRD-PARTY-NOTICES.md kept) with its own database and blood cache. Watchdogs stop it
# when MemAvailable < 1500 MB, swap in use grows by more than ${SWAP_CAP_MB:-1500} MB, or the database + cache pass
# ${DISK_CAP_MB:-4000} MB. Samples every 30 s go to the log. Lead's idle-machine window only (peak RSS 2.7 GB seen).
# usage: blood-build.sh [fresh]   (fresh: recopy the source from _ref/blood first)
S=$HOME/.cache/bs-build/blood-src; L=$HOME/.cache/bs-build/blood-build.log
DB=$HOME/.cache/bs-build/blood-src-db; X=$HOME/.cache/bs-build/blood-src-xdg
export PATH=$HOME/.blood/bin:$PATH XDG_CACHE_HOME=$X
if [ "${1:-}" = fresh ] || [ ! -d $S ]; then
  rm -rf $S; mkdir -p $S; (cd /home/ubuntu/dev/_ref/blood && tar --exclude .git -cf - .) | tar -xf - -C $S
fi
mkdir -p $X/blood; [ -d $X/blood/pkgs ] || rsync -a --exclude '.*blood-tmp-*' $HOME/.cache/blood/pkgs $X/blood/
cd $S
: > $L
( /usr/bin/time -f "BUILD wall %e cpu %U+%S rss %M KB" blood --db $DB build --dev blood.drive.main -o $HOME/.cache/bs-build/blood-dev ) >> $L 2>&1 &
B=$!
n=0
swap0=$(awk '/SwapTotal/{t=$2} /SwapFree/{f=$2} END {print int((t-f)/1024)}' /proc/meminfo)
while kill -0 $B 2>/dev/null; do
  a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  d=$(du -sm $DB $X 2>/dev/null | awk '{s+=$1} END {print s+0}')
  sw=$(( $(awk '/SwapTotal/{t=$2} /SwapFree/{f=$2} END {print int((t-f)/1024)}' /proc/meminfo) - swap0 ))
  n=$((n+1)); [ $((n % 10)) = 0 ] && echo "SAMPLE $(date +%H:%M:%S) mem_avail ${a}MB swap +${sw}MB db+cache ${d}MB rss $(ps -o rss= -p "$(pgrep -f "blood --db $DB build" | tail -1)" 2>/dev/null | tr -d " ")KB" >> $L
  if [ "$a" -lt 1500 ] || [ "$d" -gt "${DISK_CAP_MB:-4000}" ] || [ "$sw" -gt "${SWAP_CAP_MB:-1500}" ]; then
    echo "WATCHDOG: mem_avail ${a} MB, swap +${sw} MB, db+cache ${d} MB: stopping" >> $L
    pkill -TERM -P $B; kill $B 2>/dev/null; sleep 2; pkill -KILL -f "blood --db $DB build"; break
  fi
  sleep 3
done
wait $B; echo "EXIT $?" >> $L
