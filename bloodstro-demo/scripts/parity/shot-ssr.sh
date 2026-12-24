#!/usr/bin/env bash
# usage: shot-ssr.sh <name> <path>   serves demo-ssr (4442) and astro-conf/dist-ssr (4443) briefly, shoots, kills by PID, pixel diff
cd ~/.cache/bs-demo; S=/home/ubuntu/dev/_work/shots; N=$1; P=$2
(cd astro-conf && PORT=4443 HOST=127.0.0.1 exec setsid timeout 90 node dist-ssr/server/entry.mjs >/dev/null 2>&1 &)
(cd demo-ssr && exec setsid timeout 90 $HOME/.cache/bs-demo/fw/cli/out/bloodstro preview --port 4442 >/dev/null 2>&1 &)
sleep 3
$S/snap.sh http://127.0.0.1:4442$P demo-$N-bs >/dev/null; $S/snap.sh http://127.0.0.1:4443$P demo-$N-astro >/dev/null
for pid in $(ss -ltnp | grep -E ':444[23]\b' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u); do kill $pid; done; sleep 1
python3 -c "
from PIL import Image
for n in ('bs','astro'): Image.open('$S/demo-$N-%s.webp'%n).save('_%s.png'%n)" && python3 pixdiff.py _bs.png _astro.png results/shot-$N.json 2>/dev/null; rm -f _bs.png _astro.png
