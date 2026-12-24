"""getStaticPaths and pagination."""
from lib import *

SUSPECT = "rt/src/paginate.blood, rt/src/prerender.blood, rt/src/ctx.blood"


def SP(items):
    return "[" + ", ".join(items) + "]"


def stat(body, front="", paths=None):
    gp = ""
    if paths is not None:
        gp = "pub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> {\n    let v: Vec<bloodstro.rt.StaticPath> = %s\n    v\n}\n" % paths
    return "---\nexport prerender = true\n%s%s\n---\n%s\n" % (gp, front, body)


FILES = {
    "src/pages/p/[slug].bstro": stat("<p>S:{slug}</p>", 'let slug = ctx.param("slug")',
                                     SP(['bloodstro.rt.StaticPath.of("slug", "a")', 'bloodstro.rt.StaticPath.of("slug", "b-c")'])),
    "src/pages/r/[...path].bstro": stat("<p>R:{path}</p>", 'let path = ctx.param("path")',
                                       SP(['bloodstro.rt.StaticPath.of("path", "x")', 'bloodstro.rt.StaticPath.of("path", "x/y")', 'bloodstro.rt.StaticPath.of("path", "x/y/z")'])),
    "src/pages/m/[lang]/[id].bstro": stat("<p>M:{lang}:{id}</p>", 'let lang = ctx.param("lang")\nlet id = ctx.param("id")',
                                         SP(['bloodstro.rt.StaticPath.of("lang", "en").with("id", "1")', 'bloodstro.rt.StaticPath.of("lang", "fr").with("id", "2")'])),
    "src/pages/e/[x].bstro": stat("<p>E</p>", "", "[]"),
    "src/pages/dup/[x].bstro": stat("<p>D:{x}</p>", 'let x = ctx.param("x")',
                                    SP(['bloodstro.rt.StaticPath.of("x", "same")', 'bloodstro.rt.StaticPath.of("x", "same")'])),
    "src/pages/pg/index.bstro": stat("<p id=\"m\">{pg.current}|{pg.last}|{pg.size}|{pg.total}|{pg.start}|{pg.end}|{pg.prev_url}|{pg.next_url}</p>",
                                     'let pg = bloodstro.rt.paginate(7, 3, 1, "/pg")'),
    "src/pages/pg/page/[page].bstro": stat("<p id=\"m\">{pg.current}|{pg.last}|{pg.size}|{pg.total}|{pg.start}|{pg.end}|{pg.prev_url}|{pg.next_url}</p>",
                                           'let pg = bloodstro.rt.paginate(7, 3, std.num.parse_u64(ctx.param("page")) ?? 1, "/pg")',
                                           "bloodstro.rt.paginate_paths_from(7, 3, 2)"),
    "src/pages/ex/index.bstro": stat("<p id=\"m\">{pg.current}|{pg.last}|{pg.start}|{pg.end}|{pg.prev_url}|{pg.next_url}</p>",
                                     'let pg = bloodstro.rt.paginate(6, 3, 1, "/ex")'),
    "src/pages/ex/page/[page].bstro": stat("<p id=\"m\">{pg.current}|{pg.last}|{pg.start}|{pg.end}|{pg.prev_url}|{pg.next_url}</p>",
                                           'let pg = bloodstro.rt.paginate(6, 3, std.num.parse_u64(ctx.param("page")) ?? 1, "/ex")',
                                           "bloodstro.rt.paginate_paths_from(6, 3, 2)"),
    "src/pages/zero/index.bstro": stat("<p id=\"m\">{pg.current}|{pg.last}|{pg.start}|{pg.end}|{pg.prev_url}|{pg.next_url}</p>",
                                       'let pg = bloodstro.rt.paginate(0, 3, 1, "/zero")'),
    "src/pages/sz/index.bstro": stat("<p id=\"m\">{pg.current}|{pg.last}|{pg.start}|{pg.end}</p>",
                                     'let pg = bloodstro.rt.paginate(2, 10, 1, "/sz")'),
}


def suites():
    s = Site("data", FILES, output="static")
    su = Suite(s, "static-paths", SUSPECT)
    A = "docs.astro.build/en/reference/routing-reference/#getstaticpaths"

    def body(path, needle, status=200):
        def fn(s):
            r = s.get(path)
            return r.status == status and (needle is None or needle in r.text), "status %d body %r" % (r.status, r.text[:160])
        return fn
    su.t("params: listed value rendered", A, "S:a", body("/p/a", "S:a"))
    su.t("params: value with hyphen", A, "S:b-c", body("/p/b-c", "S:b-c"))
    su.t("params: unlisted value is 404", A + ": only listed paths are built", "404", body("/p/zzz", None, 404))
    su.t("rest params: one segment", A, "R:x", body("/r/x", "R:x"))
    su.t("rest params: two segments", A, "R:x/y", body("/r/x/y", "R:x/y"))
    su.t("rest params: three segments", A, "R:x/y/z", body("/r/x/y/z", "R:x/y/z"))
    su.t("rest params: unlisted 404", A, "404", body("/r/q", None, 404))
    su.t("two params en/1", A, "M:en:1", body("/m/en/1", "M:en:1"))
    su.t("two params fr/2", A, "M:fr:2", body("/m/fr/2", "M:fr:2"))
    su.t("two params unlisted combination 404", A, "404", body("/m/en/2", None, 404))
    su.t("empty getStaticPaths builds nothing", A, "404", body("/e/a", None, 404))
    su.t("duplicate paths do not break the build", "Astro warns about duplicate params and renders once", "S: D:same", body("/dup/same", "D:same"))
    su.t("dist file for param page", A, "dist/p/a/index.html exists", lambda s: (s.file("dist/p/a/index.html") is not None, "missing"))
    su.t("dist file for nested rest page", A, "dist/r/x/y/z/index.html exists", lambda s: (s.file("dist/r/x/y/z/index.html") is not None, "missing"))

    PG = "docs.astro.build/en/guides/routing/#pagination (page.currentPage, lastPage, size, total, start, end, url.prev, url.next)"
    m = lambda path: (lambda s: ((lambda r: (r.status == 200, r.text))(s.get(path))))

    def exact(path, want):
        def fn(s):
            r = s.get(path)
            mm = re.search(r'<p id="m">(.*?)</p>', r.text)
            got = mm.group(1) if mm else r.text[:200]
            return got == want, "status %d got %r" % (r.status, got)
        return fn
    su.t("paginate page 1 of 7 items size 3", PG, "1|3|3|7|0|3||/pg/page/2", exact("/pg", "1|3|3|7|0|3||/pg/page/2"))
    su.t("paginate page 2: prev goes to the index url", PG, "2|3|3|7|3|6|/pg|/pg/page/3", exact("/pg/page/2", "2|3|3|7|3|6|/pg|/pg/page/3"))
    su.t("paginate last page is short, no next", PG, "3|3|3|7|6|7|/pg/page/2|", exact("/pg/page/3", "3|3|3|7|6|7|/pg/page/2|"))
    su.t("paginate beyond last page is 404", PG, "404", lambda s: (s.get("/pg/page/4").status == 404, s.get("/pg/page/4")))
    su.t("paginate exact multiple: 6 items size 3 gives 2 pages", PG, "1|2|0|3||/ex/page/2", exact("/ex", "1|2|0|3||/ex/page/2"))
    su.t("paginate exact multiple: last page", PG, "2|2|3|6|/ex|", exact("/ex/page/2", "2|2|3|6|/ex|"))
    su.t("paginate exact multiple: no empty third page", PG, "404", lambda s: (s.get("/ex/page/3").status == 404, s.get("/ex/page/3")))
    su.t("paginate zero items gives one empty page", "Astro paginate([]) yields one page with data []", "1|1|0|0||", exact("/zero", "1|1|0|0||"))
    su.t("paginate size larger than total", PG, "1|1|0|2", exact("/sz", "1|1|0|2"))

    # getStaticPaths props (Astro passes `props` next to `params`)
    props_files = {"src/pages/pr/[slug].bstro": stat("<p>T:{title}</p>", 'let slug = ctx.param("slug")\nlet title = ctx.prop("title")',
                                                      SP(['bloodstro.rt.StaticPath.of("slug", "a").with_prop("title", "Alpha")']))}
    s2 = Site("data-props", props_files, output="static")
    su2 = Suite(s2, "static-paths", "rt/src/ctx.blood: StaticPath has only params; no props channel")
    su2.t("getStaticPaths props reach the page", A + " (props: {...})", "T:Alpha at /pr/a", lambda s: ("T:Alpha" in s.get("/pr/a").text, s.get("/pr/a")))
    out = [su, su2]
    for nm, val, url, want, label in (("space", "hello world", "/sp/hello%20world", "S:hello world", "value with a space"),
                                      ("utf8", "caf\u00e9", "/sp/caf%C3%A9", "S:caf\u00e9", "non-ASCII value")):
        f = {"src/pages/sp/[slug].bstro": stat("<p>S:{slug}</p>", 'let slug = ctx.param("slug")', SP(['bloodstro.rt.StaticPath.of("slug", "%s")' % val]))}
        s3 = Site("data-" + nm, f, output="static")
        u3 = Suite(s3, "static-paths", "rt/src/prerender.blood (path encoding while prerendering)")
        u3.t("params: " + label + " is built and served, param decoded", A + " (params are percent-encoded in the URL)", want,
             lambda s, url=url, want=want: (want in s.get(url).text and s.get(url).status == 200, s.get(url)))
        out.append(u3)
    return out
