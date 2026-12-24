#!/usr/bin/env bash
# Builds the frameworks twin outside the shared astro-compare/node_modules (demo_frameworks): a separate Astro project
# (same astro version as astro-compare, plus @astrojs/react, react, @tailwindcss/vite, tailwindcss) in
# ~/.cache/bs-demo/astro-fw. The Bloodstro side bundles the SAME react from this node_modules (symlinked by the check)
# and runs the standalone tailwindcss binary of the SAME version as the npm package, put in ~/.cache/bs-demo/bin.
# Tailwind's output then goes through the standalone lightningcss binary (Bloodstro's `LIGHTNINGCSS`, like Vite's second CSS
# minify in an Astro build): lightningcss-cli of the version Vite uses here, in ~/.cache/bs-demo/lcss.
# The layout, components, styles and public files are synced from astro-compare by the check on every run.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
WS=${BS_DEMO_WS:-$HOME/.cache/bs-demo}
D=${1:-$WS/astro-fw}
AV=$(node -p "require('$HERE/../node_modules/astro/package.json').version")
mkdir -p "$D" "$WS/bin"
[ -f "$D/package.json" ] || echo '{ "name": "astro-frameworks-twin", "type": "module", "private": true }' > "$D/package.json"
(cd "$D" && npm install --no-audit --no-fund --save-exact "astro@$AV" @astrojs/react react react-dom @tailwindcss/vite tailwindcss)
TV=$(node -p "require('$D/node_modules/tailwindcss/package.json').version")
TW=$WS/bin/tailwindcss
if [ ! -x "$TW" ] || ! "$TW" --help 2>&1 | head -1 | grep -q "v$TV\b"; then
  curl -fsSL -o "$TW.tmp" "https://github.com/tailwindlabs/tailwindcss/releases/download/v$TV/tailwindcss-linux-x64"
  chmod +x "$TW.tmp" && mv "$TW.tmp" "$TW"
fi
LV=$(node -p "require('$D/node_modules/lightningcss/package.json').version")
mkdir -p "$WS/lcss"
[ -f "$WS/lcss/package.json" ] || echo '{ "name": "lcss", "private": true }' > "$WS/lcss/package.json"
(cd "$WS/lcss" && npm install --no-audit --no-fund --save-exact "lightningcss-cli@$LV")
rsync -a "$HERE/astro.config.mjs" "$D/"
rsync -a "$HERE/src/" "$D/src/"
echo "ready: $D (astro $AV, react $(node -p "require('$D/node_modules/react/package.json').version"), tailwindcss $TV, binary $TW, lightningcss $LV in $WS/lcss)"
