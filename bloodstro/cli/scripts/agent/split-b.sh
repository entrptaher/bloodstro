#!/bin/bash
# extras split measurement, step 2 (after split-a.sh): the starter's generated workspace compiled three ways from a copy
# of the same seed database (seed/site-extras), blood --self-profile: v0 no extras member (as generated), v1 + full
# extras (image, brotli), v2 + extras without img*/image_service (image) and fonts (brotli). One compile at a time.
set -u
export PATH=$HOME/.blood/bin:$PATH
B=$HOME/.cache/bs-build; S=$B/split; FW=$B/tree/bloodstro
G0=$S/site/.bloodstro/gen
mk() { # $1 variant dir, $2 extras mode (none|full|core)
  local V=$S/$1; rm -rf $V; cp -a $G0 $V; rm -rf $V/.blood $V/package.lock
  if [ "$2" != none ]; then
    mkdir -p $V/_fw/extras; cp -a $FW/extras/package.blood $V/_fw/extras/; mkdir -p $V/_fw/extras/src
    for f in $FW/extras/src/*.blood; do case $(basename $f) in *_tests.blood) continue;; esac; cp $f $V/_fw/extras/src/; done
    sed -i 's#source: .Path { path: "../content" }#source: .Path { path: "../content" }#' $V/_fw/extras/package.blood
    if [ "$2" = core ]; then
      rm -f $V/_fw/extras/src/img*.blood $V/_fw/extras/src/image_service.blood $V/_fw/extras/src/fonts.blood
      sed -i '/Dep { name: "image"/d; /Dep { name: "brotli"/d' $V/_fw/extras/package.blood
    fi
    sed -i 's#"_fw/content"#"_fw/content", "_fw/extras"#' $V/workspace.blood
    grep -q '_fw/extras' $V/workspace.blood || echo "WARN workspace member not added ($1)"
    sed -i 's#\(Dep { name: "bloodstro.content", source: .Path { path: "../_fw/content" }\)\([^}]*\)}#&\n        Dep { name: "bloodstro.extras", source: .Path { path: "../_fw/extras" }\2}#' $V/site/package.blood
  fi
  (cd $V && blood pkg lock --offline > $V.lock.log 2>&1 || blood pkg lock > $V.lock.log 2>&1) || { echo "LOCK FAIL $1"; tail -3 $V.lock.log; }
}
run() { # $1 variant
  local V=$S/$1 D=$S/db-$1; rm -rf $D; cp -a $B/seed/site-extras $D
  (cd $V && /usr/bin/time -f "$1: wall %e cpu %U+%S peak rss %M KB" blood --db $D --store-branch site --self-profile build site.main -o $S/bin-$1 --dev > $S/$1.prof 2>&1); tail -1 $S/$1.prof
  grep -E "^stage |^fallback_full_stage|^check |^close " $S/$1.prof | awk '{print "   ", $1, $2" ms", $(NF-1), $NF}'
  grep -E "rejected|error:" $S/$1.prof | head -3
  rm -rf $D
}
for v in v0:none v1:full v2:core; do mk ${v%%:*} ${v#*:}; done
grep -c "bloodstro.extras" $S/v1/site/package.blood $S/v2/site/package.blood
for v in v0 v1 v2; do run $v; done
