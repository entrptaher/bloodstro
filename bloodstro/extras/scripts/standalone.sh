#!/bin/bash
# Run `blood <args>` for bloodstro.extras in a private workspace copy (extras + content), so it never touches the shared package.lock.
set -e
export PATH=$HOME/.blood/bin:$PATH
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${BS_EXTRAS_WS:-/tmp/bs-extras-ws}
mkdir -p "$W/extras" "$W/content"
rsync -a --delete --exclude .blood --exclude package.lock --exclude scripts --exclude test --exclude assets "$HERE/" "$W/extras/"
rsync -a --delete --exclude .blood --exclude package.lock --exclude bench --exclude scripts --exclude fixtures "$HERE/../content/" "$W/content/"
cat > "$W/workspace.blood" <<'WS'
Workspace {
    members: ["content", "extras"]
}
WS
cd "$W"
[ -f package.lock ] || blood pkg lock >/dev/null
blood "$@"
