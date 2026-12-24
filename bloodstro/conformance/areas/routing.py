"""Routing: priority, collisions, `_` prefix, params, 404."""
from lib import *

SUSPECT = "rt/src/router.blood, cli/src (route discovery)"


def P(body, front=""):
    return "---\nexport prerender = false\n%s\n---\n%s\n" % (front, body)


FILES = {
    "src/pages/index.bstro": P("<p>INDEX</p>"),
    "src/pages/about.bstro": P("<p>ABOUT</p>"),
    "src/pages/[slug].bstro": P("<p>SLUG:{slug}</p>", 'let slug = ctx.param("slug")'),
    "src/pages/[...rest].bstro": P("<p>REST:{rest}</p>", 'let rest = ctx.param("rest")'),
    "src/pages/a/new.bstro": P("<p>A-NEW</p>"),
    "src/pages/a/[id].bstro": P("<p>A-ID:{id}</p>", 'let id = ctx.param("id")'),
    "src/pages/a/[...r].bstro": P("<p>A-REST:{r}</p>", 'let r = ctx.param("r")'),
    "src/pages/b/[x]/[y].bstro": P("<p>B-XY:{x}:{y}</p>", 'let x = ctx.param("x")\nlet y = ctx.param("y")'),
    "src/pages/b/[x]/fixed.bstro": P("<p>B-FIXED:{x}</p>", 'let x = ctx.param("x")'),
    "src/pages/b/static/[y].bstro": P("<p>B-STATIC:{y}</p>", 'let y = ctx.param("y")'),
    "src/pages/_private.bstro": P("<p>PRIVATE</p>"),
    "src/pages/_dir/inner.bstro": P("<p>INNER</p>"),
    "src/pages/a/_hidden.bstro": P("<p>HIDDEN</p>"),
    "src/pages/_e.blood": "namespace site._e\npub const prerender: bool = false\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"PRIVATE-ENDPOINT\")\n}\n",
}


def body_has(path, needle, status=200):
    def fn(s):
        r = s.get(path)
        return r.status == status and needle in r.text, "status %d body %r" % (r.status, r.text[:200])
    return fn


def not_page(path, forbidden):
    """Path must not serve the private page itself (it may fall through to a catch-all route)."""
    def fn(s):
        r = s.get(path)
        return forbidden not in r.text, "status %d body %r" % (r.status, r.text[:200])
    return fn


def suites():
    s = Site("routing", FILES)
    su = Suite(s, "routing", SUSPECT)
    A = "docs.astro.build/en/guides/routing/#route-priority-order"
    su.t("index beats [...rest] at /", A + ": static routes outrank rest", "INDEX", body_has("/", "INDEX"))
    su.t("static beats [slug]", A, "ABOUT", body_has("/about", "ABOUT"))
    su.t("[slug] matches one segment", A, "SLUG:hello", body_has("/hello", "SLUG:hello"))
    su.t("[...rest] matches two segments", A + ": rest params match multiple segments", "REST:x/y", body_has("/x/y", "REST:x/y"))
    su.t("[...rest] matches deep path", A, "REST:x/y/z/w", body_has("/x/y/z/w", "REST:x/y/z/w"))
    su.t("[slug] beats [...rest] for single segment (collision)", A + ": dynamic params outrank rest", "SLUG:rest-or-slug",
         lambda s: ("SLUG:rest-or-slug" in s.get("/rest-or-slug").text, s.get("/rest-or-slug").text[:100]))
    su.t("a/new (static) beats a/[id]", A, "A-NEW", body_has("/a/new", "A-NEW"))
    su.t("a/[id] beats a/[...r]", A, "A-ID:7", body_has("/a/7", "A-ID:7"))
    su.t("a/[...r] when 2 segments below a/", A, "A-REST:new/extra", body_has("/a/new/extra", "A-REST:new/extra"))
    su.t("/a matches a/[...r] with empty rest (static first segment outranks [slug])", A + ": routes compare segment by segment, static before dynamic; a rest param may match zero segments", "A-REST:", body_has("/a", "A-REST:"))
    su.t("b/static/[y] beats b/[x]/[y] (segment-wise static first)", A, "B-STATIC:q", body_has("/b/static/q", "B-STATIC:q"))
    su.t("b/[x]/fixed beats b/[x]/[y]", A, "B-FIXED:1", body_has("/b/1/fixed", "B-FIXED:1"))
    su.t("b/[x]/[y] generic", A, "B-XY:1:2", body_has("/b/1/2", "B-XY:1:2"))
    su.t("routes are case sensitive", "Astro route matching is case-sensitive regexes", "SLUG:ABOUT", body_has("/ABOUT", "SLUG:ABOUT"))
    su.t("percent-decoded param", "Astro decodes params (decodeURI) before handing them to the page", "SLUG:café", body_has("/caf%C3%A9", "SLUG:café"))
    su.t("param with a dot", "[slug] matches 'foo.bar' in SSR", "SLUG:foo.bar", body_has("/foo.bar", "SLUG:foo.bar"))
    P_ = "docs.astro.build/en/guides/routing/#excluding-pages: files/dirs prefixed with _ are not routes"
    su.t("_private.bstro is not a route", P_, "PRIVATE absent", not_page("/_private", "PRIVATE"))
    su.t("_private falls through to [slug] (as an unknown name)", P_, "SLUG:_private", body_has("/_private", "SLUG:_private"))
    su.t("_dir/inner is not a route", P_, "INNER absent", not_page("/_dir/inner", "INNER"))
    su.t("_dir/inner falls to rest", P_, "REST:_dir/inner", body_has("/_dir/inner", "REST:_dir/inner"))
    su.t("a/_hidden is not a route", P_, "HIDDEN absent", not_page("/a/_hidden", "HIDDEN"))
    su.t("_e.blood endpoint is not a route", P_, "PRIVATE-ENDPOINT absent", not_page("/_e", "PRIVATE-ENDPOINT"))
    su.t("query string does not affect matching", A, "ABOUT", body_has("/about?x=1&y=2", "ABOUT"))
    su.t("fragment-free: ?-only path", A, "INDEX", body_has("/?x=1", "INDEX"))
    return [su]
