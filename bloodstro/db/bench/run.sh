#!/usr/bin/env bash
# Query latency and memory of bloodstro.db (bsqlite) vs @astrojs/db's client stack (libSQL + drizzle) on the same seed:
# 10,000 rows, 5 operations, median of 5 runs each, peak RSS from /usr/bin/time. Numbers are from a shared machine.
# usage: bash run.sh <dbbench binary> <astro-db dir>
set -eu
BIN=$1; ASTRO=$2
D=$(mktemp -d "$HOME/.cache/bs-db/benchXXXX")
HERE=$(cd "$(dirname "$0")" && pwd)
python3 - "$D/seed.db" <<'P'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute('create table "Item" ("id" integer primary key, "name" text not null, "score" integer not null, "tag" text not null)')
c.executemany('insert into "Item" values (?,?,?,?)', [(i, 'name%d' % i, (i * 37) % 1000, 't%d' % (i % 10)) for i in range(1, 10001)])
c.commit()
P
for who in blood node; do
  for i in 1 2 3 4 5; do
    cp "$D/seed.db" "$D/$who.db"; rm -f "$D/$who.db-wal" "$D/$who.db-shm"
    if [ $who = blood ]; then $BIN "$D/$who.db" 10 >/dev/null 2>&1 || true; else node "$HERE/node/bench.mjs" "$ASTRO" "$D/$who.db" 10 >/dev/null 2>&1 || true; fi   # warm: the first open converts the file to WAL
    if [ $who = blood ]; then /usr/bin/time -f "rss %M" $BIN "$D/$who.db" 2000 > "$D/$who.$i.out" 2> "$D/$who.$i.err"
    else /usr/bin/time -f "rss %M" node "$HERE/node/bench.mjs" "$ASTRO" "$D/$who.db" 2000 > "$D/$who.$i.out" 2> "$D/$who.$i.err"; fi
    grep rss "$D/$who.$i.err" | sed 's/rss /rss /' >> "$D/$who.$i.out"
  done
done
python3 - "$D" <<'P'
import sys, statistics, glob, collections
d = sys.argv[1]
res = {}
for who in ("blood", "node"):
    m = collections.defaultdict(list)
    for f in glob.glob("%s/%s.*.out" % (d, who)):
        for l in open(f):
            k, v = l.split()
            m[k].append(float(v))
    res[who] = {k: statistics.median(v) for k, v in m.items()}
print("%-20s %14s %14s %8s" % ("op (per op)", "bloodstro.db", "@astrojs/db", "x faster"))
for k in ("open", "point_select", "range_100", "count_where", "insert_autocommit", "insert_1000_in_tx"):
    b, n = res["blood"][k], res["node"][k]
    print("%-20s %11.1f us %11.1f us %8.1f" % (k, b / 1000, n / 1000, n / b))
print("%-20s %11.1f MB %11.1f MB %8.1f" % ("peak RSS", res["blood"]["rss"] / 1024, res["node"]["rss"] / 1024, res["node"]["rss"] / res["blood"]["rss"]))
P
rm -rf "$D"
