#!/usr/bin/env bash
# ops/snapshot.sh: save every agent's uncommitted work to a pushed side branch, without touching main,
# the working tree or the shared git index. Usage: bash ops/snapshot.sh   (prints the branch name)
set -e
cd "$(dirname "$0")/.."
B=wip/snapshot-$(date -u +%Y%m%d-%H%M)
IDX=$(mktemp -u "$HOME/.cache/lead-idx.XXXX")
GIT_INDEX_FILE=$IDX git read-tree HEAD
GIT_INDEX_FILE=$IDX git add -A .
T=$(GIT_INDEX_FILE=$IDX git write-tree); rm -f "$IDX"
C=$(git commit-tree "$T" -p HEAD -m "WIP snapshot of every agent's uncommitted work at $(date -u +%H:%M) UTC (may not compile; not for main)")
git update-ref "refs/heads/$B" "$C"
git push -q origin "$B" 2>/dev/null
echo "$B $C $(git diff --shortstat HEAD "$C")"
