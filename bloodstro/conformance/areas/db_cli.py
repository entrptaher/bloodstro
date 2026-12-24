"""db: `db execute`, `db shell --query`, `--remote` and BLOODSTRO_DB_REMOTE_URL / BLOODSTRO_DATABASE_FILE (item 4), against
`astro db execute|shell` of a real @astrojs/db 0.21.3 project with the same schema: same rows after executing a file, same
rows and affected counts from shell queries, same refusals and exit codes."""
import os, sqlite3, subprocess, json
from lib import record
import _db, _db_astro, _db_scenario as S

AREA = "db_cli"
DOC = "docs.astro.build/en/guides/astro-db/#astro-db-cli-reference (@astrojs/db 0.21.3 core/cli/commands)"
EXEC_BLOOD = '''namespace db.exec

pub fn run() needs { sql.Db } fails { sql.Error } {
    let _ = bloodstro.db.insert("Comment").set("author", "zed").set("body", "from exec").exec()?
}
'''
EXEC_TS = '''import { db, Comment } from 'astro:db';
export default async function () {
  await db.insert(Comment).values({ author: 'zed', body: 'from exec' });
}
'''
TRIVIAL_PAGE = "---\nimport { db, Comment } from 'astro:db';\nconst rows = await db.select().from(Comment);\n---\n<html><body>{rows.length}</body></html>\n"


def astro(*args):
    r = subprocess.run(["node", "node_modules/.bin/astro", "db", *args], cwd=_db_astro.PROJ, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout, r.stderr


def astro_rows(out):
    """[rows, rowsAffected] of the object `astro db shell` prints (node inspect format)"""
    r = subprocess.run(["node", "-e", "let s=require('fs').readFileSync(0,'utf8');s=s.replace(/^ResultSetImpl /,'').replace(/(\\d+)n\\b/g,'$1');let o=eval('('+s+')');console.log(JSON.stringify([o.rows.map(r=>Object.values(r)),o.rowsAffected]))"],
                       input=out, capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


def local_db(proj):
    return os.path.join(proj, ".bloodstro", "content.db")


def rows(path, q):
    c = sqlite3.connect(path)
    r = c.execute(q).fetchall()
    c.close()
    return r


class Suite:
    site = _db._Stub()

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        proj = _db.project("cli", config=S.CONFIG_BLOOD, seed=S.SEED_BLOOD)
        open(os.path.join(proj, "db", "exec.blood"), "w").write(EXEC_BLOOD)
        rc, o, e = _db.tool("prepare", "--root", proj)
        aok, alog = _db_astro.build("q", seed=S.SEED_TS, page=TRIVIAL_PAGE)
        open(os.path.join(_db_astro.PROJ, "db", "exec.ts"), "w").write(EXEC_TS)
        if rc != 0 or not aok:
            record(AREA, "fixtures", DOC, "ok", False, "prepare rc=%s %s | astro ok=%s %s" % (rc, (o + e)[-200:], aok, alog[-200:]))
            return
        # execute
        arc, ao, ae = astro("execute", "db/exec.ts")
        rc, o, e = _db.tool("execute", "db/exec.blood", "--root", proj)
        theirs = rows(_db_astro.db_path(), "select _id, author, body from Comment order by _id")
        ours = rows(local_db(proj), "select _id, author, body from Comment order by _id")
        record(AREA, "execute <file> runs the file against the local database: same rows as astro db execute", DOC, "rows %r" % (theirs,),
               arc == 0 and rc == 0 and ours == theirs and "File run successfully." in o and "File run successfully." in ao,
               "ours rc=%s %r %s%s" % (rc, ours, o[-100:], e[-200:]), proj)
        # shell: select
        q = "select author, body from Comment where author = 'zed'"
        arc, ao, ae = astro("shell", "--query", q)
        rc, o, e = _db.tool("shell", "--query", q, "--root", proj)
        ar = astro_rows(ao)
        want = [list(map(str, r)) for r in ar[0]] if ar else None
        got = [l.split("\t") for l in o.strip().splitlines()[1:]]
        record(AREA, "shell --query (select) prints the same rows and the column names", DOC, "header + rows %r" % (want,),
               rc == 0 and want == got and o.splitlines()[0] == "author\tbody", "rc=%s out=%r astro=%r" % (rc, o, ao[-200:]), proj)
        # shell: update count
        q = "update Comment set score = 7 where author = 'ada'"
        arc, ao, ae = astro("shell", "--query", q)
        rc, o, e = _db.tool("shell", "--query", q, "--root", proj)
        ar = astro_rows(ao)
        same_state = rows(local_db(proj), "select count(*) from Comment where score = 7") == rows(_db_astro.db_path(), "select count(*) from Comment where score = 7")
        record(AREA, "shell --query (update) reports the affected rows", DOC, "%s rows" % (ar[1] if ar else "?"),
               rc == 0 and ar is not None and ("%d rows changed" % ar[1]) in o and same_state,
               "rc=%s %r astro=%r" % (rc, o, ao[-200:]))
        # refusals and exit codes
        for title, aargs, bargs, needle in [
            ("shell without --query", ("shell",), ("shell",), "Please provide a query to execute using the --query flag."),
            ("execute without a path", ("execute",), ("execute",), "No file path provided."),
            ("execute with a missing file", ("execute", "db/nope.ts"), ("execute", "db/nope.blood"), "File not found:"),
        ]:
            arc, ao, ae = astro(*aargs)
            rc, o, e = _db.tool(*bargs, "--root", proj)
            record(AREA, "%s: exit 1 and the same message" % title, DOC, "exit 1: " + needle, arc == 1 and rc == 1 and needle in (ao + ae) and needle in (o + e), "rc=%s %s" % (rc, (o + e)[-200:]))
        # a statement that fails in the database: exit 1 with the database message
        rc, o, e = _db.tool("shell", "--query", "select nope from Comment", "--root", proj)
        record(AREA, "shell: a failing statement exits 1 and names the database error", "astro prints the SQLite error and exits 1", "exit 1, no such table or column", rc == 1 and "no such table or column" in (o + e).lower(), "rc=%s %s" % (rc, (o + e)[-200:]))
        # --remote
        remote = os.path.join(_db.CACHE, "remote-cli.db")
        for ext in ("", "-wal", "-shm"):
            if os.path.exists(remote + ext):
                os.remove(remote + ext)
        env = {"BLOODSTRO_DB_REMOTE_URL": "file:" + remote}
        rc1, o1, e1 = _db.tool("push", "--root", proj, env=env)
        rc2, o2, e2 = _db.tool("execute", "db/exec.blood", "--remote", "--root", proj, env=env)
        rc3, o3, e3 = _db.tool("shell", "--remote", "--query", "select author, body from Comment", "--root", proj, env=env)
        local_after = rows(local_db(proj), "select count(*) from Comment where body = 'from exec'")[0][0]
        record(AREA, "--remote runs against BLOODSTRO_DB_REMOTE_URL (a SQLite file), not the local database", DOC, "remote row, local untouched",
               rc1 == 0 and rc2 == 0 and rc3 == 0 and "zed\tfrom exec" in o3 and rows(remote, "select count(*) from Comment")[0][0] == 1 and local_after == 1,
               "push=%s exec=%s shell=%s %r local=%s %s" % (rc1, rc2, rc3, o3, local_after, (e1 + e2 + e3)[-200:]))
        rc, o, e = _db.tool("shell", "--remote", "--query", "select 1", "--root", proj, env={"BLOODSTRO_DB_REMOTE_URL": ""})
        record(AREA, "--remote without the URL variable fails and names it", "astro: missing ASTRO_DB_REMOTE_URL", "exit 1 names BLOODSTRO_DB_REMOTE_URL", rc == 1 and "BLOODSTRO_DB_REMOTE_URL" in (o + e), "rc=%s %s" % (rc, (o + e)[-200:]))
        rc, o, e = _db.tool("shell", "--remote", "--query", "select 1", "--root", proj, env={"BLOODSTRO_DB_REMOTE_URL": "libsql://x.turso.io"})
        record(AREA, "--remote with a scheme this build does not speak (libsql://) is refused with a message", "n/a", "exit 1, unsupported scheme", rc == 1 and "unsupported" in (o + e).lower(), "rc=%s %s" % (rc, (o + e)[-200:]))
        # local database path override
        alt = os.path.join(_db.CACHE, "alt-local.db")
        for ext in ("", "-wal", "-shm"):
            if os.path.exists(alt + ext):
                os.remove(alt + ext)
        rc, o, e = _db.tool("prepare", "--root", proj, env={"BLOODSTRO_DATABASE_FILE": alt})
        record(AREA, "BLOODSTRO_DATABASE_FILE moves the local database (Astro: ASTRO_DATABASE_FILE)", DOC, "alt file has the seed rows",
               rc == 0 and os.path.exists(alt) and rows(alt, "select count(*) from Comment")[0][0] == 3, "rc=%s %s" % (rc, (o + e)[-200:]))


def suites():
    return [Suite()]
