#!/usr/bin/env bash
# Proves rt/src/x_*.blood are generated from extras/src (one source): regenerates them into a scratch copy with
# sync-extras.sh and fails on any difference. Run after editing extras/src/{util,cookies,i18n,env,security}*.blood.
set -eu
cd "$(dirname "$0")/.."
T=$(mktemp -d "${TMPDIR:-$HOME/.cache}/rt-sync-check.XXXX")
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/rt/src" "$T/rt/scripts" "$T/extras"
cp scripts/sync-extras.sh "$T/rt/scripts/"
cp -r ../extras/src "$T/extras/src"
(cd "$T/rt" && bash scripts/sync-extras.sh)
bad=0
for f in "$T"/rt/src/x_*.blood; do
  n=$(basename "$f")
  if ! cmp -s "$f" "src/$n"; then echo "OUT OF SYNC: rt/src/$n (run rt/scripts/sync-extras.sh)"; bad=1; fi
done
for f in src/x_*.blood; do [ -f "$T/rt/src/$(basename "$f")" ] || { echo "NO SOURCE: rt/$f"; bad=1; }; done
[ $bad = 0 ] && echo "ok: rt/src/x_*.blood match extras/src ($(ls src/x_*.blood | wc -l) files)"
exit $bad
