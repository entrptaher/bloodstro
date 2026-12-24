#!/usr/bin/env bash
# Builds db/out/bsdb (the driver behind `bloodstro db ...`) and runs the db unit tests (TEST=1) from a private workspace
# copy ($BLOODSTRO_STORE/dbbuild/ws by default). The driver is std-only, so this takes seconds.
set -eu
export PATH=$HOME/.blood/bin:$PATH
FW=$(cd "$(dirname "$0")/../.." && pwd)
BASE=${BLOODSTRO_STORE:-$HOME/.cache/bloodstro/store}/dbbuild  # one workspace per machine, not any agent's private one
WS=${DB_WS:-$BASE/ws}
STORE=${DB_STORE:-$BASE/db}
mkdir -p "$WS"
cat > "$WS/workspace.blood" <<'W'
Workspace {
    members: ["db", "db/runner", "db/driver", "db/bench", "db/hrana", "db/hranatest"]
    grants: [
        Grant { via: ["sql.sqlite", "bsqlite"], caps: [.Clock, .Fs, .Stdio] }
        Grant { via: ["http", "schedule"], caps: [.Clock] }
        Grant { via: ["http", "tls"], caps: [.Fs] }
        Grant { via: ["http", "tls.io"], caps: [.Fs, .Net] }
    ]
}
W
rsync -a --delete --exclude out --exclude scripts "$FW/db/" "$WS/db/"
cd "$WS"
[ -f package.lock ] || blood pkg lock >/dev/null
[ -z "${TEST:-}" ] || blood --db "$STORE" test
blood --db "$STORE" build bsdb.main -o "$WS/bsdb"
mkdir -p "$FW/db/out"
cp "$WS/bsdb" "$FW/db/out/bsdb.new" && mv -f "$FW/db/out/bsdb.new" "$FW/db/out/bsdb"
echo "ok: built $FW/db/out/bsdb"
