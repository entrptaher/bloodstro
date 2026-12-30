#!/usr/bin/env bash
# Build the native worker with the same loaders and Post type as the checkout.
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p out
for pkg in loaders content extras; do
    mkdir "$work/$pkg"
    cp -R "../../bloodstro/$pkg/"{src,package.blood} "$work/$pkg/"
done
cp -R worker "$work/"
cp src/lib/posts.blood "$work/worker/"
cat > "$work/workspace.blood" <<'WS'
Workspace {
    members: ["content", "extras", "loaders", "worker"]
    grants: [
        Grant { via: ["http", "schedule"], caps: [.Clock] }
        Grant { via: ["http", "tls"], caps: [.Fs] }
        Grant { via: ["http", "tls.io"], caps: [.Fs, .Net] }
    ]
}
WS
cd "$work"
blood pkg lock
blood build site.refresh.main -o "$root/out/refresh"
