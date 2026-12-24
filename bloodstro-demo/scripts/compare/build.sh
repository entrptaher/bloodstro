#!/usr/bin/env bash
# usage: scripts/compare/build.sh [WS]
# Regenerates src/data/compare/** of both twins from real builds:
#   1. snapshot the source files (weights kept from the last run),
#   2. build the demo and the Astro twin (static) in WS (default ~/.cache/bs-compare),
#   3. measure both dists and write the snapshot again with the new weights.
# The weights of the showcase pages do not depend on the compare data, so one build pass gives a consistent result;
# rebuild afterwards (or let the next demo build pick it up) to render the new numbers into /compare.
# Heavy steps run through _work/bin/bsrun. Env passed to both builds is the default one (no PUBLIC_EDITION override).
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
DEMO=$(cd "$HERE/../.." && pwd)
DEV=$(cd "$DEMO/.." && pwd)
WS=${1:-$HOME/.cache/bs-compare}
BS=${BLOODSTRO:-$DEV/bloodstro/cli/out/bloodstro}
export PATH="$HOME/.blood/bin:$PATH"
command -v esbuild >/dev/null || export ESBUILD=${ESBUILD:-$(ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)}
unset PUBLIC_EDITION
mkdir -p "$WS/demo" "$WS/astro"
python3 "$HERE/snapshot.py" --no-weights
rsync -a --delete --exclude dist --exclude .bloodstro --exclude .ssr --exclude ondemand "$DEMO/" "$WS/demo/"
rsync -a --delete --exclude 'dist*' --exclude node_modules --exclude .astro "$DEV/astro-compare/" "$WS/astro/"
ln -sfn "$DEV/astro-compare/node_modules" "$WS/astro/node_modules"
(cd "$WS/demo" && "$DEV/_work/bin/bsrun" "$BS" build >"$WS/demo-build.log" 2>&1) || { tail -30 "$WS/demo-build.log"; exit 1; }
(cd "$WS/astro" && nice -n 10 node_modules/.bin/astro build >"$WS/astro-build.log" 2>&1) || { tail -30 "$WS/astro-build.log"; exit 1; }
python3 "$HERE/snapshot.py" --bs-dist "$WS/demo/dist" --astro-dist "$WS/astro/dist-static"
