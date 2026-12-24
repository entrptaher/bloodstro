"""rt: Astro-shaped paginate() (data/start/end/size/total/current_page/last_page/url.*), both parameter forms."""
from lib import *

A = "docs.astro.build/en/guides/routing/#pagination + astro/dist/core/render/paginate.js"


def endpoint(ns, opts, pattern_note=""):
    return (
        "namespace site.%s\n\npub const prerender: bool = false\n\n"
        "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
        "    let items: Vec<str> = [\"a\", \"b\", \"c\", \"d\", \"e\", \"f\", \"g\"]\n"
        "    let o = %s\n"
        "    let p = bloodstro.rt.paginate_data(items, o, bloodstro.rt.current_page_of(ctx))\n"
        "    let d = std.bytes.Bytes.new()\n"
        "    for x in p.data { d.push_str(x) }\n"
        "    http.Response.text(200, \"data=${d.to_str() ?? \"\"} start=${p.start} end=${p.end} size=${p.size} total=${p.total} "
        "cur=${p.current_page} last=${p.last_page} url=${p.url.current} prev=${p.url.prev ?? \"-\"} next=${p.url.next ?? \"-\"} "
        "first=${p.url.first ?? \"-\"} lastu=${p.url.last ?? \"-\"}\")\n}\n" % (ns, opts))


FILES = {
    "src/pages/n/[page].blood": endpoint("n.page", 'bloodstro.rt.PaginateOptions { pattern: "/n/[page]", size: 3 }'),
    "src/pages/r/[...page].blood": endpoint("r.page", 'bloodstro.rt.PaginateOptions { pattern: "/r/[...page]", size: 3 }'),
    # static: pages built from get_static_paths(paginate_data_paths)
    "src/pages/s/[...page].bstro": (
        "---\nexport prerender = true\n"
        "pub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> {\n"
        "    bloodstro.rt.paginate_data_paths(7, bloodstro.rt.PaginateOptions { pattern: \"/s/[...page]\", size: 3 })\n}\n"
        "let items: Vec<str> = [\"a\", \"b\", \"c\", \"d\", \"e\", \"f\", \"g\"]\n"
        "let p = bloodstro.rt.paginate_data(items, bloodstro.rt.PaginateOptions { pattern: \"/s/[...page]\", size: 3 }, bloodstro.rt.current_page_of(ctx))\n"
        "let nxt = p.url.next ?? \"\"\n"
        "---\n<p id=\"pg\">{p.current_page}/{p.last_page}</p><a href={nxt}>next</a><i id=\"path\">{ctx.path}|{p.url.current}</i>\n"),
}


def suites():
    s = Site("rt-pagination", FILES, output="server")
    su = Suite(s, "rt_pagination", "rt/src/paginate.blood")

    def chk(path, want):
        def f(s):
            r = s.req(path)
            return r.status == 200 and r.text == want, "status %d body %r" % (r.status, r.text)
        return f
    su.t("[page]: middle page has data/start/end/size/total and all five urls", A, "d..f start=3 end=5, prev/next/first/last",
         chk("/n/2", "data=def start=3 end=5 size=3 total=7 cur=2 last=3 url=/n/2 prev=/n/1 next=/n/3 first=/n/1 lastu=/n/3"))
    su.t("[page]: first page has no prev and no first", A, "prev=- first=-",
         chk("/n/1", "data=abc start=0 end=2 size=3 total=7 cur=1 last=3 url=/n/1 prev=- next=/n/2 first=- lastu=/n/3"))
    su.t("[page]: last page is short, end is inclusive index, no next/last", A, "data=g end=6",
         chk("/n/3", "data=g start=6 end=6 size=3 total=7 cur=3 last=3 url=/n/3 prev=/n/2 next=- first=/n/1 lastu=-"))
    su.t("[...page]: first page lives at the bare route", A + " (includesFirstPageNumber=false)", "url=/r, next=/r/2",
         chk("/r", "data=abc start=0 end=2 size=3 total=7 cur=1 last=3 url=/r prev=- next=/r/2 first=- lastu=/r/3"))
    su.t("[...page]: page 2 links back to the bare route", A, "prev=/r first=/r",
         chk("/r/2", "data=def start=3 end=5 size=3 total=7 cur=2 last=3 url=/r/2 prev=/r next=/r/3 first=/r lastu=/r/3"))

    def static_files(s):
        a, b, c = s.file("dist/client/s/index.html"), s.file("dist/client/s/2/index.html"), s.file("dist/client/s/3/index.html")
        ok = a is not None and b is not None and c is not None and b"1/3" in a and b"2/3" in b and b"3/3" in c and b"/s/2" in a
        return ok, "files %r %r %r" % (a and a[:80], b and b[:80], c and c[:80])
    su.t("static build writes /s, /s/2, /s/3 from paginate_data_paths with the right page object", A, "3 files with 1/3, 2/3, 3/3", static_files)

    def bare_path(s):
        a = s.file("dist/client/s/index.html") or b""
        b = s.file("dist/client/s/2/index.html") or b""
        return b'id="path">/s|/s<' in a and b'id="path">/s/2|/s/2<' in b, "first %r second %r" % (a[-80:], b[-80:])
    su.t("[...page] static: the bare first page is prerendered as /s (ctx.path has no trailing slash), like Astro.url.pathname",
         A + " (getStaticPaths with page undefined gives /s)", "/s|/s and /s/2|/s/2", bare_path)
    return [su]
