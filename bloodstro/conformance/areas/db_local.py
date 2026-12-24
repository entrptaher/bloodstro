"""db: the local development database (item 2). `bsdb prepare` builds `.bloodstro/content.db` from db/config.blood and runs
db/seed.blood; the file is compared (schema rows and every table row) with the `.astro/content.db` that a real
@astrojs/db 0.21.3 project writes for the same schema and seed. Also: tables are recreated on every start (rows added
in between are gone), and a changed schema is applied."""
import os, sqlite3
from lib import record
import _db, _db_astro

AREA = "db_local"
DOC = "docs.astro.build/en/guides/astro-db/#seed-your-development-database (@astrojs/db 0.21.3 vite-plugin-db.js recreateTables)"
CONFIG_V2 = '''namespace db.config

pub fn config() -> bloodstro.db.DbConfig {
    bloodstro.db.define_db([
        bloodstro.db.define_table("Author", [
            bloodstro.db.number("id").primary_key(),
            bloodstro.db.text("name"),
            bloodstro.db.text("email").optional(),
        ]),
        bloodstro.db.define_table("Comment", [
            bloodstro.db.text("body"),
            bloodstro.db.boolean("flag").default_bool(true),
            bloodstro.db.number("score").default_float(1.5),
            bloodstro.db.text("tag").optional(),
            bloodstro.db.date("at").default_sql("CURRENT_TIMESTAMP"),
            bloodstro.db.json("meta").default_json("{\\"a\\":1}"),
            bloodstro.db.text("note").default_str("it's"),
            bloodstro.db.number("authorId").references("Author", "id"),
        ]).index(["authorId", "body"], false).named_index("c_flag", ["flag"], true),
    ])
}
'''


def ours(proj):
    rc, out, err = _db.tool("prepare", "--root", proj)
    return rc, (out + err)[-400:], os.path.join(proj, ".bloodstro", "content.db")


class Suite:
    site = _db._Stub()

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        # 1. same schema + seed, v1
        proj = _db.project("local")
        rc, msg, ours_db = ours(proj)
        aok, alog = _db_astro.build("v1")
        same = rc == 0 and aok and _db.dump(ours_db) == _db.dump(_db_astro.db_path())
        record(AREA, "dev database from schema + seed equals the one @astrojs/db creates (schema rows and all rows)", DOC, "identical dump", same,
               "rc=%s %s | astro ok=%s %s" % (rc, msg, aok, alog[-200:]) if not same else "identical", proj)
        # 2. content.db is one self-contained file (no -wal left with data)
        wal = ours_db + "-wal"
        record(AREA, "content.db is self-contained after prepare (no pending WAL)", "n/a", "no -wal data", (not os.path.exists(wal)) or os.path.getsize(wal) == 0,
               "wal size %s" % (os.path.getsize(wal) if os.path.exists(wal) else "none"))
        # 3. restart: rows added in between are gone, in both
        for p in (ours_db, _db_astro.db_path()):
            c = sqlite3.connect(p)
            c.execute("insert into Author(id, name) values (99, 'extra')")
            c.commit()
            c.close()
        rc, msg, _ = ours(proj)
        aok, alog = _db_astro.build("v1")
        extra = lambda p: sqlite3.connect(p).execute("select count(*) from Author where id = 99").fetchone()[0]
        record(AREA, "tables are recreated on every start: a row added since the last start is gone", DOC, "extra rows: 0 and 0",
               rc == 0 and aok and extra(ours_db) == 0 and extra(_db_astro.db_path()) == 0,
               "ours=%s astro=%s %s" % (extra(ours_db), extra(_db_astro.db_path()), msg))
        # 4. schema change is applied
        proj2 = _db.project("local", config=CONFIG_V2)
        rc, msg, ours_db = ours(proj2)
        aok, alog = _db_astro.build("v2")
        same = rc == 0 and aok and _db.dump(ours_db) == _db.dump(_db_astro.db_path())
        record(AREA, "a changed schema (column removed, column added, unique dropped) is applied: dump equals Astro's", DOC, "identical dump", same,
               "identical" if same else "rc=%s %s | astro ok=%s %s\nours=%r\nastro=%r" % (rc, msg, aok, alog[-200:], _db.dump(ours_db)[:4], _db.dump(_db_astro.db_path())[:4]))
        # 5. seed errors fail the command with a message (Astro: build fails)
        bad = _db.project("local-bad", seed="namespace db.seed\n\npub fn seed() needs { sql.Db } fails { sql.Error } {\n    let _ = sql.exec(\"INSERT INTO Nope(x) VALUES(1)\", [])?\n}\n")
        rc, out, err = _db.tool("prepare", "--root", bad)
        record(AREA, "a seed that fails makes the command fail with the database error", "astro build exits 1 when seed.ts throws", "exit 1, message names the file",
               rc == 1 and "content.db" in (out + err), "rc=%s %s" % (rc, (out + err)[-300:]))


def suites():
    return [Suite()]
