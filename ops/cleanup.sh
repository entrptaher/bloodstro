#!/usr/bin/env bash
# ops/cleanup.sh: keep CPU, RAM and disk healthy. Safe to run any time; never touches the repo working tree.
# - prunes the Bloodstro compile store to 3 GB (bloodstro cache prune, lock-safe)
# - deletes ubuntu-owned scratch in /tmp older than 3 h (keeps lead briefs, locks, otty/herdr/tmux)
# - deletes ~/.cache/bs-*/**/{e2e*,tmp*,scratch*} dirs older than 1 day
# - reports (does not kill) servers listening on agent ports 4400-4509 for more than 2 h, and any Chromium
set -u
cd "$(dirname "$0")/.."
echo "== store prune"; bloodstro/cli/out/bloodstro cache prune --max-size 3G 2>&1 | tail -2
echo "== /tmp scratch older than 3 h"
find /tmp -mindepth 1 -maxdepth 1 -user "$USER" -mmin +180 \
  ! -name 'bloodstro-build*.lock' ! -name 'bs-*.txt' ! -name 'otty*' ! -name 'herdr*' ! -name 'tmux*' ! -name 'kiro*' ! -name 't3*' ! -name '.X*' \
  -printf '%f\n' 2>/dev/null | head -50 | while read -r f; do rm -rf -- "/tmp/$f"; echo "rm /tmp/$f"; done
echo "== stale agent scratch older than 1 day"
find "$HOME"/.cache/bs-* -mindepth 1 -maxdepth 3 -type d \( -name 'e2e*' -o -name 'tmp*' -o -name 'scratch*' \) -mtime +1 -print -exec rm -rf {} + 2>/dev/null
echo "== long-running listeners on agent ports (report only)"
ss -ltnpH 2>/dev/null | awk '{print $4, $6}' | grep -E ':(44[0-9][0-9]|450[0-9]) ' | while read -r a p; do
  pid=$(echo "$p" | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2); [ -n "$pid" ] || continue
  et=$(ps -o etimes= -p "$pid" 2>/dev/null | tr -d ' '); [ "${et:-0}" -gt 7200 ] && echo "listener $a pid $pid up ${et}s: $(ps -o args= -p "$pid" | cut -c1-80)"
done
echo "== chromium processes: $(ps -eo args | grep -c '^/.*chrome-headless-shell-linux64/chrome-headless-shell' || true)"
df -h / | tail -1; free -m | sed -n 2,3p
