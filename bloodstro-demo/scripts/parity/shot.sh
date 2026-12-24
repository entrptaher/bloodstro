#!/usr/bin/env bash
# usage: shot.sh <name> <path-bs> [path-astro]  -> serves both briefly, shoots, kills by PID, prints AE pixel diff
cd ~/.cache/bs-demo
S=/home/ubuntu/dev/_work/shots; N=$1; PB=$2; PA=${3:-$2}
(cd demo && exec setsid $HOME/.cache/bs-demo/fw/cli/out/bloodstro preview --port 4440 >/dev/null 2>&1) & 
(cd astro/dist-static && exec setsid python3 -m http.server 4441 >/dev/null 2>&1) &
sleep 3
$S/snap.sh http://127.0.0.1:4440$PB demo-$N-bs >/dev/null
$S/snap.sh http://127.0.0.1:4441$PA demo-$N-astro >/dev/null
for pid in $(ss -ltnp | grep -E ':444[01]\b' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u); do kill $pid 2>/dev/null; done
sleep 1
S2=$S
python3 -c "
from PIL import Image
for n in ('bs','astro'): Image.open('$S2/demo-$N-%s.webp'%n).save('$HOME/.cache/bs-demo/_%s.png'%n)"
python3 ~/.cache/bs-demo/pixdiff.py ~/.cache/bs-demo/_bs.png ~/.cache/bs-demo/_astro.png ~/.cache/bs-demo/results/shot-$N.json; rm -f ~/.cache/bs-demo/_bs.png ~/.cache/bs-demo/_astro.png
