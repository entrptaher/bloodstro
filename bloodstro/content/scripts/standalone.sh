#!/bin/bash
# Run `blood <args>` against a private copy of this package (no workspace siblings needed).
# Usage: standalone.sh test | check | lint | test -k NAME
set -e
export PATH=$HOME/.blood/bin:$PATH
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${BS_CONTENT_WS:-/tmp/bs-content-ws}
mkdir -p "$W"
rsync -a --delete --exclude bench --exclude scripts --exclude fixtures --exclude '.blood' --exclude 'package.lock' "$HERE/" "$W/"
cd "$W"
[ -f package.lock ] || blood pkg lock >/dev/null
blood "$@"
