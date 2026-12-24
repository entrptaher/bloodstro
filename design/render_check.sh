#!/bin/bash
# usage: render_check.sh file.svg  -> /home/ubuntu/rc/<name>.rsvg.png and .chrome.png
CH=$(find ~/.cache/ms-playwright/chromium-1260 -name chrome -type f | head -1)
mkdir -p /home/ubuntu/rc
for f in "$@"; do n=$(basename $f .svg)
  rsvg-convert "$f" -o /home/ubuntu/rc/$n.rsvg.png
  w=$(grep -o 'width="[0-9]*"' "$f" | head -1 | tr -dc 0-9); h=$(grep -o 'height="[0-9]*"' "$f" | head -1 | tr -dc 0-9)
  echo "<html><body style='margin:0;background:#fff'><img src='file://$(realpath $f)'></body></html>" > /home/ubuntu/rc/$n.html
  $CH --headless --no-sandbox --disable-gpu --virtual-time-budget=4000 --screenshot=/home/ubuntu/rc/$n.chrome.png --window-size=$w,$h /home/ubuntu/rc/$n.html >/dev/null 2>&1
done
