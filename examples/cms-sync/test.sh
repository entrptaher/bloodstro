#!/usr/bin/env bash
# Run after build.sh and bloodstro build. Keep all test data away from the real store.
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
work=$(mktemp -d)
app= source_pid= worker=
cleanup() {
    for pid in "$worker" "$source_pid" "$app"; do
        if [[ -n $pid ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" || true; fi
    done
    rm -rf "$work"
}
trap cleanup EXIT
unset CMS_TOKEN CMS_PROVIDER CMS_URL CMS_COLLECTION CMS_ENVIRONMENT CMS_SPACE CMS_ID CMS_ITEMS CMS_INTERVAL
cd "$work"
cp -R "$root/dist" .
if [[ ${1:-} == --live ]]; then
    # Public reads only. Never depend on yesterday's item count.
    live() {
        CMS_PROVIDER=$1 CMS_URL=$2 CMS_COLLECTION=$3 "$root/out/refresh"
        grep -q '"digest":' .cms/posts.json
    }
    live json https://jsonplaceholder.typicode.com/posts posts
    live feed https://feeds.bbci.co.uk/news/world/rss.xml posts
    live feed https://github.com/astral-sh/uv/releases.atom posts
    live strapi-flat https://strapi-store-server.onrender.com products
    live payload https://payloadcms.com posts
    exit 0
fi

port=${CMS_TEST_PORT:-45701}
if [[ ! $port =~ ^[1-9][0-9]{0,4}$ ]] || ((port >= 65535)); then
    echo "CMS_TEST_PORT must be between 1 and 65534" >&2
    exit 2
fi
api=$((port + 1))
base="http://127.0.0.1:$port"
export CMS_URL="http://127.0.0.1:$api" CMS_PROVIDER=payload
mkdir -p origin/dist/client/api
cp dist/server dist/server.content.json origin/dist/
PORT=$port ./dist/server --host 127.0.0.1 --in-process &
app=$!

# A second native server serves the current source response as a static file.
# Restart only that server to replace its in-memory asset, never the reader.
publish() {
    if [[ -n $source_pid ]]; then kill "$source_pid"; wait "$source_pid" || true; fi
    echo "$1" >origin/dist/client/api/posts
    (cd origin && PORT=$api exec ./dist/server --host 127.0.0.1 --in-process) &
    source_pid=$!
    for _ in {1..50}; do
        if curl -fs "$CMS_URL/api/posts" | cmp -s - origin/dist/client/api/posts; then return; fi
        sleep 0.1
    done
    echo "Origin failed to start" >&2
    exit 1
}
await_log() {
    for _ in {1..80}; do
        if grep -Fq "$1" refresh.log; then return; fi
        sleep 0.1
    done
    cat refresh.log >&2
    exit 1
}
publish '{"docs":[{"id":"a","title":"First"},{"id":"b","title":"Old"}],"totalPages":1}'
CMS_INTERVAL=1 "$root/out/refresh" 2>refresh.log &
worker=$!
await_log "updated=2 unchanged=0 removed=0 total=2"
curl -fsS "$base/" | grep -q First
cp .cms/posts.json prior
publish '{"docs":[{"id":"b"}],"totalPages":1}'
await_log "sync failed"
cmp prior .cms/posts.json
curl -fsS "$base/" | grep -q Old
publish '{"docs":[{"id":"a","title":"Edited <tag>"}],"totalPages":1}'
await_log "updated=1 unchanged=0 removed=1 total=1"
curl -fsS -D headers "$base/" >page
grep -iq '^Cache-Control: no-store' headers
grep -q 'Edited &lt;tag&gt;' page
if grep -q 'Old' page; then exit 1; fi
kill "$worker"; wait "$worker" || true; worker=
"$root/out/refresh" 2>refresh.log
grep -q "updated=0 unchanged=1 removed=0 total=1" refresh.log
echo "Polling, failed validation, recovery, removal and restart passed."
