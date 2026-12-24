#!/usr/bin/env bash
# Builds the DEMO islands (../../bloodstro-demo/src/islands) against the client runtime the way the cli does
# and prints raw/gzip/brotli per module. Usage: tools/weight.sh [OUTDIR]   (default /tmp/bs-weight)
# WOPT picks the wasm-opt flags (default: the pipeline's).
set -euo pipefail
export PATH="$HOME/.blood/bin:$PATH"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-/tmp/bs-weight}"
DEMO="${ISLANDS:-$HERE/../../bloodstro-demo/src/islands}"
CLIENT="${CLIENT:-$HERE/client}"
WS="$OUT/ws"
rm -rf "$WS"; mkdir -p "$WS/client" "$OUT/wasm"
cp "$CLIENT/package.blood" "$WS/client/"
for f in "$CLIENT"/*.blood; do case "$f" in *_tests.blood|*/mem.blood) ;; *) cp "$f" "$WS/client/";; esac; done
members='"client"'
for f in "$DEMO"/*.island.blood; do
  name=$(basename "$f" .island.blood)
  id=$(echo "$name" | sed -E 's/([a-z0-9])([A-Z])/\1_\2/g' | tr A-Z a-z)
  ns=$(sed -n 's/^namespace \([a-z_]*\).*/\1/p' "$f" | head -1)
  mkdir -p "$WS/$id/wasm"
  cp "$f" "$WS/$id/$id.blood"
  printf 'Package {\n    name: "isl.%s"\n    version: "0.1.0"\n    deps: [Dep { name: "bloodstro.islands.client", allow_ffi: true }]\n}\n' "$id" > "$WS/$id/package.blood"
  # entry files: take the generator output from the islands package so the measurement matches the cli
  "$HERE/tools/entry.sh" "$id" "$ns" "$name" "$WS/$id/wasm"
  members="$members, \"$id\", \"$id/wasm\""
done
printf 'Workspace {\n    members: [%s]\n}\n' "$members" > "$WS/workspace.blood"
cd "$WS"
printf '%-14s %8s %8s %8s %8s\n' island built opt gzip brotli
for f in "$DEMO"/*.island.blood; do
  name=$(basename "$f" .island.blood)
  id=$(echo "$name" | sed -E 's/([a-z0-9])([A-Z])/\1_\2/g' | tr A-Z a-z)
  blood build "$id/wasm" --target wasm32-unknown-unknown --emit cdylib --opt z -o "$OUT/wasm/$name.raw.wasm" >/dev/null
  if [ -n "${WOPT:-}" ]; then wasm-opt $WOPT "$OUT/wasm/$name.raw.wasm" -o "$OUT/wasm/$name.wasm"; else sh "$HERE/tools/wasm-slim.sh" "$OUT/wasm/$name.raw.wasm" "$OUT/wasm/$name.wasm"; fi
  printf '%-14s %8d %8d %8d %8d\n' "$name" "$(stat -c%s "$OUT/wasm/$name.raw.wasm")" "$(stat -c%s "$OUT/wasm/$name.wasm")" \
    "$(gzip -9c "$OUT/wasm/$name.wasm" | wc -c)" "$(brotli -q 11 -c "$OUT/wasm/$name.wasm" | wc -c)"
done
