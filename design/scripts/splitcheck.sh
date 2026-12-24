#!/usr/bin/env bash
# splitcheck.sh: same source snapshot built twice (monolith, then split), full-page shots of both twins at 1280 and 390, diffs.
[ "$BS_VISUAL" = 1 ] || { echo "browser check: runs only with BS_VISUAL=1 (lead's visual phase)" >&2; exit 1; }
D=/home/ubuntu/dev; PY=$D/bloodstro/islands/.venv/bin/python
cd $D
shoot() { design/scripts/serve.sh start; for w in 1280 390; do $PY design/scripts/fullset.py $1-bs http://127.0.0.1:4480 $w; $PY design/scripts/fullset.py $1-astro http://127.0.0.1:4481 $w; done; design/scripts/serve.sh stop; }
design/scripts/site.sh build | tail -1; shoot mono
SKIP_SYNC=1 CSS_SPLIT=1 design/scripts/site.sh build | tail -1; shoot split
(cd ~/.cache/bs-design && python3 $D/design/scripts/cssweight.py demo/dist astro/dist-static)
for w in 1280 390; do for t in bs astro; do echo "== $t mono vs split $w"; python3 design/scripts/fulldiff.py mono-$t split-$t $w; done; echo "== twins split $w"; python3 design/scripts/fulldiff.py split-bs split-astro $w; echo "== twins mono $w"; python3 design/scripts/fulldiff.py mono-bs mono-astro $w; done
