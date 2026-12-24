#!/usr/bin/env bash
# prunecheck.sh: validates css_prune.py on one source snapshot: build (no re-sync), full-page shots, prune the dist in place,
# shots again, pixel diffs at 1280 and 390 (Playwright, reduced motion).
[ "$BS_VISUAL" = 1 ] || { echo "browser check: runs only with BS_VISUAL=1 (lead's visual phase)" >&2; exit 1; }
D=/home/ubuntu/dev; PY=$D/bloodstro/islands/.venv/bin/python; cd $D
SKIP_SYNC=1 design/scripts/site.sh build | tail -1
design/scripts/serve.sh start; for w in 1280 390; do $PY design/scripts/fullset.py pre-bs http://127.0.0.1:4480 $w; done; design/scripts/serve.sh stop
(cd ~/.cache/bs-design && python3 $D/design/tools/css_prune.py demo/dist --apply)
design/scripts/serve.sh start; for w in 1280 390; do $PY design/scripts/fullset.py pruned-bs http://127.0.0.1:4480 $w; done; design/scripts/serve.sh stop
for w in 1280 390; do echo "== $w"; python3 design/scripts/fulldiff.py pre-bs pruned-bs $w; done
