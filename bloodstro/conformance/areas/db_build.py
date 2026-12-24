"""db: pages that use the database (item 5). With output: server, an on-demand page reads the database on every request
(a row added after the build shows up on the next request), a page marked `export prerender = true` is rendered once at
build time (the same row does not show up), a failing query answers 500 and the server keeps serving, and `bloodstro build`
itself recreated and seeded the database (no manual `bsdb prepare`: the dev/build hook). The static twin: `output: static`
renders the seeded rows into dist/index.html."""
import os, re, sqlite3, html
from lib import record
import _db, _db_scenario as S

AREA = "db_build"
DOC = "docs.astro.build/en/guides/astro-db/#query-your-database (on-demand pages query at request time, static pages at build)"

LIB = '''namespace site.lib.cm

@derive(sql.Row)
pub struct Row { pub _id: i64, pub author: str, pub body: str }

pub fn lines() -> Vec<str> needs { sql.Db } fails { sql.Error } {
    let out: Vec<str> = []
    let rows: Vec<Row> = bloodstro.db.select("Comment").order_by(bloodstro.db.asc("_id")).all<Row>()?
    for r in rows { out.push("${r._id}|${r.author}|${r.body}") }
    out
}

pub fn bad() -> i64 needs { sql.Db } fails { sql.Error } {
    bloodstro.db.select("NoSuchTable").count()?
}
'''

PAGE = '''---
{PRE}
let lines: Vec<str> = bloodstro.db.page(try {
    provide { sql.sqlite.Open(bloodstro.db.db_file(), .{}) } {
        site.lib.cm.lines()?
    }
})?
---
<html><body><pre>{std.text.join(lines, "\\n")}</pre></body></html>
'''

BAD = '''---
let n: i64 = bloodstro.db.page(try {
    provide { sql.sqlite.Open(bloodstro.db.db_file(), .{}) } {
        site.lib.cm.bad()?
    }
})?
---
<html><body>{n}</body></html>
'''


def pre(text):
    m = re.search(r"<pre>(.*?)</pre>", text, re.S)
    return html.unescape(m.group(1)).split("\n") if m else None


def files(prerender_home):
    return {
        "db/config.blood": S.CONFIG_BLOOD,
        "db/seed.blood": S.SEED_BLOOD,
        "src/lib/cm.blood": LIB,
        "src/pages/index.bstro": PAGE.replace("{PRE}", "export prerender = false"),
        "src/pages/baked.bstro": PAGE.replace("{PRE}", "export prerender = true"),
        "src/pages/bad.bstro": BAD.replace("let n", "export prerender = false\nlet n", 1),
    }


class Suite:
    def __init__(self):
        self.site = _db.site("db-build-server", files(False), output="server", prepare=False, mode="preview")
        self.static = _db.site("db-build-static", {k: v for k, v in files(False).items() if "bad" not in k and "baked" not in k} | {
            "src/pages/index.bstro": PAGE.replace("{PRE}", "")}, output="static", prepare=False)
        self.static.mode = "build"

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        s = self.site
        built = s.build()
        if not built or not s.start():
            record(AREA, "server fixture builds and starts", DOC, "ok", False, s.build_log[-600:])
            return
        try:
            seeded = ["1|ada|one", "2|ada|two", "3|bob|three"]
            r = s.get("/")
            record(AREA, "on-demand page lists the rows `bloodstro build` seeded (no manual prepare)", DOC, "\n".join(seeded), r.status == 200 and pre(r.text) == seeded,
                   "%s %r" % (r.status, pre(r.text)))
            c = sqlite3.connect(os.path.join(s.dir, ".bloodstro", "content.db"))
            c.execute("insert into Comment(author, body) values ('zed', 'late')")
            c.commit()
            c.close()
            r = s.get("/")
            record(AREA, "on-demand page queries at request time: a row added after the build shows up", DOC, "4 rows", r.status == 200 and pre(r.text) == seeded + ["4|zed|late"],
                   "%s %r" % (r.status, pre(r.text)))
            r = s.get("/baked")
            record(AREA, "a prerendered page keeps the build-time rows", DOC, "3 rows", r.status == 200 and pre(r.text) == seeded, "%s %r" % (r.status, pre(r.text)))
            r = s.get("/bad")
            r2 = s.get("/")
            record(AREA, "a failing query answers 500 and the server keeps serving", DOC, "500 then 200", r.status == 500 and r2.status == 200,
                   "%s then %s" % (r.status, r2.status))
        finally:
            s.stop()
        st = self.static
        if st.build():
            p = os.path.join(st.dir, "dist", "index.html")
            got = pre(open(p).read()) if os.path.exists(p) else None
            record(AREA, "static output renders the seeded rows into dist/index.html at build time", DOC, "3 rows", got == ["1|ada|one", "2|ada|two", "3|bob|three"], "%r" % (got,))
        else:
            record(AREA, "static output renders the seeded rows into dist/index.html at build time", DOC, "3 rows", False, st.build_log[-500:])


def suites():
    return [Suite()]
