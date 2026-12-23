#!/usr/bin/env bash
# entry.sh ID NS NAME DIR: writes the wasm entry package (same text as bloodstro.islands.entry_package/entry_exports).
set -euo pipefail
id=$1; ns=$2; name=$3; dir=$4
printf 'Package {\n    name: "isl.%s.wasm"\n    version: "0.1.0"\n    deps: [\n        Dep { name: "bloodstro.islands.client", allow_ffi: true }\n        Dep { name: "isl.%s" }\n    ]\n    ffi: Ffi { symbols: ["bs_*"], common: Link { ld_flags: ["--allow-undefined"] } }\n}\n' "$id" "$id" > "$dir/package.blood"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
EXP="${EXPORTS:-$HERE/examples/counter/wasm/exports.blood}"
# exports text is whatever the committed counter example uses for this ABI, with the type swapped
sed -e "s/^namespace .*/namespace isl_${id}_wasm/" -e "s/counter\.Counter/$ns.$name/g" "$EXP" > "$dir/exports.blood"
