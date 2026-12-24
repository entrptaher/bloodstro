#!/bin/bash
export PATH=$HOME/.blood/bin:$PATH BLOODSTRO_STORE=$HOME/.cache/bs-perf/store XDG_CACHE_HOME=$HOME/.cache/bs-perf/xdg
cd ~/.cache/bs-perf/site/.ssr/.bloodstro/gen
V=~/.cache/bs-perf/var
for v in "pgo:--pgo use=$V/merged.profdata" "pgo-lto:--lto thin --pgo use=$V/merged.profdata"; do
  n=${v%%:*}; f=${v#*:}
  s=$(date +%s); blood build site.main -o $V/server-$n $f 2>&1 | tail -2; echo "$n built in $(( $(date +%s)-s )) s: $(stat -c %s $V/server-$n 2>/dev/null)"
done
