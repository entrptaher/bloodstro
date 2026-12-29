#!/usr/bin/env bash
# Builds cli/out/bloodstro from a private copy of the workspace (members rt, islands, content, extras, cli),
# so other members (e.g. extras) cannot break the compiler build.
set -eu
# The toolchain package.lock pins wins; ~/.blood/bin is the fallback, so another default Blood
# version cannot shadow it.
PINNED=$HOME/.blood/toolchains/v0.0.19
if [ -x "$PINNED/blood" ]; then
  export PATH=$PINNED:$PATH
else
  export PATH=$HOME/.blood/bin:$PATH
fi
FW=$(cd "$(dirname "$0")/../.." && pwd)
WS=${BS_WS:-$HOME/.cache/bs-build/core-ws}  # not /tmp: it is RAM (tmpfs) shared by every build
mkdir -p "$WS"
for m in rt islands content extras cli; do
  mkdir -p "$WS/$m"
  rsync -a --delete --exclude .blood --exclude out --exclude fixtures --exclude .bloodstro --exclude node_modules --exclude .venv --exclude scripts --exclude test --exclude assets/node_modules "$FW/$m/" "$WS/$m/"
done
cp "$FW/workspace.blood" "$WS/workspace.blood"
cp "$FW/package.lock" "$WS/package.lock"
cd "$WS"
blood pkg fetch
blood build bloodstro.cli.main -o "$WS/cli/out/bloodstro" "$@"
mkdir -p "$FW/cli/out"
cp "$WS/cli/out/bloodstro" "$FW/cli/out/bloodstro.new" && mv -f "$FW/cli/out/bloodstro.new" "$FW/cli/out/bloodstro"
