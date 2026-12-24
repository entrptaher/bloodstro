#!/usr/bin/env sh
# wasm-slim.sh IN OUT: size pipeline for one island module. wasm-opt -Oz (binaryen, optional: without it IN is copied).
# With wasm-metadce present, exports the loader does not need are dropped (`blood_alloc`, `blood_free`, trap and ctor
# exports), so modules whose island never allocates lose the whole allocator (about 430 B brotli). The loader then
# passes its inputs in memory above the module's initial size (bloodstro-islands.js `A`). When the island allocates
# (the allocator stays reachable, it contains memory.grow), the allocator exports are kept and the loader uses them.
set -eu
IN=$1 OUT=$2
TMP=$OUT.slim.tmp
if ! command -v wasm-opt >/dev/null 2>&1; then cp "$IN" "$OUT"; exit 0; fi
wasm-opt -Oz --all-features --strip-debug --strip-producers "$IN" -o "$OUT"
command -v wasm-metadce >/dev/null 2>&1 && command -v wasm-objdump >/dev/null 2>&1 || exit 0
# roots: memory and every bs_* export (bs_mount/bs_event, or bs_mount<k>/bs_event<k> of a page module)
EXP=$(wasm-objdump -x -j Export "$OUT" 2>/dev/null | sed -n 's/.*-> "\(bs_[A-Za-z0-9_]*\)".*/\1/p')
[ -n "$EXP" ] || exit 0
{
  printf '[{"name":"root","root":true,"reaches":["memory"'
  for e in $EXP; do printf ',"%s"' "$e"; done
  printf ']},{"name":"memory","export":"memory"}'
  for e in $EXP; do printf ',{"name":"%s","export":"%s"}' "$e" "$e"; done
  printf ']'
} > "$TMP.json"
if wasm-metadce --all-features -f "$TMP.json" "$OUT" -o "$TMP" >/dev/null 2>&1 && wasm-opt -Oz --all-features --strip-debug --strip-producers "$TMP" -o "$TMP.2"; then
  if command -v wasm-dis >/dev/null 2>&1 && ! wasm-dis "$TMP.2" 2>/dev/null | grep -q 'memory.grow'; then mv -f "$TMP.2" "$OUT"; fi
fi
rm -f "$TMP" "$TMP.2" "$TMP.json"
