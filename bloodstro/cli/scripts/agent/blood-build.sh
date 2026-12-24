#!/bin/bash
# builds the blood compiler from ~/.cache/bs-build/blood-src with its own store; a watchdog kills it when MemAvailable < 1500 MB
S=~/.cache/bs-build/blood-src; L=~/.cache/bs-build/blood-build.log
export PATH=$HOME/.blood/bin:$PATH
cd $S
( /usr/bin/time -f "BUILD wall %e cpu %U+%S rss %M KB" blood --db $HOME/.cache/bs-build/blood-src-db build --dev blood.drive.main -o $HOME/.cache/bs-build/blood-dev ) > $L 2>&1 &
B=$!
while kill -0 $B 2>/dev/null; do
  a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  if [ "$a" -lt 1500 ]; then echo "WATCHDOG: MemAvailable ${a} MB, killing" >> $L; pkill -TERM -P $B; kill $B; sleep 2; pkill -KILL -f "blood-src-db build"; break; fi
  sleep 3
done
wait $B; echo "EXIT $?" >> $L
