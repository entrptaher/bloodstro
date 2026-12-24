"""rt: embedding the site in an outer Blood http server (@astrojs/node `mode: "middleware"` equivalent): src/server.blood's
handle() owns every request, registers its own routes, and forwards /app/* to the Bloodstro site (base /app), whose pages,
endpoints and static assets answer as usual; the outer handler can also change the site's responses."""
from lib import *

DOC = "docs.astro.build/en/guides/integrations-guide/node/#middleware (the handler mounted by the user's own server)"

SERVER = """namespace site.server

pub fn routes(mut b: http.RouterBuilder) fails { http.RouteConflict } {
    b.add(.Get, "/", 900001)?
    b.add(.Get, "/health", 900002)?
}

pub fn handle(st: bloodstro.rt.State, mut req: http.Request, app: (mut http.Request) -> http.Response) -> http.Response {
    if bloodstro.rt.path_under(req, "/app") {
        let r = app(mut req)
        return r.with_added_header("X-Outer", "mounted")
    }
    let p = bloodstro.rt.raw_path(req)
    if p == "/health" { return http.Response.text(200, "outer ok") }
    if p == "/" { return http.Response.text(200, "outer home") }
    http.Response.text(404, "outer 404")
}
"""
PAGE = "---\nexport prerender = false\n---\n<p id=\"m\">app page {ctx.path}</p>\n"
STATIC = "---\nexport prerender = true\n---\n<p id=\"m\">app static</p>\n"
EP = ("namespace site.api.ping\n\npub const prerender: bool = false\n\n"
      "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"pong\")\n}\n")


def suites():
    files = {"src/server.blood": SERVER, "src/pages/index.bstro": PAGE, "src/pages/about.bstro": PAGE,
             "src/pages/static.bstro": STATIC, "src/pages/api/ping.blood": EP, "public/robots.txt": "User-agent: *\n"}
    s = Site("rt-embed", files, output="server", base="/app")
    su = Suite(s, "rt_embed", "rt/src/container.blood path_under, rt/patches/05-gen-server.py")

    def chk(path, status, text, outer):
        def f(s):
            r = s.req(path)
            ok = r.status == status and text in r.text and (r.h("x-outer") == "mounted") == outer
            return ok, "%d %r x-outer=%r" % (r.status, r.text[:80], r.h("x-outer"))
        return f
    su.t("outer route / answered by the outer handler", DOC, "200 outer home", chk("/", 200, "outer home", False))
    su.t("outer route /health answered by the outer handler", DOC, "200 outer ok", chk("/health", 200, "outer ok", False))
    su.t("/app/ is the site's index page (on demand), with the outer header", DOC, "200 app page", chk("/app/", 200, "app page /app", True))
    su.t("/app/about is a site page", DOC, "200 app page /app/about", chk("/app/about", 200, "app page /app/about", True))
    su.t("/app/static/ is a prerendered site file", DOC, "200 app static", chk("/app/static/", 200, "app static", True))
    su.t("/app/api/ping is a site endpoint", DOC, "200 pong", chk("/app/api/ping", 200, "pong", True))
    su.t("/app/robots.txt is a site public file", DOC, "200 robots", chk("/app/robots.txt", 200, "User-agent", True))
    su.t("an unknown /app path gets the site's 404", DOC, "404 from the site", chk("/app/nope", 404, "", True))
    su.t("an unknown outer path gets the outer 404", DOC, "404 outer 404", chk("/elsewhere", 404, "outer 404", False))
    return [su]
