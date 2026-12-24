#!/usr/bin/env bash
# usage: _work/bin/bsrun scripts/compare/build.sh [WS]     (heavy: builds both twins; run it through bsrun, one at a time)
# Regenerates src/data/compare/** of both twins from real builds of the COMMITTED tree (git archive HEAD of the demo, the twin
# AND the framework, used through BLOODSTRO_HOME), so other agents' in-progress edits never end up in the snapshot:
#   1. export HEAD of bloodstro-demo and astro-compare into WS (default ~/.cache/bs-compare), synced into WS/demo and WS/astro;
#   2. snapshot the sources (weights kept), build both twins (static),
#   3. measure both dists, write the snapshot again with the new weights and a history point (HEAD commit + date) when they changed.
# Output goes to the repo's src/data/compare (both twins) and to the workspace copies.
# The weights of the showcase pages do not depend on the compare data, so one build pass gives a consistent result.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
DEMO=$(cd "$HERE/../.." && pwd)
DEV=$(cd "$DEMO/.." && pwd)
WS=${1:-$HOME/.cache/bs-compare}
# ~/.local/bin holds binaryen (wasm-opt, wasm-metadce, wasm-dis) and wabt (wasm-objdump): islands/tools/wasm-slim.sh uses them and
# the island wasm is about 30% bigger without them, so the referee must build with them on PATH like every other build
export PATH="$HOME/.blood/bin:$HOME/.local/bin:$PATH"
command -v esbuild >/dev/null || export ESBUILD=${ESBUILD:-$(ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)}
unset PUBLIC_EDITION
mkdir -p "$WS/demo" "$WS/astro"
rm -rf "$WS/export.tmp" && mkdir -p "$WS/export.tmp"
git -C "$DEV" archive HEAD bloodstro-demo astro-compare bloodstro | tar -x -C "$WS/export.tmp"
COMMIT=$(git -C "$DEV" rev-parse --short=7 HEAD)
DATE=$(git -C "$DEV" show -s --format=%cI HEAD)
# no overlay from the working tree: the build is exactly HEAD (other agents' uncommitted edits, even to the compare pages,
# never reach the measurement); this script and snapshot.py run from the working tree
rsync -a -c --delete --exclude dist --exclude .bloodstro --exclude .ssr "$WS/export.tmp/bloodstro-demo/" "$WS/demo/"
rsync -a -c --delete --exclude 'dist*' --exclude node_modules --exclude .astro "$WS/export.tmp/astro-compare/" "$WS/astro/"
mkdir -p "$WS/fw"
rsync -a -c --delete "$WS/export.tmp/bloodstro/" "$WS/fw/"
# gitignored, built client assets the framework copies into dist (as demo_clean does)
rsync -a "$DEV/bloodstro/extras/assets/dist/" "$WS/fw/extras/assets/dist/"
rm -rf "$WS/export.tmp"
export BLOODSTRO_HOME="$WS/fw"
ln -sfn "$DEV/astro-compare/node_modules" "$WS/astro/node_modules"
# the CLI is built from the same exported framework (HEAD), once per commit, cached in $WS/cli/<commit>/bloodstro:
# the weights never depend on uncommitted CLI edits, and demo_compare rebuilds with the same binary
CLI_DIR="$WS/cli/$COMMIT"
if [ ! -x "$CLI_DIR/bloodstro" ]; then
  BS_WS="$WS/cli-ws" bash "$WS/fw/cli/scripts/build.sh" >"$WS/cli-build.log" 2>&1 || { tail -30 "$WS/cli-build.log"; exit 1; }
  mkdir -p "$CLI_DIR" && cp "$WS/fw/cli/out/bloodstro" "$CLI_DIR/bloodstro.new" && mv -f "$CLI_DIR/bloodstro.new" "$CLI_DIR/bloodstro"
fi
BS="$CLI_DIR/bloodstro"
# a FRESH private compile store and TMPDIR per run (as the hermetic demo_compare check uses): the island wasm built in the shared,
# long-lived ~/.cache/bloodstro/store differed from a fresh store's (same CLI, framework and sources): the bounds-check trap
# constants of client/island.blood (lines 66/70/76) took another 32-bit value (1281995152 vs 846366466), so
# islands.93064e383f.wasm had the same name and size but gzip 2457 vs 2454 B and the shipped weights never re-measured equal
export BLOODSTRO_STORE="$WS/store" TMPDIR="$WS/tmp"
rm -rf "$BLOODSTRO_STORE" "$TMPDIR" && mkdir -p "$BLOODSTRO_STORE" "$TMPDIR"
trap 'rm -rf "$BLOODSTRO_STORE" "$TMPDIR"' EXIT
# a fresh seed (prebuilt framework state, cli/scripts/seed.sh) for this CLI and framework, also once per commit
export BLOODSTRO_SEED="$CLI_DIR/seed"
if [ ! -d "$BLOODSTRO_SEED" ]; then
  BLOODSTRO="$BS" bash "$WS/fw/cli/scripts/seed.sh" >"$WS/seed.log" 2>&1 || { tail -30 "$WS/seed.log"; exit 1; }
fi
OUTS=(--out "$DEMO/src/data/compare" --out "$DEV/astro-compare/src/data/compare" --out "$WS/demo/src/data/compare" --out "$WS/astro/src/data/compare")
python3 "$HERE/snapshot.py" --bs "$WS/demo" --astro "$WS/astro" --no-weights --commit "$COMMIT" --date "$DATE" "${OUTS[@]}"
(cd "$WS/demo" && "$BS" build >"$WS/demo-build.log" 2>&1) || { tail -30 "$WS/demo-build.log"; exit 1; }
(cd "$WS/astro" && node_modules/.bin/astro build >"$WS/astro-build.log" 2>&1) || { tail -30 "$WS/astro-build.log"; exit 1; }
python3 "$HERE/snapshot.py" --bs "$WS/demo" --astro "$WS/astro" --bs-dist "$WS/demo/dist" --astro-dist "$WS/astro/dist-static" \
  --commit "$COMMIT" --date "$DATE" --cli "$COMMIT" "${OUTS[@]}"
echo "measured HEAD $COMMIT ($DATE), framework from HEAD"
echo "commit with: git add -A bloodstro-demo/src/data/compare astro-compare/src/data/compare && git commit -m '...' -- bloodstro-demo/src/data/compare astro-compare/src/data/compare  (new pages add new files)"
