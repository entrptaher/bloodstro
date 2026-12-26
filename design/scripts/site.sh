#!/usr/bin/env bash
# Design preview workspace. usage:
#   site.sh build            sync demo+twin (+design/overlay/{demo,astro}) and build both
#   site.sh shot <step> <name>=<path-bs>[,<path-astro>] ...   screenshots + pixel diff (ports 4480/4481)
export PATH=$HOME/.blood/bin:$PATH BLOOD_JOBS=2
command -v esbuild >/dev/null || export ESBUILD=${ESBUILD:-$(ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)}
D=$(cd "$(dirname "$0")/../.." && pwd); W=${BS_DESIGN_WS:-$HOME/.cache/bs-design}; FW=${BLOODSTRO:-$D/bloodstro/cli/out/bloodstro}
mkdir -p $W/results "${SHOTS_DIR:-$HOME/.cache/bloodstro-design/shots}"; cd $W
case $1 in
build)
  [ -n "$SKIP_SYNC" ] || rsync -a --delete --exclude dist --exclude .bloodstro --exclude .ssr --exclude ondemand ${BS_EXCLUDE:+--exclude $BS_EXCLUDE} $D/bloodstro-demo/ demo/
  [ -n "$SKIP_SYNC" ] || rsync -a --delete --exclude 'dist*' --exclude node_modules $D/astro-compare/ astro/
  [ -n "$CSS_SPLIT" ] && python3 $D/design/tools/css_split.py $W
  [ -n "$BS_EXCLUDE" ] && rm -rf "demo/$BS_EXCLUDE"
  [ -e astro/node_modules ] || ln -s $D/astro-compare/node_modules astro/node_modules
  [ -d $D/design/overlay/demo ] && rsync -a $D/design/overlay/demo/ demo/
  [ -d $D/design/overlay/astro ] && rsync -a $D/design/overlay/astro/ astro/
  (cd demo && $FW build 2>&1 | grep -E "complete|rror|warn|rejected|root cause" | cut -c1-240)
  (cd astro && npx astro build 2>&1 | grep -E "Complete!|rror")
  ;;
ssr)
  # server builds: demo-ssr (on-demand pages, output .Server) and the twin's dist-ssr
  rsync -a --delete --exclude dist --exclude .bloodstro --exclude .ssr --exclude ondemand demo/ demo-ssr/ --exclude src/pages/compare
  rsync -a $D/bloodstro-demo/ondemand/pages/ demo-ssr/src/pages/
  sed -i 's/output: .Static/output: .Server/' demo-ssr/bloodstro.config.blood
  (cd demo-ssr && $FW build 2>&1 | grep -E "complete|rror|rejected" | cut -c1-240)
  (cd astro && ASTRO_OUTPUT=server npx astro build 2>&1 | grep -E "Complete!|rror")
  ;;
serve-ssr)
  (cd demo-ssr && setsid $FW preview --port 4482 >/dev/null 2>&1 &)
  (cd astro && PORT=4483 HOST=127.0.0.1 setsid node dist-ssr/server/entry.mjs >/dev/null 2>&1 &); sleep 3 ;;
stop-ssr)
  for pid in $(ss -ltnp | grep -E ':448[23]\b' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u); do kill $pid 2>/dev/null; done ;;
shot)
  [ "$BS_VISUAL" = 1 ] || { echo "browser check: runs only with BS_VISUAL=1" >&2; exit 1; }
  step=$2; shift 2
  (cd demo && exec setsid $FW preview --port 4480 >/dev/null 2>&1) &
  (cd astro/dist-static && exec setsid python3 -m http.server 4481 >/dev/null 2>&1) &
  sleep 3
  for a in "$@"; do
    n=${a%%=*}; p=${a#*=}; pb=${p%%,*}; pa=${p##*,}
    ${SNAP:-$D/design/scripts/snap-still.sh} http://127.0.0.1:4480$pb design-$n-$step-bs >/dev/null
    ${SNAP:-$D/design/scripts/snap-still.sh} http://127.0.0.1:4481$pa design-$n-$step-astro >/dev/null
    python3 - <<PY
from PIL import Image
S="${SHOTS_DIR:-$HOME/.cache/bloodstro-design/shots}/design-$n-$step-"
for k in ("bs","astro"): Image.open(S+k+".webp").save("$W/_%s.png"%k)
PY
    echo -n "$n: "; python3 $D/bloodstro-demo/scripts/parity/pixdiff.py $W/_bs.png $W/_astro.png
  done
  for pid in $(ss -ltnp | grep -E ':448[01]\b' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u); do kill $pid 2>/dev/null; done
  rm -f $W/_bs.png $W/_astro.png
  ;;
esac
