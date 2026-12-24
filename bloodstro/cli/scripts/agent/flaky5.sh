#!/bin/bash
# 5 consecutive test.sh runs from the private tree at load >= 5 (adds nice-19 busy loops when the machine is quieter)
cd ~/.cache/bs-build/tree
export BS_WS=$HOME/.cache/bs-build/ws E2E_TMP=$HOME/.cache/bs-build/e2e-flaky
unset PORT
L=~/.cache/bs-build/flaky5.log; : > $L
for r in 1 2 3 4 5; do
  hogs=""
  load=$(cut -d' ' -f1 /proc/loadavg)
  if awk "BEGIN{exit !($load < 5)}"; then for h in 1 2 3 4 5 6; do nice -n 19 sh -c 'while :; do :; done' & hogs="$hogs $!"; done; sleep 20; fi
  start=$(cut -d' ' -f1 /proc/loadavg)
  BS_TIMEOUT=1800 ~/dev/_work/bin/bsrun bash bloodstro/cli/scripts/test.sh > ~/.cache/bs-build/flaky-run$r.log 2>&1; rc=$?
  end=$(cut -d' ' -f1 /proc/loadavg)
  [ -n "$hogs" ] && kill $hogs 2>/dev/null
  echo "run $r rc=$rc load start $start end $end hogs=$( [ -n "$hogs" ] && echo yes || echo no ) $(grep -E 'checks,' ~/.cache/bs-build/flaky-run$r.log) $(grep -E '^ok listed' ~/.cache/bs-build/flaky-run$r.log | grep -o 'passed=[0-9]* failed=[0-9]*')" >> $L
done
echo done >> $L
