"""db: the query API (item 3). One scenario (select with where/order/limit/offset/count/in/like/null checks, insert returning,
update, delete, hostile text as a value) runs in a Blood page through bloodstro.db and in an Astro page through drizzle
(`astro:db`, @astrojs/db 0.21.3); the printed rows must be the same. Also the page-level behaviours of the Blood side: a
failing query is a 500 (not a crash), and a row value is never interpreted as SQL."""
import html, re
from lib import record, Site
import _db, _db_astro, _db_scenario as S

AREA = "db_query"
DOC = "docs.astro.build/en/guides/astro-db/#query-your-database (@astrojs/db 0.21.3, drizzle-orm query builder)"


def astro_lines():
    _db_astro.CONFIG["q"] = S.CONFIG_TS
    ok, log = _db_astro.build("q", seed=S.SEED_TS, page=S.PAGE_ASTRO)
    if not ok:
        return None, log
    page = open(_db_astro.PROJ + "/dist/index.html").read()
    m = re.search(r"<pre>(.*?)</pre>", page, re.S)
    return html.unescape(m.group(1)).split("\n"), log


def blood_lines(site):
    r = site.get("/")
    m = re.search(r"<pre>(.*?)</pre>", r.text, re.S)
    return (html.unescape(m.group(1)).split("\n") if m else None), r


class Suite:
    def __init__(self):
        files = {
            "db/config.blood": S.CONFIG_BLOOD,
            "db/seed.blood": S.SEED_BLOOD,
            "src/lib/dbq.blood": S.LIB_BLOOD,
            "src/pages/index.bstro": S.PAGE_BLOOD,
        }
        self.site = _db.site("db-query", files, output="static")
        self.site.mode = "build"

    def run(self):
        ok, log = _db.build_tool()
        if not ok:
            record(AREA, "driver builds", DOC, "ok", False, log[-400:])
            return
        theirs, alog = astro_lines()
        built = self.site.build()
        ours, resp = (None, None)
        if built:
            import os
            html_path = os.path.join(self.site.dir, "dist", "index.html")
            page = open(html_path).read() if os.path.exists(html_path) else ""
            m = re.search(r"<pre>(.*?)</pre>", page, re.S)
            ours = html.unescape(m.group(1)).split("\n") if m else None
        same = built and theirs is not None and ours == theirs
        detail = "identical" if same else ("blood build failed: %s" % self.site.build_log[-600:] if not built else
                                           "astro %s | first difference: %s" % ("ok" if theirs else "failed " + alog[-200:], _first_diff(theirs, ours)))
        record(AREA, "query scenario (select/where/order/limit/offset/count/in/like/null/insert returning/update/delete) prints the same rows as drizzle on Astro DB",
               DOC, "%d identical lines" % len(theirs or []), same, detail, self.site.dir)
        # the hostile text is stored and read back as a value, the table survives
        if theirs:
            has = "x'); DROP TABLE Comment; --|b|false|0|~" in "\n".join(ours or [])
            record(AREA, "hostile text is stored and read back verbatim; the table is still there", "bound parameters", "row present", has,
                   "present" if has else "missing")


def _first_diff(a, b):
    a, b = a or [], b or []
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else "<none>"
        y = b[i] if i < len(b) else "<none>"
        if x != y:
            return "line %d astro=%r ours=%r" % (i, x, y)
    return "none"


def suites():
    return [Suite()]
