#!/usr/bin/env bash
# Builds the directives twin outside the shared astro-compare/node_modules (demo_directives):
# a separate Astro project (same astro version as astro-compare, plus @astrojs/preact) in ~/.cache/bs-demo/astro-directives.
# The layout, components, styles and public files are synced from astro-compare by the check on every run.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
D=${1:-${BS_DEMO_WS:-$HOME/.cache/bs-demo}/astro-directives}
AV=$(node -p "require('$HERE/../node_modules/astro/package.json').version")
mkdir -p "$D"
[ -f "$D/package.json" ] || echo '{ "name": "astro-directives-twin", "type": "module", "private": true }' > "$D/package.json"
(cd "$D" && npm install --no-audit --no-fund --save-exact "astro@$AV" @astrojs/preact preact)
rsync -a "$HERE/astro.config.mjs" "$D/"
rsync -a "$HERE/src/" "$D/src/"
echo "ready: $D (astro $AV)"
