#!/bin/bash
# perf-09 A/B (content store cache): HEAD tree + perf-agent's rt/cli files -> private CLI -> demo SSR build (prep.sh form,
# cache rules off so several workers run) -> two server binaries from the same generated code: "after" as generated
# (ContentFs(content_box(opts))) and "before" with the handle forced to 0 (every collection() reads + decodes the file).
# Steps: tree | cli | site | ab (default: all). Workspace ~/.cache/bs-perf. Run under _work/bin/bsrun.
set -eu
export PATH=$HOME/.blood/bin:$PATH BLOODSTRO_STORE=$HOME/.cache/bs-perf/store XDG_CACHE_HOME=$HOME/.cache/bs-perf/xdg
export ESBUILD=${ESBUILD:-$(ls $HOME/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)}
R=/home/ubuntu/dev; W=$HOME/.cache/bs-perf; T=$W/tree
steps=${*:-tree cli site ab}
mkdir -p $W/xdg
[ -d $W/xdg/blood/pkgs ] || { mkdir -p $W/xdg/blood && cp -a $HOME/.cache/blood/pkgs $W/xdg/blood/pkgs; }
for s in $steps; do case $s in
tree)
  rm -rf $T.new; mkdir -p $T.new
  git -C $R archive HEAD bloodstro bloodstro-demo | tar -x -C $T.new
  [ -d $R/bloodstro/extras/assets/dist ] && rsync -a $R/bloodstro/extras/assets/dist/ $T.new/bloodstro/extras/assets/dist/
  # perf-agent's change only
  cp $R/bloodstro/rt/src/fastpath_cache.blood $R/bloodstro/rt/src/fastpath_tests.blood $T.new/bloodstro/rt/src/
  python3 $R/bloodstro/rt/patches/perf-09-content-cache.py $T.new/bloodstro/cli/src
  if [ -d $T ]; then rsync -a --delete --checksum $T.new/ $T/; rm -rf $T.new; else mv $T.new $T; fi ;;
cli)
  BS_WS=$W/core-ws bash $T/bloodstro/cli/scripts/build.sh 2>&1 | grep -v "^ *|" | tail -3
  ls -la $T/bloodstro/cli/out/bloodstro ;;
site)
  S=$W/site; rsync -a --delete --exclude .ssr --exclude dist --exclude .bloodstro $T/bloodstro-demo/ $S/
  bash $R/bench/perf-scripts/prep.sh
  (cd $S/.ssr && BLOODSTRO_HOME=$T/bloodstro $T/bloodstro/cli/out/bloodstro build 2>&1 | tail -4) ;;
ab)
  S=$W/site/.ssr; G=$S/.bloodstro/gen
  grep -q "content_box(opts)" $G/site/main.blood || { echo "generated main has no content cache" >&2; exit 1; }
  rm -rf $W/ab; mkdir -p $W/ab; cp -a $S/dist $W/ab/after
  cp -a $G $W/ab/gen0
  sed -i 's/bloodstro.rt.fastpath.content_box(opts)/0u64/' $W/ab/gen0/site/main.blood
  (cd $W/ab/gen0 && blood build site.main -o $W/ab/server-before 2>&1 | tail -2)
  cp -a $W/ab/after $W/ab/before; cp $W/ab/server-before $W/ab/before/server; rm -rf $W/ab/gen0
  ls -la $W/ab/after/server $W/ab/before/server ;;
esac; done
