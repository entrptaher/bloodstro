"""db: typed row structs from the schema (item 6). `bsdb structs` (what `bloodstro sync` runs) writes
`.bloodstro/db/rows.blood`; a page that selects into `db.rows.Comment` (no hand-written struct) builds and renders the
seeded rows. The struct fields must follow the table: implicit _id, Option for optional columns, bool/i64/str."""
import os, re, html
from lib import record
import _db, _db_scenario as S

AREA = "db_sync"
DOC = "docs.astro.build/en/guides/astro-db/#table-configuration-reference (typed rows)"

PAGE = '''---
let lines: Vec<str> = bloodstro.db.page(try {
    provide { sql.sqlite.Open(bloodstro.db.db_file(), .{}) } {
        let out: Vec<str> = []
        let rows: Vec<db.rows.Comment> = bloodstro.db.select("Comment").order_by(bloodstro.db.asc("_id")).all<db.rows.Comment>()?
        for r in rows {
            let note = match r.note { .Some(n) => n.clone(), .None => "~" }
            out.push("${r._id}|${r.author}|${r.body}|${r.flag}|${r.score}|$note")
        }
        out
    }
})?
---
<html><body><pre>{std.text.join(lines, "\\n")}</pre></body></html>
'''


class Suite:
    def __init__(self):
        self.site = _db.site("db-sync", {"db/config.blood": S.CONFIG_BLOOD, "db/seed.blood": S.SEED_BLOOD, "src/pages/index.bstro": PAGE}, output="static", prepare=False)
        self.site.mode = "build"

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        s = self.site
        s.generate()
        rc, o, e = _db.tool("structs", "--root", s.dir)
        rows = os.path.join(s.dir, ".bloodstro", "db", "rows.blood")
        text = open(rows).read() if os.path.exists(rows) else ""
        want = "pub struct Comment {\n    pub _id: i64\n    pub author: str\n    pub body: str\n    pub flag: bool\n    pub score: i64\n    pub note: Option<str>\n}"
        record(AREA, "structs writes one @derive(sql.Row) struct per table, implicit _id first", DOC, "Comment struct", rc == 0 and want in text and "@derive(sql.Row)" in text,
               "rc=%s %s %r" % (rc, (o + e)[-200:], text[-300:]))
        # the page selects into the generated struct: the file goes where `bloodstro sync` puts it, src/lib
        os.makedirs(os.path.join(s.dir, "src", "lib"), exist_ok=True)
        open(os.path.join(s.dir, "src", "lib", "rows.blood"), "w").write(text)
        built = s._build_only()
        p = os.path.join(s.dir, "dist", "index.html")
        got = None
        if built and os.path.exists(p):
            m = re.search(r"<pre>(.*?)</pre>", open(p).read(), re.S)
            got = html.unescape(m.group(1)).split("\n") if m else None
        record(AREA, "a page selects into the generated struct and renders the seeded rows", DOC, "3 rows", got == ["1|ada|one|false|5|~", "2|ada|two|true|9|~", "3|bob|three|false|0|n"],
               "built=%s %r %s" % (built, got, s.build_log[-300:]))


def suites():
    return [Suite()]
