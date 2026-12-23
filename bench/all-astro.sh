#!/usr/bin/env bash
# Reproduces the Astro baseline (static, then SSR) sequentially. Do not run other CPU-heavy work meanwhile.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p results
./run.sh --name astro-7.5.3-static --kind static --dir ../astro-compare \
  --build "npx astro build" --clean "rm -rf dist-static .astro node_modules/.astro node_modules/.vite" \
  --dev "npx astro dev --host 127.0.0.1 --port 4402" --dev-port 4402 \
  --dist dist-static --deploy-paths dist-static --port 8081 \
  --edit-file src/content/blog/why-static-first.md --edit-url /blog/why-static-first --build-runs 10 --out results/astro-static.json
./run.sh --name astro-7.5.3-ssr-node --kind ssr --dir ../astro-compare --env ASTRO_OUTPUT=server \
  --build "npx astro build" --clean "rm -rf dist-ssr .astro node_modules/.astro node_modules/.vite" \
  --dist dist-ssr --deploy-paths dist-ssr,node_modules \
  --start "HOST=127.0.0.1 PORT=4401 node dist-ssr/server/entry.mjs" --port 4401 \
  --edit-file src/content/blog/why-static-first.md --edit-url /blog/why-static-first --build-runs 10 --skip dev --out results/astro-ssr.json
python3 render.py
