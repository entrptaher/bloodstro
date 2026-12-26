"""db: pages on a remote database (item 8). One built site, started three times: on its local SQLite file (default), on
PostgreSQL (BLOODSTRO_DB_REMOTE_URL=postgres://... at start) and on a libSQL/Hrana server (BLOODSTRO_DB_REMOTE_URL=http://...
+ BLOODSTRO_DB_APP_TOKEN). The provider is chosen when the process starts (generated main), so the same binary
renders the same HTML from each. Needs gen-uses-db, gen-db-scope and gen-db-remote in the CLI. PostgreSQL is the private one of
~/.cache/bs-db/pg.sh (port 4469); the Hrana server is _hrana_mock.py on a fixed port of this area. Also: an endpoint writes to the remote, a
prerendered page reads the remote at build time, an unreachable remote answers 500."""
import os, re, subprocess, socket, threading, time, signal
from lib import record
import lib, _db, _db_scenario as S, _hrana_mock

AREA = "db_remote"
DOC = "docs.astro.build/en/guides/astro-db/#connect-to-a-libsql-database-with-astro-db (remote database chosen by environment)"
PG_URL = "postgres://bs:bspass@127.0.0.1:4469/postgres?sslmode=disable"
HRANA_PORT = lib.fixed_port(AREA, 0)
HRANA_URL = "http://127.0.0.1:%d" % HRANA_PORT
HRANA_DB = os.path.join(_db.CACHE, "hrana-site.db")

LIB = '''namespace site.lib.gb

@derive(sql.Row)
pub struct Row { pub _id: i64, pub author: str, pub body: str, pub flag: bool, pub score: i64 }

pub fn lines() -> Vec<str> needs { sql.Db } fails { sql.Error } {
    let out: Vec<str> = []
    for r in bloodstro.db.select("Comment").order_by(bloodstro.db.asc("_id")).all<Row>()? { out.push("${r._id}|${r.author}|${r.body}|${r.flag}|${r.score}") }
    out
}
'''

PAGE = '''---
{PRE}
let lines: Vec<str> = site.lib.gb.lines()?
let n = bloodstro.db.select("Comment").filter(bloodstro.db.eq("author", "ada")).count()?
let who = bloodstro.db.select("Comment").filter(bloodstro.db.eq("body", "it's \\"x\\"; DROP TABLE Comment; --")).count()?
---
<html><body><p>{n}/{who}</p><pre>{std.text.join(lines, "\\n")}</pre></body></html>
'''

EP = '''namespace site.api.sign

pub const prerender: bool = false

pub fn post(ctx: bloodstro.rt.Ctx) -> http.Response needs { sql.Db } {
    let r = try { bloodstro.db.insert("Comment").set("author", ctx.query_param("who") ?? "anon").set("body", ctx.body_text()).exec()? }
    match r {
        .Ok(n) => http.Response.text(200, "added $n"),
        .Err(e) => http.Response.text(500, "db error: ${bloodstro.db.describe_error(e)}"),
    }
}
'''

EXEC = '''namespace db.exec

pub fn run() needs { sql.Db } fails { sql.Error } {
    let _ = bloodstro.db.insert("Comment").set("author", "ada").set("body", "one").set("score", 5i64).exec()?
    let _ = bloodstro.db.insert("Comment").set("author", "ada").set("body", "two").set("flag", true).set("score", 9i64).exec()?
    let _ = bloodstro.db.insert("Comment").set("author", "bob").set("body", "three").set("note", "n").exec()?
}
'''


def pre(text):
    import html
    m = re.search(r"<pre>(.*?)</pre>", text, re.S)
    return html.unescape(m.group(1)).split("\n") if m else None


class RSite(lib.Site):
    """lib.Site whose build/start can carry environment (the remote URL) and whose server may be started again."""
    extra = {}

    def env(self):
        e = dict(_db.ENV, BLOODSTRO_STORE=os.environ.get("BLOODSTRO_STORE", _db.STORE_ROOT))
        e.update(self.extra)
        return e

    def build(self):
        if not os.path.isdir(self.dir):
            self.generate()
        r = subprocess.run([lib.BIN, "build"], cwd=self.dir, env=self.env(), capture_output=True, text=True, timeout=1500)
        self.build_log = (r.stdout or "") + (r.stderr or "")
        self.build_ok = r.returncode == 0
        return self.build_ok

    def start(self):
        self.logf = open(os.path.join(self.dir, "server.log"), "w")
        self.proc = subprocess.Popen([lib.BIN, "preview", "--port", str(self.port)], cwd=self.dir, env=self.env(), stdout=self.logf,
                                     stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(200):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                if self.proc.poll() is not None:
                    return False
                time.sleep(0.1)
        return False

    def stop(self):
        if self.proc:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(self.proc.pid, sig)
                except Exception:
                    pass
                try:
                    self.proc.wait(5)
                    break
                except Exception:
                    pass
            self.proc = None
            # a port is reused by the next start: wait until no worker holds it any more
            for _ in range(100):
                try:
                    socket.create_connection(("127.0.0.1", self.port), timeout=0.1).close()
                    time.sleep(0.1)
                except OSError:
                    break
            time.sleep(0.3)


class Suite:
    site = _db._Stub()

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        pg = os.path.join(_db.CACHE, "pg.sh")
        subprocess.run([pg, "start"], capture_output=True)
        srv = None
        try:
            for ext in ("", "-wal", "-shm", "-journal"):
                if os.path.exists(HRANA_DB + ext):
                    os.remove(HRANA_DB + ext)
            srv = _hrana_mock.make_server(HRANA_DB, "tok", HRANA_PORT)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.go()
        finally:
            if srv:
                srv.shutdown()
            subprocess.run([pg, "stop"], capture_output=True)

    def push(self, proj, env):
        a = _db.tool("push", "--root", proj, env=env)
        b = _db.tool("execute", "db/exec.blood", "--remote", "--root", proj, env=env)
        return a[0] == 0 and b[0] == 0, (a[1] + a[2] + b[1] + b[2])[-300:]

    def go(self):
        files = {
            "db/config.blood": S.CONFIG_BLOOD,
            "db/seed.blood": S.SEED_BLOOD,
            "db/exec.blood": EXEC,
            "src/lib/gb.blood": LIB,
            "src/pages/index.bstro": PAGE.replace("{PRE}", "export prerender = false"),
            "src/pages/baked.bstro": PAGE.replace("{PRE}", "export prerender = true"),
            "src/pages/api/sign.blood": EP,
        }
        _db.cli()
        s = RSite("db-remote", files, output="server", mode="preview")
        lib.BIN = _db.cli()
        s.generate()
        if not s.build():
            record(AREA, "fixture builds (CLI with gen-db-remote.py)", DOC, "ok", False, s.build_log[-1500:])
            return
        proj = s.dir
        # the local build seeded .bloodstro/content.db through `bsdb prepare`; the remotes get schema + the same rows
        for q in ("drop schema public cascade", "create schema public"):
            _db.tool("shell", "--remote", "--query", q, "--root", proj, env={"BLOODSTRO_DB_REMOTE_URL": PG_URL})
        ok1, l1 = self.push(proj, {"BLOODSTRO_DB_REMOTE_URL": PG_URL})
        ok2, l2 = self.push(proj, {"BLOODSTRO_DB_REMOTE_URL": HRANA_URL, "BLOODSTRO_DB_APP_TOKEN": "tok"})
        if not (ok1 and ok2):
            record(AREA, "remotes hold the schema and rows", DOC, "pushed", False, "pg=%s hrana=%s %s | %s" % (ok1, ok2, l1, l2))
            return
        want = ["1|ada|one|false|5", "2|ada|two|true|9", "3|bob|three|false|0"]
        results = {}
        for kind, extra in (("sqlite", {}), ("postgresql", {"BLOODSTRO_DB_REMOTE_URL": PG_URL}),
                            ("libsql/hrana", {"BLOODSTRO_DB_REMOTE_URL": HRANA_URL, "BLOODSTRO_DB_APP_TOKEN": "tok"})):
            s.extra = extra
            started = s.start()
            try:
                r = s.get("/") if started else None
                results[kind] = r
                record(AREA, "the page renders the rows from %s" % kind, DOC, "3 seeded rows",
                       started and r.status == 200 and pre(r.text) == want, "started=%s %s %r %s" % (
                           started, r.status if r else None, pre(r.text) if r else None, open(os.path.join(s.dir, "server.log")).read()[-300:]))
            finally:
                s.stop()
        a, b, c = (results.get(k) for k in ("sqlite", "postgresql", "libsql/hrana"))
        same = all(x is not None and x.status == 200 for x in (a, b, c)) and a.body == b.body == c.body
        record(AREA, "the HTML is byte-identical on SQLite, PostgreSQL and libSQL (hostile text bound, not interpolated)", DOC, "equal bodies", same,
               "%d/%d/%d bytes" % tuple(len(x.body) if x else -1 for x in (a, b, c)))
        # writes go to the chosen remote only
        for kind, extra, check in (("postgresql", {"BLOODSTRO_DB_REMOTE_URL": PG_URL}, PG_URL),
                                   ("libsql/hrana", {"BLOODSTRO_DB_REMOTE_URL": HRANA_URL, "BLOODSTRO_DB_APP_TOKEN": "tok"}, HRANA_URL)):
            s.extra = extra
            started = s.start()
            try:
                w = s.req("/api/sign?who=zed", method="POST", data="it's \"x\"; DROP TABLE Comment; --") if started else None
                r = s.get("/") if started else None
                p = pre(r.text) if r else None
                record(AREA, "an endpoint POST inserts into %s and the next page shows it" % kind, DOC, "4 rows, last zed",
                       started and w.status == 200 and p is not None and len(p) == 4 and p[3].startswith("4|zed|"), "%s %r" % (w.text[:80] if w else None, p))
            finally:
                s.stop()
        import sqlite3
        c0 = sqlite3.connect(os.path.join(s.dir, ".bloodstro", "content.db"))
        n_local = c0.execute("select count(*) from Comment").fetchone()[0]
        c0.close()
        record(AREA, "the local SQLite file did not get the remote writes", DOC, "3 rows", n_local == 3, "rows=%s" % n_local)
        # prerender at build time reads the remote that is set while building
        s.extra = {"BLOODSTRO_DB_REMOTE_URL": PG_URL}
        built = s.build()
        s.extra = {}
        started = built and s.start()
        try:
            r = s.get("/baked") if started else None
            p = pre(r.text) if r else None
            record(AREA, "a prerendered page reads the remote database that is set during `bloodstro build`", DOC, "4 rows incl. zed",
                   started and p is not None and len(p) == 4 and p[3].startswith("4|zed|"), "built=%s %r %s" % (built, p, s.build_log[-300:] if not built else ""))
        finally:
            s.stop()
        # an unreachable remote: the pool connects on first use, so every page answers a 500 database error and the server keeps running
        s.extra = {"BLOODSTRO_DB_REMOTE_URL": "postgres://bs:bspass@127.0.0.1:1/postgres?sslmode=disable"}
        started = s.start()
        try:
            r = s.get("/") if started else None
            r2 = s.get("/") if started else None
            log = open(os.path.join(s.dir, "server.log")).read()
            record(AREA, "an unreachable PostgreSQL remote answers 500 (logged as a database error) and the server keeps serving", DOC, "500, 500",
                   started and r.status == 500 and r2.status == 500 and "database error" in log, "started=%s %s %r" % (started, r.status if r else None, log[-120:]))
        finally:
            s.stop()


def suites():
    return [Suite()]
