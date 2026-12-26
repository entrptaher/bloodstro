#!/bin/bash
# usage: render_check.sh file.svg  -> $TMPDIR/bloodstro-render-check/<name>.rsvg.png and .chrome.png
CH=$(find ~/.cache/ms-playwright -name chrome -type f 2>/dev/null | head -1)
OUT=${TMPDIR:-/tmp}/bloodstro-render-check; mkdir -p "$OUT"
for f in "$@"; do n=$(basename $f .svg)
  rsvg-convert "$f" -o $OUT/$n.rsvg.png
  w=$(grep -o 'width="[0-9]*"' "$f" | head -1 | tr -dc 0-9); h=$(grep -o 'height="[0-9]*"' "$f" | head -1 | tr -dc 0-9)
  echo "<html><body style='margin:0;background:#fff'><img src='file://$(realpath $f)'></body></html>" > $OUT/$n.html
  $CH --headless --no-sandbox --disable-gpu --virtual-time-budget=4000 --screenshot=$OUT/$n.chrome.png --window-size=$w,$h $OUT/$n.html >/dev/null 2>&1
done
