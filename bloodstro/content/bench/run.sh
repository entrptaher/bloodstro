#!/bin/bash
# Build and run the content benchmark in a throwaway workspace (the package has a Path dep on
# bloodstro.content, which needs a workspace holding both). Usage: run.sh [dir] [files]
set -e
export PATH=$HOME/.blood/bin:$PATH
HERE=$(cd "$(dirname "$0")" && pwd)
W=${BS_BENCH_WS:-/tmp/bs-bench-ws}
rm -rf "$W"; mkdir -p "$W/content" "$W/bench"
rsync -a --exclude bench --exclude '.blood' --exclude 'package.lock' "$HERE/../" "$W/content/"
cp "$HERE/package.blood" "$HERE/bench.blood" "$W/bench/"
sed -i 's#source: .Path { path: ".." }#source: .Path { path: "../content" }#' "$W/bench/package.blood"
echo 'Workspace { members: ["content", "bench"] }' > "$W/workspace.blood"
cd "$W" && blood pkg lock >/dev/null && blood build bloodstro.content.bench.main -o "$W/bs-bench" >/dev/null
"$W/bs-bench" "$@"
