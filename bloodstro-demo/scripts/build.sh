#!/usr/bin/env bash
# usage: scripts/build.sh [static|server]
#   static: `bloodstro build` (output: .Static), result in dist/
#   server: builds a staged copy (.ssr/) with `output: .Server` and `export prerender = false` in every
#           .bstro page (FRAMEWORK_BUGS.md #3, #4), then copies the result to dist/ (dist/server + dist/client).
set -eu
export PATH="$HOME/.blood/bin:$PATH"
# <script lang="ts"> and .ts imports (src/pages/scripts.bstro) need esbuild; use the npx copy when none is on PATH
command -v esbuild >/dev/null || export ESBUILD=${ESBUILD:-$(ls "$HOME"/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)}
REPO_ROOT=$(cd "$(dirname "$0")/../.." && pwd); BS=${BLOODSTRO:-$REPO_ROOT/bloodstro/cli/out/bloodstro}
cd "$(dirname "$0")/.."
mode=${1:-static}
scripts/sync-mdx.sh
# the /compare pages render the source files of both twins: refresh their snapshot first (sources only; the shipped weights
# are measured from finished builds). The snapshot reads HEAD with git archive, so an exported tree
# (no .git, demo_clean) builds with the committed snapshot.
if git rev-parse --git-dir >/dev/null 2>&1; then
  python3 scripts/compare/snapshot.py --no-weights
else
  echo "build.sh: not a git checkout, using the committed /compare snapshot (src/data/compare)"
fi
if [ "$mode" = static ]; then
  exec "$BS" build
fi
mkdir -p .ssr
rsync -a --delete --exclude dist --exclude .bloodstro --exclude .ssr src public .ssr/
# on-demand pages exist only in the server build (ondemand/README.md)
rsync -a ondemand/pages/ .ssr/src/pages/
rsync -a ondemand/src/ .ssr/src/
# the guestbook database schema and seed (bloodstro build prepares it when db/config.blood exists)
rsync -a --delete ondemand/db/ .ssr/db/
sed 's/output: \.Static/output: .Server/' bloodstro.config.blood > .ssr/bloodstro.config.blood
find .ssr/src/pages -name '*.bstro' | while read -r f; do
  awk 'BEGIN{n=0} {print} $0=="---" && n==0 {n=1; print "export prerender = false"; next}' "$f" > "$f.tmp"
  # the first `---` line opens the frontmatter; insert after it
  mv "$f.tmp" "$f"
done
(cd .ssr && "$BS" build)
rm -rf dist
cp -a .ssr/dist dist
