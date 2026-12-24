#!/bin/bash
# Run `blood <args>` for bloodstro.loaders in a private workspace copy (loaders + content).
set -e
export PATH=$HOME/.blood/bin:$PATH
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${BS_LOADERS_WS:-$HOME/.cache/bs-loaders-ws}
mkdir -p "$W/loaders" "$W/content" "$W/extras"
rsync -a --delete --exclude .blood --exclude package.lock --exclude scripts "$HERE/" "$W/loaders/"
rsync -a --delete --exclude .blood --exclude package.lock --exclude bench --exclude scripts --exclude fixtures "$HERE/../content/" "$W/content/"
rsync -a --delete --exclude .blood --exclude package.lock --exclude scripts --exclude test --exclude assets "$HERE/../extras/" "$W/extras/"
cat > "$W/workspace.blood" <<'WS'
Workspace {
    members: ["content", "extras", "loaders"]
    grants: [
        Grant { via: ["http", "schedule"], caps: [.Clock] }
        Grant { via: ["http", "tls"], caps: [.Fs] }
        Grant { via: ["http", "tls.io"], caps: [.Fs, .Net] }
    ]
}
WS
cd "$W"
[ -f package.lock ] || blood pkg lock
blood "$@"
