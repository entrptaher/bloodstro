#!/usr/bin/env bash
# usage: snap-still.sh <url-or-file> <out-name> [WxH]   -> $SHOTS_DIR/<out-name>.webp (default ~/.cache/bloodstro-design/shots)
[ "$BS_VISUAL" = 1 ] || { echo "browser check: runs only with BS_VISUAL=1" >&2; exit 1; }
set -e
CH=${CHROME:-$(ls "$HOME"/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell 2>/dev/null | tail -1)}
OUT=${SHOTS_DIR:-$HOME/.cache/bloodstro-design/shots}; SZ=${3:-1280,900}; mkdir -p "$OUT"
P=$(mktemp -d "$HOME/.cache/bs-design/chrome.XXXX")
flock /tmp/bloodstro-shot.lock nice -n 10 "$CH" --no-sandbox --disable-gpu --hide-scrollbars --force-prefers-reduced-motion --user-data-dir="$P" --window-size="$SZ" --virtual-time-budget=3000 --screenshot="$OUT/$2.png" "$1" >/dev/null 2>&1
rm -rf "$P"; cwebp -quiet -q 82 "$OUT/$2.png" -o "$OUT/$2.webp" && rm "$OUT/$2.png"; echo "$OUT/$2.webp"
