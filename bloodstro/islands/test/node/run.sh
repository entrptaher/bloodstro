#!/usr/bin/env bash
# Non-browser loader test: builds the demo's islands with the current client runtime (tools/weight.sh) and drives the
# shipped lean loader over a fake DOM in node. usage: test/node/run.sh [OUT] (default ~/.cache/bs-islands-node)
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT=${1:-$HOME/.cache/bs-islands-node}
bash tools/weight.sh "$OUT" >/dev/null
node test/node/loader_smoke.mjs "$PWD/assets/bloodstro-islands.min.js" "$OUT/wasm/ThemeToggle.wasm"
echo "ok: lean loader hydrates and replays the island history"
# a page loader with no ops loaded first (client router: its element class stays), then the full loader
python3 - "$PWD/assets/bloodstro-islands.parts.json" "$OUT/no-ops.js" <<'PY'
import json, sys
p = json.load(open(sys.argv[1]))
open(sys.argv[2], "w").write(p["head"] + ",".join("0" for _ in p["ops"]) + p["tail"])
PY
FIRST="$OUT/no-ops.js" node test/node/loader_smoke.mjs "$PWD/assets/bloodstro-islands.min.js" "$OUT/wasm/ThemeToggle.wasm"
echo "ok: a second loader adds its ops to the element of the first"
FIRST="$OUT/no-ops.js" LATE="$PWD/assets/bloodstro-islands.min.js" node test/node/loader_smoke.mjs "$PWD/assets/bloodstro-islands.min.js" "$OUT/wasm/ThemeToggle.wasm"
echo "ok: the page's loader named in the manifest is imported before its island runs"
# a page module with three islands: ThemeToggle is export 2 (islands/src/entry.blood entry_exports_many)
if [ -n "${PAGE_MODULE:-}" ]; then node test/node/loader_smoke.mjs "$PWD/assets/bloodstro-islands.min.js" "$PAGE_MODULE" "#2"; echo "ok: page module export #2"; fi
# framework islands: Astro-tagged props revive to Date/Map/Set/BigInt/URL/..., slots reach the bundle (ASTRO_SERIALIZE:
# @astrojs/runtime's serialize.js, to encode the props with Astro itself); also through a page loader that keeps only the
# framework feature (no ops, no custom directives) and through the full loader
python3 - "$PWD/assets/bloodstro-islands.parts.json" "$OUT/fw-only.js" <<'PY'
import json, sys
p = json.load(open(sys.argv[1]))
open(sys.argv[2], "w").write(p["head"] + ",".join("0" for _ in p["ops"]) + "".join(s[2] if s[0] == "directive" else s[1] for s in p["segs"]))
PY
for L in "$PWD/assets/bloodstro-islands.min.js" "$OUT/fw-only.js" "$PWD/assets/bloodstro-islands.full.js"; do
  node test/node/framework_props.mjs "$L" ${ASTRO_SERIALIZE:-} >/dev/null || { node test/node/framework_props.mjs "$L" ${ASTRO_SERIALIZE:-}; exit 1; }
done
echo "ok: framework island props (Astro tagged encoding) and slots, lean / framework-only / full loader"
