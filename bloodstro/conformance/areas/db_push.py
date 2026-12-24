"""db: `db push` and `db verify` (item 4). The statements `push` plans for a schema change (add/drop column, recreate table,
add/drop/change index, add/drop table, foreign keys, force reset, data-loss and rename errors) are compared with what
@astrojs/db 0.21.3 `getMigrationQueries` returns for the same two schemas; then a real push to a SQLite file checks that
data survives the change and that a second push is a no-op."""
import json, os, re, sqlite3, subprocess
from lib import record
import _db, _db_spec as sp

AREA = "db_push"
DOC = "docs.astro.build/en/guides/astro-db/#pushing-table-schemas (@astrojs/db 0.21.3 core/cli/migration-queries.js)"
T = lambda name, cols, **extra: (name, cols, extra)

BASE = [T("Post", [("id", "number", {"pk": True}), ("title", "text", {}), ("views", "number", {"default": 0})])]
SCEN = [
    ("add an optional column (ALTER TABLE ADD COLUMN)", BASE,
     [T("Post", BASE[0][1] + [("subtitle", "text", {"optional": True})])]),
    ("add a column with a default", BASE,
     [T("Post", BASE[0][1] + [("draft", "boolean", {"default": False})])]),
    ("add a required column without a default (data loss, recreate)", BASE,
     [T("Post", BASE[0][1] + [("slug", "text", {})])]),
    ("drop a column (ALTER TABLE DROP COLUMN)", BASE,
     [T("Post", [c for c in BASE[0][1] if c[0] != "views"])]),
    ("add a unique column (recreate through a temp table)", BASE,
     [T("Post", BASE[0][1] + [("code", "text", {"unique": True, "optional": True})])]),
    ("change a column's type to one that needs conversion (data loss)", BASE,
     [T("Post", [("id", "number", {"pk": True}), ("title", "number", {}), ("views", "number", {"default": 0})])]),
    ("boolean to number needs no data change", [T("Post", BASE[0][1] + [("flag", "boolean", {"default": False})])],
     [T("Post", BASE[0][1] + [("flag", "number", {"default": 0})])]),
    ("make a column optional (recreate, data kept)", BASE,
     [T("Post", [("id", "number", {"pk": True}), ("title", "text", {"optional": True}), ("views", "number", {"default": 0})])]),
    ("add a table", BASE, BASE + [T("Tag", [("id", "number", {"pk": True}), ("name", "text", {})])]),
    ("drop a table", BASE + [T("Tag", [("id", "number", {"pk": True}), ("name", "text", {})])], BASE),
    ("add an index", BASE, [T("Post", BASE[0][1], indexes=[(["title"], False, None)])]),
    ("change an index (unique)", [T("Post", BASE[0][1], indexes=[(["title"], False, "p_title")])],
     [T("Post", BASE[0][1], indexes=[(["title"], True, "p_title")])]),
    ("drop an index", [T("Post", BASE[0][1], indexes=[(["title", "views"], False, None)])], BASE),
    ("add a column that references another table (recreate)",
     BASE + [T("Author", [("id", "number", {"pk": True}), ("name", "text", {})])],
     [T("Post", BASE[0][1] + [("authorId", "number", {"optional": True, "ref": ("Author", "id")})]), T("Author", [("id", "number", {"pk": True}), ("name", "text", {})])]),
    ("table-level foreign key added (recreate)",
     BASE + [T("Author", [("id", "number", {"pk": True}), ("name", "text", {})])],
     [T("Post", BASE[0][1] + [("authorId", "number", {"optional": True})], fks=[(["authorId"], "Author", ["id"])]), T("Author", [("id", "number", {"pk": True}), ("name", "text", {})])]),
    ("table without a primary key gets a column: _id is carried over", [T("Note", [("body", "text", {})])],
     [T("Note", [("body", "text", {}), ("tag", "text", {"optional": True, "unique": True})])]),
    ("rename a table is refused", BASE, [T("Article", BASE[0][1])]),
    ("rename a column is refused", BASE, [T("Post", [("id", "number", {"pk": True}), ("headline", "text", {}), ("views", "number", {"default": 0})])]),
    ("a deprecated column can be dropped next to a new one",
     [T("Post", BASE[0][1] + [("old", "text", {"optional": True, "deprecated": True})])],
     [T("Post", BASE[0][1] + [("fresh", "text", {"optional": True})])]),
]
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def norm_q(qs):
    return [re.sub(r"_[a-z]{10}\b", "_TMP", q) for q in qs]


def astro_plan(tmp, old, new, reset=False):
    base = os.path.join(_db.CACHE, "mig")
    os.makedirs(base, exist_ok=True)
    vjs = os.path.join(_db.ASTRO_DB, "node_modules/@astrojs/db/dist/runtime/virtual.js")
    for n, spec in (("old", old), ("new", new)):
        open(os.path.join(base, n + ".mjs"), "w").write(sp.ts(spec, source=vjs))
    r = subprocess.run(["node", os.path.join(_db.HERE, "_db_migrate_ref.mjs"), _db.ASTRO_DB, os.path.join(base, "old.mjs"), os.path.join(base, "new.mjs")] + (["reset"] if reset else []),
                       capture_output=True, text=True, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": "node failed: " + (r.stdout + r.stderr)[-300:]}


def remote_env(path):
    return {"BLOODSTRO_DB_REMOTE_URL": "file:" + path}


def blood_plan(name, old, new, remote, reset=False):
    """push `old` for real to a fresh remote file, then dry-run `new`; returns (queries|None, confirmations text, rc, output)."""
    proj = _db.project(name, config=sp.blood(old), seed="namespace db.seed\n\npub fn seed() needs { sql.Db } fails { sql.Error } {}\n")
    if os.path.exists(remote):
        os.remove(remote)
    for ext in ("-wal", "-shm"):
        if os.path.exists(remote + ext):
            os.remove(remote + ext)
    rc, o, e = _db.tool("push", "--root", proj, env=remote_env(remote))
    if rc != 0:
        return None, "", rc, "initial push failed: " + (o + e)[-300:], proj
    _db.project(name, config=sp.blood(new), seed="namespace db.seed\n\npub fn seed() needs { sql.Db } fails { sql.Error } {}\n")
    args = ["push", "--root", proj, "--dry-run"] + (["--force-reset"] if reset else [])
    rc, o, e = _db.tool(*args, env=remote_env(remote))
    m = re.search(r"Statements: (\[.*\])", o)
    qs = json.loads(m.group(1)) if m else None
    return qs, o + e, rc, o + e, proj


class Suite:
    site = _db._Stub()

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        remote = os.path.join(_db.CACHE, "remote-push.db")
        for i, (title, old, new) in enumerate(SCEN):
            a = astro_plan(None, old, new)
            qs, text, rc, full, proj = blood_plan("push-%d" % i, old, new, remote)
            if "error" in a:
                msg = a["error"].split("\n")[0].replace("\u25b6 ", "")
                good = qs is None and rc == 1 and msg.split(":")[0] in full
                record(AREA, "plan: " + title, DOC, "refused: " + msg, good, "rc=%s %s" % (rc, full[-200:]), proj)
                continue
            theirs = norm_q(a["queries"])
            ours = norm_q(qs or [])
            conf_ok = (len(a["confirmations"]) > 0) == ("cannot be handled automatically" in text)
            if a["confirmations"]:
                # data loss: Astro stops; push without --force-reset exits 1 and lists the same reasons
                conf_ok = conf_ok and all(c.split("\n")[0] in text for c in a["confirmations"]) and rc == 1
                good = conf_ok
                record(AREA, "plan: " + title, DOC, "data loss: " + a["confirmations"][0].split("\n")[0], good, "rc=%s %s" % (rc, text[-300:]), proj)
            else:
                good = ours == theirs and rc == 0 and conf_ok
                record(AREA, "plan: " + title, DOC, "%d statements: %s" % (len(theirs), "; ".join(theirs)[:200]), good,
                       "identical" if good else "ours=%r rc=%s" % (ours, rc), proj)
        # force reset: drop everything, create from scratch
        old, new = SCEN[2][1], SCEN[2][2]
        a = astro_plan(None, old, new, reset=True)
        qs, text, rc, full, proj = blood_plan("push-reset", old, new, remote, reset=True)
        record(AREA, "plan: --force-reset drops every table and creates the schema from scratch", DOC, "; ".join(norm_q(a["queries"]))[:200],
               qs is not None and norm_q(qs) == norm_q(a["queries"]), "ours=%r rc=%s" % (qs, rc), proj)


def real_push(self):
    """push A, add rows, push B for real: the rows survive; a second push is a no-op; verify reports MATCH / NO_MATCH / DATA_LOSS."""
    remote = os.path.join(_db.CACHE, "remote-real.db")
    for ext in ("", "-wal", "-shm"):
        if os.path.exists(remote + ext):
            os.remove(remote + ext)
    empty_seed = "namespace db.seed\n\npub fn seed() needs { sql.Db } fails { sql.Error } {}\n"
    A = BASE
    B = [T("Post", [("id", "number", {"pk": True}), ("title", "text", {"optional": True}), ("views", "number", {"default": 0}), ("code", "text", {"unique": True, "optional": True})])]
    proj = _db.project("push-real", config=sp.blood(A), seed=empty_seed)
    env = remote_env(remote)
    rc, o, e = _db.tool("push", "--root", proj, env=env)
    first = rc == 0 and "Database schema is out of date." in o and "Push complete!" in o
    record(AREA, "push to an empty remote creates the schema and records a snapshot", DOC, "out of date, Push complete!", first, "rc=%s %s" % (rc, (o + e)[-300:]), proj)
    c = sqlite3.connect(remote)
    c.execute("insert into Post(id, title, views) values (1, 'a', 3), (2, 'b', 4)")
    c.commit()
    c.close()
    rc, o, e = _db.tool("push", "--root", proj, env=env)
    again = rc == 0 and "Database schema is up to date." in o
    record(AREA, "pushing the same schema again changes nothing", DOC, "Database schema is up to date.", again, "rc=%s %s" % (rc, (o + e)[-200:]), proj)
    rc, o, e = _db.tool("verify", "--root", proj, env=env)
    record(AREA, "verify: MATCH when the remote has the schema", DOC, "exit 0, up to date", rc == 0 and "up to date" in o, "rc=%s %s" % (rc, o[-200:]))
    _db.project("push-real", config=sp.blood(B), seed=empty_seed)
    rc, o, e = _db.tool("verify", "--root", proj, "--json", env=env)
    record(AREA, "verify --json: NO_MATCH when the schema changed", DOC, "code NO_MATCH, exit 0", rc == 0 and '"code":"NO_MATCH"' in o, "rc=%s %s" % (rc, o[-200:]))
    rc, o, e = _db.tool("push", "--root", proj, env=env)
    c = sqlite3.connect(remote)
    rows = c.execute("select id, title, views, code from Post order by id").fetchall()
    sch = c.execute("select sql from sqlite_master where name = 'Post'").fetchone()
    snaps = c.execute("select count(*) from _bloodstro_db_snapshot").fetchone()[0]
    c.close()
    record(AREA, "push of a schema change keeps the data (recreate through a temp table) and records a snapshot per push (as Astro does)", DOC,
           "rows kept, title optional, code unique, 3 snapshots", rc == 0 and rows == [(1, "a", 3, None), (2, "b", 4, None)] and "UNIQUE" in sch[0] and snaps == 3,
           "rc=%s rows=%r sql=%r snaps=%s %s" % (rc, rows, sch, snaps, (o + e)[-200:]), proj)
    C = [T("Post", [("id", "number", {"pk": True}), ("title", "text", {"optional": True}), ("views", "number", {"default": 0}), ("code", "text", {"unique": True, "optional": True}), ("slug", "text", {})])]
    _db.project("push-real", config=sp.blood(C), seed=empty_seed)
    rc, o, e = _db.tool("verify", "--root", proj, "--json", env=env)
    record(AREA, "verify --json: DATA_LOSS exits 1 for a required column without default", DOC, "code DATA_LOSS, exit 1", rc == 1 and '"code":"DATA_LOSS"' in o, "rc=%s %s" % (rc, o[-200:]))
    rc, o, e = _db.tool("push", "--root", proj, "--force-reset", env=env)
    c = sqlite3.connect(remote)
    n = c.execute("select count(*) from Post").fetchone()[0]
    c.close()
    record(AREA, "push --force-reset erases the data and creates the schema from scratch", DOC, "0 rows, exit 0", rc == 0 and n == 0, "rc=%s rows=%s %s" % (rc, n, (o + e)[-200:]), proj)
    rc, o, e = _db.tool("push", "--root", proj, env={"BLOODSTRO_DB_REMOTE_URL": ""})
    record(AREA, "push without a remote URL fails with a message naming the variable", "astro db push without ASTRO_DB_REMOTE_URL", "exit 1, names BLOODSTRO_DB_REMOTE_URL", rc == 1 and "BLOODSTRO_DB_REMOTE_URL" in (o + e), "rc=%s %s" % (rc, (o + e)[-200:]))


Suite.real = real_push
_old_run = Suite.run
def _run(self):
    _old_run(self)
    self.real()
Suite.run = _run


def suites():
    return [Suite()]
