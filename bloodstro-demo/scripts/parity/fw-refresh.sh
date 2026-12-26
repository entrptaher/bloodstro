#!/usr/bin/env bash
# usage: scripts/parity/fw-refresh.sh   builds the CLI under test from COMMITTED HEAD of bloodstro/ into $BS_DEMO_WS/fw
# (default ~/.cache/bs-demo/fw), so uncommitted framework edits never reach the demo checks.
# Builds into a fresh fw.new (never extract over the old tree: deleted files would survive), copies the untracked build
# outputs the CLI needs (extras/assets/dist, islands/build, the seed), then keeps the old tree as fw-<old head>.
# Heavy: builds the CLI with BLOOD_JOBS=1 at lower scheduling priority.
set -eu
DEV=$(cd "$(dirname "$0")/../../.." && pwd)
WS=${BS_DEMO_WS:-$HOME/.cache/bs-demo}
export PATH=$HOME/.blood/bin:$PATH BLOOD_JOBS=1
cd "$WS"
rm -rf fw.new && mkdir fw.new
git -C "$DEV" archive HEAD bloodstro | tar -x -C fw.new --strip-components=1
git -C "$DEV" rev-parse --short HEAD > fw.new/HEAD
BS_WS=$WS/cliws nice -n 15 bash fw.new/cli/scripts/build.sh
B=$DEV/bloodstro
rsync -a "$B/extras/assets/" fw.new/extras/assets/
# islands/assets: the tracked files come from HEAD
[ -d "$B/islands/build" ] && rsync -a "$B/islands/build/" fw.new/islands/build/
ln -sfn "$B/cli/out/seed" fw.new/cli/out/seed
[ -d fw ] && mv fw "fw-$(cat fw/HEAD 2>/dev/null | tr -c 'a-zA-Z0-9+@\n' _ || echo old)"
mv fw.new fw
echo "ready: $WS/fw (HEAD $(cat fw/HEAD)); the db tool (db/out/bsdb) is built on the first server build (conf.sh gives it a private store)"
