"""db: `bloodstro db push|execute|shell --remote` against a libSQL HTTP server (item 8): BLOODSTRO_DB_REMOTE_URL=http://... and
BLOODSTRO_DB_APP_TOKEN (Astro: ASTRO_DB_REMOTE_URL / ASTRO_DB_APP_TOKEN), DATABASE_URL as an alias. The server is
_hrana_mock.py over a real SQLite file, read back with sqlite3."""
import os, sqlite3, threading
from lib import record, fixed_port
import _db, _hrana_mock, _db_scenario as S

AREA = "db_hrana_cli"
DOC = "docs.astro.build/en/guides/astro-db/#connect-a-libsql-database-for-production"
PORT = int(os.environ.get("DB_HRANA_PORT") or fixed_port(AREA, 0))
EXEC = '''namespace db.exec

pub fn run() needs { sql.Db } fails { sql.Error } {
    let _ = bloodstro.db.insert("Comment").set("author", "zed").set("body", "over http").exec()?
}
'''


class Suite:
    site = _db._Stub()

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        path = os.path.join(_db.CACHE, "hrana-cli.db")
        for ext in ("", "-wal", "-shm", "-journal"):
            if os.path.exists(path + ext):
                os.remove(path + ext)
        srv = _hrana_mock.make_server(path, "secret-token", PORT)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            proj = _db.project("hrana-cli", config=S.CONFIG_BLOOD, seed=S.SEED_BLOOD)
            open(os.path.join(proj, "db", "exec.blood"), "w").write(EXEC)
            env = {"BLOODSTRO_DB_REMOTE_URL": "http://127.0.0.1:%d" % PORT, "BLOODSTRO_DB_APP_TOKEN": "secret-token"}
            rc, o, e = _db.tool("push", "--root", proj, env=env)
            c = sqlite3.connect(path)
            tables = sorted(r[0] for r in c.execute("select name from sqlite_master where type='table'"))
            c.close()
            record(AREA, "push over HTTP creates the schema and the snapshot table on the libSQL server", DOC, "Comment + _bloodstro_db_snapshot",
                   rc == 0 and "Push complete!" in o and "Comment" in tables and "_bloodstro_db_snapshot" in tables, "rc=%s %r %s" % (rc, tables, (o + e)[-300:]), proj)
            rc, o, e = _db.tool("push", "--root", proj, env=env)
            record(AREA, "a second push sees the pushed snapshot: up to date", DOC, "Database schema is up to date.", rc == 0 and "up to date" in o, "rc=%s %s" % (rc, (o + e)[-200:]))
            rc, o, e = _db.tool("execute", "db/exec.blood", "--remote", "--root", proj, env=env)
            rc2, o2, e2 = _db.tool("shell", "--remote", "--query", "select author, body from Comment", "--root", proj, env=env)
            record(AREA, "execute and shell --remote run over HTTP", DOC, "zed / over http", rc == 0 and rc2 == 0 and "zed\tover http" in o2,
                   "exec=%s shell=%s %r %s" % (rc, rc2, o2, (e + e2)[-200:]))
            alias = {"BLOODSTRO_DB_REMOTE_URL": "", "DATABASE_URL": "http://127.0.0.1:%d" % PORT, "BLOODSTRO_DB_APP_TOKEN": "secret-token"}
            rc, o, e = _db.tool("shell", "--remote", "--query", "select count(*) from Comment", "--root", proj, env=alias)
            record(AREA, "DATABASE_URL works when BLOODSTRO_DB_REMOTE_URL is unset", "audit item: DATABASE_URL selects the provider", "count 1", rc == 0 and o.strip().endswith("1"),
                   "rc=%s %r %s" % (rc, o, e[-200:]))
            bad = dict(env, BLOODSTRO_DB_APP_TOKEN="wrong")
            rc, o, e = _db.tool("shell", "--remote", "--query", "select 1", "--root", proj, env=bad)
            record(AREA, "a wrong token is refused (401) and the command exits 1", DOC, "exit 1", rc == 1, "rc=%s %s" % (rc, (o + e)[-200:]))
        finally:
            srv.shutdown()


def suites():
    return [Suite()]
