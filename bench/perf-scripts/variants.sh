#!/bin/bash
export PATH=$HOME/.blood/bin:$PATH BLOODSTRO_STORE=$HOME/.cache/bs-perf/store XDG_CACHE_HOME=$HOME/.cache/bs-perf/xdg
cd ~/.cache/bs-perf/site/.ssr/.bloodstro/gen
mkdir -p ~/.cache/bs-perf/var
for v in "opt3:--opt 3" "lto:--lto thin" "lto-opt3:--lto thin --opt 3" "pgogen:--pgo generate"; do
  n=${v%%:*}; f=${v#*:}
  s=$(date +%s); blood build site.main -o ~/.cache/bs-perf/var/server-$n $f 2>&1 | tail -2; echo "$n built in $(( $(date +%s)-s )) s: $(stat -c %s ~/.cache/bs-perf/var/server-$n 2>/dev/null)"
done
