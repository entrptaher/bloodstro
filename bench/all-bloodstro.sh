#!/usr/bin/env bash
# Reproduces the Bloodstro demo numbers (static, then SSR) sequentially. Do not run other CPU-heavy work meanwhile.
# The blood store is private (BLOODSTRO_STORE) so the cold-build clean step cannot disturb other work.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p results
STORE=/tmp/bs-bench-store
BS=${BLOODSTRO:-/home/ubuntu/dev/bloodstro/cli/out/bloodstro}
export BLOODSTRO=$BS
./run.sh --name bloodstro-static --kind static --dir ../bloodstro-demo --env BLOODSTRO_STORE=$STORE \
  --build "scripts/build.sh static" --clean "rm -rf dist .bloodstro .ssr $STORE" \
  --dev "$BS dev --port 4403" --dev-port 4403 \
  --dist dist --deploy-paths dist --port 8082 --start "$BS preview --port 8082" \
  --edit-file src/content/blog/why-static-first.md --edit-url /blog/why-static-first --build-runs 10 --out results/bloodstro-static.json
./run.sh --name bloodstro-ssr --kind ssr --dir ../bloodstro-demo --env BLOODSTRO_STORE=$STORE \
  --build "scripts/build.sh server" --clean "rm -rf dist .bloodstro .ssr $STORE" \
  --dist dist/client --deploy-paths dist/server,dist/client \
  --start "./dist/server --port 4404" --port 4404 \
  --edit-file src/content/blog/why-static-first.md --edit-url /blog/why-static-first --build-runs 10 --skip dev --out results/bloodstro-ssr.json
python3 render.py
