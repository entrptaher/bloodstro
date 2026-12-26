#!/usr/bin/env bash
# usage: run.sh   sync + build demo and astro twin into ~/.cache/bs-demo
export PATH=$HOME/.blood/bin:$PATH BLOOD_JOBS=2
[ -n "${ESBUILD:-}" ] || export ESBUILD=$(command -v esbuild || ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
cd ~/.cache/bs-demo
rsync -a --delete --exclude dist --exclude .bloodstro --exclude .ssr --exclude ondemand $REPO/bloodstro-demo/ demo/
rsync -a --delete --exclude 'dist*' --exclude node_modules $REPO/astro-compare/ astro/ --exclude node_modules
[ -e astro/node_modules ] || ln -s $REPO/astro-compare/node_modules astro/node_modules
(cd demo && $HOME/.cache/bs-demo/fw/cli/out/bloodstro build 2>&1 | grep -E "complete|rror|warn")
(cd astro && npx astro build 2>&1 | grep -E "Complete!|rror")
