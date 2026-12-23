#!/usr/bin/env bash
# Builds cli/out/bloodstro from a private copy of the workspace (members rt, islands, content, cli only),
# so other members (e.g. extras) cannot break the compiler build.
set -eu
export PATH=$HOME/.blood/bin:$PATH
FW=$(cd "$(dirname "$0")/../.." && pwd)
WS=${BS_WS:-/tmp/bs-core-ws}
mkdir -p "$WS"
for m in rt islands content cli; do
  mkdir -p "$WS/$m"
  rsync -a --delete --exclude .blood --exclude out --exclude fixtures --exclude .bloodstro --exclude node_modules --exclude .venv "$FW/$m/" "$WS/$m/"
done
sed 's/, "extras"//' "$FW/workspace.blood" > "$WS/workspace.blood"
cd "$WS"
blood build bloodstro.cli.main -o "$WS/cli/out/bloodstro" "$@"
mkdir -p "$FW/cli/out"
cp "$WS/cli/out/bloodstro" "$FW/cli/out/bloodstro.new" && mv -f "$FW/cli/out/bloodstro.new" "$FW/cli/out/bloodstro"
