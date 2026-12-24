"""db: the per-request database scope (item 9, needs db/patches/gen-db-scope.py in the CLI). With output: server:
  * a page's frontmatter queries with `?` and no `provide` of its own (the process-wide pool is in scope);
  * an endpoint (user Blood file with `needs { sql.Db }`) inserts rows in a POST handler, the next GET sees them;
  * a POST that writes two rows in `sql.tx_write` and then fails answers 500 and leaves no row behind (rollback);
  * a failing query in a page answers 500 with a database message and the server keeps serving;
  * prerendered pages read the same pool at build time."""
import os, re, html, sqlite3
from lib import record
import _db, _db_scenario as S

AREA = "db_scope"
DOC = "docs.astro.build/en/guides/astro-db/#insert (actions/endpoints write, pages read; transactions roll back)"

LIB = '''namespace site.lib.gb

@derive(sql.Row)
pub struct Row { pub _id: i64, pub author: str, pub body: str }

pub fn lines() -> Vec<str> needs { sql.Db } fails { sql.Error } {
    let out: Vec<str> = []
    for r in bloodstro.db.select("Comment").order_by(bloodstro.db.asc("_id")).all<Row>()? { out.push("${r._id}|${r.author}|${r.body}") }
    out
}
'''

PAGE = '''---
{PRE}
let lines: Vec<str> = site.lib.gb.lines()?
let n = bloodstro.db.select("Comment").count()?
---
<html><body><p>{n}</p><pre>{std.text.join(lines, "\\n")}</pre></body></html>
'''

BAD = '''---
export prerender = false
let n = bloodstro.db.select("NoSuchTable").count()?
---
<html><body>{n}</body></html>
'''

EP = '''namespace site.api.sign

pub const prerender: bool = false

fn add(author: str, body: str) -> i64 needs { sql.Db } fails { sql.Error } {
    bloodstro.db.insert("Comment").set("author", author).set("body", body).exec()?
}

fn add_two_then_fail(author: str) -> i64 needs { sql.Db } fails { sql.Error } {
    sql.tx_write(|mut tx: sql.Tx| -> i64 {
        let _ = bloodstro.db.insert("Comment").set("author", author).set("body", "first").exec_in(mut tx)?
        let _ = bloodstro.db.insert("Comment").set("author", author).set("body", "second").exec_in(mut tx)?
        bloodstro.db.insert("NoSuchTable").set("x", 1i64).exec_in(mut tx)?
    })?
}

pub fn post(ctx: bloodstro.rt.Ctx) -> http.Response needs { sql.Db } {
    let who = ctx.query_param("who") ?? "anon"
    let r = if ctx.query_param("fail") is .Some(_) { try { add_two_then_fail(who)? } } else { try { add(who, ctx.body_text())? } }
    match r {
        .Ok(n) => http.Response.text(200, "added $n"),
        .Err(e) => http.Response.text(500, "db error: ${bloodstro.db.describe_error(e)}"),
    }
}
'''


def pre(text):
    m = re.search(r"<pre>(.*?)</pre>", text, re.S)
    return html.unescape(m.group(1)).split("\n") if m else None


class Suite:
    def __init__(self):
        files = {
            "db/config.blood": S.CONFIG_BLOOD,
            "db/seed.blood": S.SEED_BLOOD,
            "src/lib/gb.blood": LIB,
            "src/pages/index.bstro": PAGE.replace("{PRE}", "export prerender = false"),
            "src/pages/baked.bstro": PAGE.replace("{PRE}", "export prerender = true"),
            "src/pages/bad.bstro": BAD,
            "src/pages/api/sign.blood": EP,
        }
        self.site = _db.site("db-scope", files, output="server", prepare=False, mode="preview")

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        s = self.site
        if not s.build() or not s.start():
            record(AREA, "fixture builds and starts (CLI with gen-db-scope.py)", DOC, "ok", False, s.build_log[-800:])
            return
        try:
            seeded = ["1|ada|one", "2|ada|two", "3|bob|three"]
            r = s.get("/")
            record(AREA, "page frontmatter queries with ? and no provide: seeded rows", DOC, "3 rows", r.status == 200 and pre(r.text) == seeded,
                   "%s %r" % (r.status, pre(r.text) or r.text[:200]))
            r = s.req("/api/sign?who=zed", method="POST", data="hello")
            r2 = s.get("/")
            record(AREA, "an endpoint POST inserts a row; the next GET shows it", DOC, "added 1, 4 rows",
                   r.status == 200 and "added 1" in r.text and pre(r2.text) == seeded + ["4|zed|hello"], "%s %r | %r" % (r.status, r.text[:100], pre(r2.text)))
            r = s.req("/api/sign?who=tx&fail=1", method="POST", data="")
            c = sqlite3.connect(os.path.join(s.dir, ".bloodstro", "content.db"))
            n_tx = c.execute("select count(*) from Comment where author = 'tx'").fetchone()[0]
            c.close()
            record(AREA, "a transaction that fails after two writes answers 500 and leaves neither row", DOC, "500, 0 rows",
                   r.status == 500 and n_tx == 0, "%s %r rows=%s" % (r.status, r.text[:120], n_tx))
            r = s.get("/bad")
            r2 = s.get("/")
            record(AREA, "a failing query in a page answers 500 and the server keeps serving", DOC, "500 then 200",
                   r.status == 500 and r2.status == 200, "%s %r then %s" % (r.status, r.text[:120], r2.status))
            r = s.get("/baked")
            record(AREA, "a prerendered page read the same pool at build time (seeded rows)", DOC, "3 rows", r.status == 200 and pre(r.text) == seeded,
                   "%s %r" % (r.status, pre(r.text)))
        finally:
            s.stop()


def suites():
    return [Suite()]
