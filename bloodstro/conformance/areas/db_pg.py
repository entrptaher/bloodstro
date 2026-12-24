"""db: PostgreSQL remote (item 4, pkg/pg via sql.pg). A private PostgreSQL 18 (unpacked debs, port 4469, ~/.cache/bs-db/pg.sh)
takes push, verify, execute and shell through BLOODSTRO_DB_REMOTE_URL=postgres://...; schema changes keep data."""
import os, subprocess
from lib import record
import _db, _db_spec as sp
from db_push import BASE, T

AREA = "db_pg"
DOC = "docs.astro.build/en/guides/astro-db/#connect-to-a-libsql-database-with-astro-db (remote database; here PostgreSQL)"
URL = "postgres://bs:bspass@127.0.0.1:4469/postgres?sslmode=disable"
ENV = {"BLOODSTRO_DB_REMOTE_URL": URL}
EMPTY_SEED = "namespace db.seed\n\npub fn seed() needs { sql.Db } fails { sql.Error } {}\n"
EXEC = '''namespace db.exec

pub fn run() needs { sql.Db } fails { sql.Error } {
    let _ = bloodstro.db.insert("Post").set("title", "from exec").set("views", 2i64).exec()?
}
'''


def sh(proj, q):
    return _db.tool("shell", "--remote", "--query", q, "--root", proj, env=ENV)


class Suite:
    site = _db._Stub()

    def run(self):
        ok, log = _db.build_tool()
        subprocess.run([os.path.join(_db.CACHE, "pg.sh"), "start"], capture_output=True)
        try:
            self.go(ok, log)
        finally:
            subprocess.run([os.path.join(_db.CACHE, "pg.sh"), "stop"], capture_output=True)

    def go(self, ok, log):
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        A = BASE
        B = [T("Post", BASE[0][1] + [("code", "text", {"unique": True, "optional": True})])]
        C = [T("Post", B[0][1] + [("subtitle", "text", {"optional": True})])]
        proj = _db.project("pg", config=sp.blood(A), seed=EMPTY_SEED)
        open(os.path.join(proj, "db", "exec.blood"), "w").write(EXEC)
        sh(proj, "drop schema public cascade")
        sh(proj, "create schema public")
        rc, o, e = _db.tool("push", "--root", proj, env=ENV)
        record(AREA, "push to an empty PostgreSQL creates the schema", DOC, "Push complete!", rc == 0 and "Push complete!" in o, "rc=%s %s" % (rc, (o + e)[-300:]), proj)
        rc, o, e = sh(proj, "insert into \"Post\" (title, views) values ('a', 3), ('b', 4)")
        rc2, o2, e2 = _db.tool("execute", "db/exec.blood", "--remote", "--root", proj, env=ENV)
        rc3, o3, e3 = sh(proj, 'select id, title, views from "Post" order by id')
        record(AREA, "execute and shell run against PostgreSQL (primary key is an identity column)", DOC, "3 rows incl. from exec",
               rc2 == 0 and rc3 == 0 and "from exec" in o3 and o3.count("\n") == 4, "exec=%s shell=%s %r %s" % (rc2, rc3, o3, (e + e2 + e3)[-200:]))
        _db.project("pg", config=sp.blood(B), seed=EMPTY_SEED)
        rc, o, e = _db.tool("verify", "--root", proj, "--json", env=ENV)
        record(AREA, "verify reports NO_MATCH for an unpushed change", DOC, "NO_MATCH", rc == 0 and "NO_MATCH" in o, "rc=%s %s" % (rc, o[-200:]))
        rc, o, e = _db.tool("push", "--root", proj, env=ENV)
        rc2, o2, e2 = sh(proj, 'select title, code from "Post" order by id')
        record(AREA, "push of a unique column (recreate through a temp table) keeps the rows", DOC, "3 rows kept",
               rc == 0 and rc2 == 0 and "from exec" in o2 and o2.count("\n") == 4, "rc=%s %r %s" % (rc, o2, (o + e + e2)[-300:]), proj)
        _db.project("pg", config=sp.blood(C), seed=EMPTY_SEED)
        rc, o, e = _db.tool("push", "--root", proj, env=ENV)
        rc2, o2, e2 = sh(proj, 'select subtitle from "Post"')
        record(AREA, "push of an optional column (ALTER TABLE) works", DOC, "column exists", rc == 0 and rc2 == 0, "rc=%s %s" % (rc, (o + e + e2)[-300:]))
        rc, o, e = _db.tool("push", "--root", proj, "--force-reset", env=ENV)
        rc2, o2, e2 = sh(proj, 'select count(*) from "Post"')
        record(AREA, "push --force-reset empties the tables", DOC, "0 rows", rc == 0 and rc2 == 0 and o2.strip().endswith("0"), "rc=%s %r %s" % (rc, o2, (o + e)[-200:]))


def suites():
    return [Suite()]
