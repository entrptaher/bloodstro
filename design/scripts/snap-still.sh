#!/usr/bin/env bash
# usage: snap.sh <url-or-file> <out-name> [WxH]   -> _work/shots/<out-name>.webp (low priority, one chrome at a time)
[ "$BS_VISUAL" = 1 ] || { echo "browser check: runs only with BS_VISUAL=1 (lead's visual phase)" >&2; exit 1; }
set -e
CH=/home/ubuntu/.cache/ms-playwright/chromium_headless_shell-1260/chrome-headless-shell-linux64/chrome-headless-shell
OUT=/home/ubuntu/dev/_work/shots; SZ=${3:-1280,900}
P=$(mktemp -d "$HOME/.cache/bs-design/chrome.XXXX")
flock /tmp/bloodstro-shot.lock nice -n 10 "$CH" --no-sandbox --disable-gpu --hide-scrollbars --force-prefers-reduced-motion --user-data-dir="$P" --window-size="$SZ" --virtual-time-budget=3000 --screenshot="$OUT/$2.png" "$1" >/dev/null 2>&1
rm -rf "$P"; cwebp -quiet -q 82 "$OUT/$2.png" -o "$OUT/$2.webp" && rm "$OUT/$2.png"; echo "$OUT/$2.webp"
