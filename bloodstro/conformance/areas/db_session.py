"""db: session driver "sql" (item 10; needs db/patches/gen-db-scope.py in gen and db/patches/rt-session-sql.py in rt).
A login endpoint writes `ctx.session`, the cookie it sets is replayed after the server restarts and the session is still
there (the memory driver loses it), the row is in `_bloodstro_sessions` of the site database, logout destroys it, and a
forged cookie gets nothing. Astro reference: sessions with a persistent driver (docs.astro.build/en/guides/sessions/)."""
import os, re, sqlite3, http.cookies
from lib import record
import _db, _db_scenario as S

AREA = "db_session"
DOC = "docs.astro.build/en/guides/sessions/ (a persistent driver keeps sessions across restarts)"

EP = '''namespace site.api.login

pub const prerender: bool = false

pub fn post(mut ctx: bloodstro.rt.Ctx) -> http.Response {
    if ctx.query_param("out") is .Some(_) {
        ctx.session.destroy()
        return http.Response.text(200, "bye")
    }
    ctx.session.set("user", ctx.query_param("user") ?? "anon")
    http.Response.text(200, "hello")
}
'''

WHO = '''namespace site.api.whoami

pub const prerender: bool = false

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    http.Response.text(200, "user=${ctx.session.get("user") ?? "none"}")
}
'''

# the site mentions bloodstro.db (so it is a db site) and keeps its sessions in the database
PAGE = '''---
export prerender = false
let n = bloodstro.db.select("Comment").count()?
---
<html><body>{n}</body></html>
'''

CONFIG = '''namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://fixture.test"
        output: .Server
        session: bloodstro.rt.SessionConfig { enabled: true, driver: "sql", secure_cookie: .Some(false) }
    }
}
'''


def cookie_of(resp):
    raw = resp.raw_head
    for line in raw.split("\r\n"):
        if line.lower().startswith("set-cookie:") and "bs-session=" in line:
            return line.split(":", 1)[1].strip().split(";")[0]
    return None


class Suite:
    def __init__(self):
        files = {
            "bloodstro.config.blood": CONFIG,
            "db/config.blood": S.CONFIG_BLOOD,
            "db/seed.blood": S.SEED_BLOOD,
            "src/pages/index.bstro": PAGE,
            "src/pages/api/login.blood": EP,
            "src/pages/api/whoami.blood": WHO,
        }
        self.site = _db.site("db-session", files, output="server", prepare=False, mode="preview")

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        s = self.site
        if not s.build() or not s.start():
            record(AREA, "fixture builds and starts (CLI with gen-db-scope.py + rt-session-sql.py)", DOC, "ok", False, s.build_log[-800:])
            return
        try:
            r = s.req("/api/login?user=ada", method="POST", data="")
            ck = cookie_of(r)
            r2 = s.get("/api/whoami", headers={"Cookie": ck} if ck else None)
            record(AREA, "login sets the session cookie; the next request reads the session", DOC, "user=ada",
                   r.status == 200 and ck is not None and r2.text.strip() == "user=ada", "%s cookie=%r %r" % (r.status, ck, r2.text[:80]))
            c = sqlite3.connect(os.path.join(s.dir, ".bloodstro", "content.db"))
            rows = c.execute("select data from _bloodstro_sessions").fetchall()
            c.close()
            record(AREA, "the session is a row of _bloodstro_sessions in the site database", DOC, "1 row with ada", len(rows) == 1 and "ada" in rows[0][0], "%r" % (rows,))
            s.stop()
            started = s.start()
            r3 = s.get("/api/whoami", headers={"Cookie": ck} if ck else None) if started else None
            record(AREA, "the session survives a server restart", DOC, "user=ada after restart",
                   started and r3 is not None and r3.text.strip() == "user=ada", "started=%s %r" % (started, r3.text[:80] if r3 else None))
            forged = ck.split("=", 1)[0] + "=" + "0" * 32 + "." + "x" * 20 if ck else "bs-session=forged"
            r4 = s.get("/api/whoami", headers={"Cookie": forged})
            record(AREA, "a forged session cookie gets no session", DOC, "user=none", r4.text.strip() == "user=none", r4.text[:80])
            r5 = s.req("/api/login?out=1", method="POST", data="", headers={"Cookie": ck} if ck else None)
            r6 = s.get("/api/whoami", headers={"Cookie": ck} if ck else None)
            c = sqlite3.connect(os.path.join(s.dir, ".bloodstro", "content.db"))
            left = c.execute("select count(*) from _bloodstro_sessions").fetchone()[0]
            c.close()
            record(AREA, "logout destroys the session: the row is gone and the old cookie reads nothing", DOC, "user=none, 0 rows",
                   r5.status == 200 and r6.text.strip() == "user=none" and left == 0, "%s %r rows=%s" % (r5.status, r6.text[:80], left))
        finally:
            s.stop()


def suites():
    return [Suite()]
