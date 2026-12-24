"""URL policy: trailingSlash, base, build.format, redirects, rewrite, 404."""
from lib import *

SUSPECT = "rt/src/server.blood, rt/src/router.blood"


def P(body, front="", prerender="false"):
    return "---\nexport prerender = %s\n%s\n---\n%s\n" % (prerender, front, body)


EP = ("namespace site.api.x\npub const prerender: bool = false\n"
      "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"EP\")\n}\n")
BASEFILES = {
    "src/pages/index.bstro": P("<p>INDEX</p>"),
    "src/pages/about.bstro": P("<p>ABOUT</p>"),
    "src/pages/stat.bstro": P("<p>STAT</p>", prerender="true"),
    "src/pages/deep/page.bstro": P("<p>DEEP</p>"),
    "src/pages/api/x.json.blood": EP,
    "public/f.txt": "FILE",
}


def redirect_ok(s, path, codes, loc, method="GET", extra=()):
    r = s.req(path, method=method, args=extra)
    return r.status in codes and r.h("location") == loc, "status %d location %r" % (r.status, r.h("location"))


def g(path, **kw):
    """Fetch once and return the response (for lambdas that need several checks)."""
    return lambda s: s.get(path, **kw)


def trailing_suites():
    out = []
    for mode in ("Always", "Never", "Ignore"):
        s = Site("trail-" + mode.lower(), BASEFILES, trailing=mode)
        su = Suite(s, "url-policy", SUSPECT)
        A = "docs.astro.build/en/reference/configuration-reference/#trailingslash (%s)" % mode.lower()

        def chk(path, pred, mode=mode):
            def fn(s):
                r = s.get(path)
                return pred(r), "status %d location %r body %r" % (r.status, r.h("location"), r.text[:80])
            return fn
        redir_or_404 = lambda r: r.status in (301, 307, 308, 404)
        ok200 = lambda r: r.status == 200
        if mode == "Always":
            su.t("always: /about/ served", A, "200 ABOUT", chk("/about/", lambda r: r.status == 200 and "ABOUT" in r.text))
            su.t("always: /about not 200 (redirect to /about/ or 404)", A, "301/307/308 or 404", chk("/about", redir_or_404))
            su.t("always: /about redirect Location is /about/", A, "Location /about/ when redirecting",
                 chk("/about", lambda r: r.status == 404 or r.h("location") == "/about/"))
            su.t("always: redirect keeps the query", A, "Location /about/?q=1 when redirecting",
                 chk("/about?q=1", lambda r: r.status == 404 or r.h("location") == "/about/?q=1"))
            su.t("always: prerendered page without slash not 200", A, "redirect or 404", chk("/stat", redir_or_404))
            su.t("always: prerendered page with slash 200", A, "200", chk("/stat/", ok200))
            su.t("always: file with extension exempt", A + " (URLs with a file extension are not slashed)", "200", chk("/f.txt", ok200))
            su.t("always: endpoint with extension exempt", A, "200", chk("/api/x.json", ok200))
            su.t("always: root works", A, "200", chk("/", ok200))
        elif mode == "Never":
            su.t("never: /about served", A, "200", chk("/about", lambda r: r.status == 200 and "ABOUT" in r.text))
            su.t("never: /about/ not 200 (redirect to /about or 404)", A, "301/307/308 or 404", chk("/about/", redir_or_404))
            su.t("never: /about/ redirect Location is /about", A, "Location /about when redirecting",
                 chk("/about/", lambda r: r.status == 404 or r.h("location") == "/about"))
            su.t("never: redirect keeps the query", A, "Location /about?q=1 when redirecting",
                 chk("/about/?q=1", lambda r: r.status == 404 or r.h("location") == "/about?q=1"))
            su.t("never: prerendered /stat/ not 200", A, "redirect or 404", chk("/stat/", redir_or_404))
            su.t("never: prerendered /stat 200", A, "200", chk("/stat", ok200))
            su.t("never: endpoint 200", A, "200", chk("/api/x.json", ok200))
            su.t("never: nested page /deep/page", A, "200", chk("/deep/page", ok200))
        else:
            su.t("ignore: /about 200", A, "200", chk("/about", ok200))
            su.t("ignore: /about/ 200", A, "200", chk("/about/", ok200))
            su.t("ignore: /stat 200", A, "200", chk("/stat", ok200))
            su.t("ignore: /stat/ 200", A, "200", chk("/stat/", ok200))
            su.t("ignore: deep /deep/page/ 200", A, "200", chk("/deep/page/", ok200))
        out.append(su)
    return out


def base_suite():
    files = dict(BASEFILES)
    files["src/pages/styled.bstro"] = P("<p class=\"c\">S</p><style>.c{color:red}</style>", prerender="true")
    # a stylesheet above the 4 KB inline limit is linked (small CSS is inlined by inlineStylesheets 'auto')
    files["src/pages/styled.bstro"] = P("<p class=\"c\">S</p><style>.c{color:red}" + "".join(".c%d{color:#%06x;margin:%dpx}" % (i, i * 977, i) for i in range(400)) + "</style>" + "".join("<i class=\"c%d\"></i>" % i for i in range(400)), prerender="true")
    s = Site("base", files, base="/docs")
    su = Suite(s, "base", "rt/src/server.blood (strip_base), cli (asset URLs)")
    A = "docs.astro.build/en/reference/configuration-reference/#base"

    def chk(path, pred):
        def fn(s):
            r = s.get(path)
            return pred(r), "status %d location %r body %r" % (r.status, r.h("location"), r.text[:120])
        return fn
    su.t("base: /docs/about served", A, "200 ABOUT", chk("/docs/about", lambda r: "ABOUT" in r.text))
    su.t("base: /docs/ index", A, "200 INDEX", chk("/docs/", lambda r: "INDEX" in r.text))
    su.t("base: /docs (no slash) index", A, "200 INDEX", chk("/docs", lambda r: "INDEX" in r.text))
    su.t("base: /about outside base is 404", A + " (404 outside base)", "404", chk("/about", lambda r: r.status == 404))
    su.t("base: /docsx not matched by base prefix", A, "404", chk("/docsx/about", lambda r: r.status == 404))
    su.t("base: public file under base", A, "200 FILE", chk("/docs/f.txt", lambda r: r.text == "FILE"))
    su.t("base: public file outside base 404", A, "404", chk("/f.txt", lambda r: r.status == 404))
    su.t("base: endpoint under base", A, "200 EP", chk("/docs/api/x.json", lambda r: r.text == "EP"))
    su.t("base: stylesheet href is prefixed with base", A + ": built asset URLs include base", 'href="/docs/_bs/...css"',
         chk("/docs/styled", lambda r: 'href="/docs/_bs/' in r.text))

    def css(s):
        m = re.search(r'href="(/docs/_bs/[^"]+\.css)"', s.get("/docs/styled").text)
        if not m:
            return False, "no css link"
        r = s.get(m.group(1))
        return r.status == 200 and "immutable" in r.h("cache-control"), "status %d cc %r" % (r.status, r.h("cache-control"))
    su.t("base: prefixed css asset is served immutable", A, "200 + immutable", css)
    return [su]


def format_suite():
    files = {"src/pages/index.bstro": P("<p>I</p>", prerender="true"), "src/pages/about.bstro": P("<p>ABOUT</p>", prerender="true")}
    out = []
    for fmt, want, notwant in (("File", "dist/about.html", "dist/about/index.html"), ("Directory", "dist/about/index.html", "dist/about.html")):
        s = Site("format-" + fmt.lower(), files, output="static", config_extra="        build_format: .%s" % fmt)
        su = Suite(s, "build-format", "rt/src/config.blood + cli/src/project.blood (no build.format option exists)")
        A = "docs.astro.build/en/reference/configuration-reference/#buildformat"
        su.t("build.format=%s writes %s" % (fmt.lower(), want), A, "%s exists, %s absent" % (want, notwant),
             lambda s, w=want, n=notwant: (s.file(w) is not None and s.file(n) is None,
                                           "present: %r %r" % (s.file(w) is not None, s.file(n) is not None)))
        out.append(su)
    return out


def redirect_suite():
    files = {"src/pages/new.bstro": P("<p>NEW</p>"), "src/pages/index.bstro": P("<p>I</p>"),
             "src/pages/posts/[slug].bstro": P("<p>POST:{s}</p>", 'let s = ctx.param("slug")'),
             "src/pages/d/[...p].bstro": P("<p>D:{p}</p>", 'let p = ctx.param("p")')}
    reds = [("/old", "/new", None), ("/tmp", "/new", 302), ("/t307", "/new", 307), ("/t308", "/new", 308), ("/t303", "/new", 303),
            ("/blog/[slug]", "/posts/[slug]", None), ("/docs/[...p]", "/d/[p]", 302), ("/ext", "https://example.com/x?y=1", None)]
    s = Site("redirects", files, redirects=reds)
    su = Suite(s, "redirects", "rt/src/router.blood (redirect rules), rt/src/server.blood")
    A = "docs.astro.build/en/guides/routing/#configured-redirects"
    su.t("redirect default status is 301 + Location", A + ": default 301", "301 /new", lambda s: redirect_ok(s, "/old", (301,), "/new"))
    su.t("redirect status 302", A, "302", lambda s: redirect_ok(s, "/tmp", (302,), "/new"))
    su.t("redirect status 307", A, "307", lambda s: redirect_ok(s, "/t307", (307,), "/new"))
    su.t("redirect status 308", A, "308", lambda s: redirect_ok(s, "/t308", (308,), "/new"))
    su.t("redirect status 303", A + " (303 is an allowed status)", "303", lambda s: redirect_ok(s, "/t303", (303,), "/new"))
    su.t("dynamic redirect [slug]", A + ": /blog/[slug] -> /posts/[slug]", "301 /posts/hello", lambda s: redirect_ok(s, "/blog/hello", (301,), "/posts/hello"))
    su.t("dynamic redirect rest + status", A, "302 /d/a/b/c", lambda s: redirect_ok(s, "/docs/a/b/c", (302,), "/d/a/b/c"))
    su.t("redirect to absolute URL", A + ": external destination", "301 https://example.com/x?y=1", lambda s: redirect_ok(s, "/ext", (301,), "https://example.com/x?y=1"))
    su.t("redirect target page is reachable", A, "200 POST:hello", lambda s: ("POST:hello" in s.get("/posts/hello").text, s.get("/posts/hello")))
    su.t("redirect on HEAD", A, "301 + Location", lambda s: redirect_ok(s, "/old", (301,), "/new", method="HEAD"))
    su.t("redirect with POST uses 308", "Astro redirects non-GET requests with 308 (core/redirects: method GET ? 301 : 308)",
         "308 /new", lambda s: redirect_ok(s, "/old", (308,), "/new", method="POST", extra=("-d", "x=1")))
    su.t("redirect with trailing slash /old/", A, "301 /new (slash ignored)",
         lambda s: (s.get("/old/").status in (301, 308) and s.get("/old/").h("location") == "/new", s.get("/old/")))
    su.t("redirect body has no page content", A, "body without NEW page", lambda s: ("<p>NEW</p>" not in s.get("/old").text, s.get("/old").text[:100]))
    # a static site must not contain on-demand pages (Astro: NoAdapterInstalled), so the static fixture is all prerendered
    sfiles = {"src/pages/new.bstro": P("<p>NEW</p>", prerender="true"), "src/pages/index.bstro": P("<p>I</p>", prerender="true")}
    s2 = Site("redirects-static", sfiles, output="static", redirects=reds[:2])
    su2 = Suite(s2, "redirects", "cli (static redirect pages)")

    def meta(s):
        t = (s.file("dist/old/index.html") or b"").decode()
        return 'http-equiv="refresh"' in t and "url=/new" in t, t[:300]
    su2.t("static redirect writes meta refresh page", "Astro static build: <meta http-equiv=\"refresh\" content=\"0;url=/new\"> (+canonical)", "dist/old/index.html with refresh", meta)
    su2.t("static: preview serves redirect page 200/301", "static hosts serve the generated html", "status 200|301",
          lambda s: (s.get("/old").status in (200, 301), s.get("/old")))
    return [su, su2]


def notfound_suite():
    out = []
    files = {"src/pages/index.bstro": P("<p>I</p>"), "src/pages/404.bstro": P("<h1>CUSTOM-404</h1>", prerender="true"),
             "src/pages/api/x.json.blood": EP}
    s = Site("notfound", files)
    su = Suite(s, "404", "rt/src/server.blood")
    A = "docs.astro.build/en/basics/astro-pages/#custom-404-error-page"

    def chk(path, pred, **kw):
        def fn(s):
            r = s.req(path, **kw)
            return pred(r), "status %d body %r" % (r.status, r.text[:120])
        return fn
    su.t("unknown path: status 404 and custom page", A, "404 + CUSTOM-404", chk("/nope", lambda r: r.status == 404 and "CUSTOM-404" in r.text))
    su.t("unknown nested path", A, "404", chk("/a/b/c/d", lambda r: r.status == 404))
    su.t("unknown path with extension", A, "404", chk("/nope.png", lambda r: r.status == 404))
    su.t("404 content-type html", A, "text/html", chk("/nope", lambda r: "text/html" in r.h("content-type")))
    su.t("404 on HEAD has status 404", A, "404", chk("/nope", lambda r: r.status == 404, method="HEAD"))
    su.t("POST to unknown path", A, "404 or 405 (never 200)", chk("/nope", lambda r: r.status in (404, 405), method="POST", data="x"))
    out.append(su)
    s = Site("notfound-default", {"src/pages/index.bstro": P("<p>I</p>")})
    su = Suite(s, "404", "rt/src/server.blood")
    su.t("no 404 page: unknown path still 404 with a body", A + " (default 404)", "404, non-empty body",
         chk("/nope", lambda r: r.status == 404 and len(r.body) > 0))
    out.append(su)
    return out


def rewrite_suite():
    files = {"src/pages/index.bstro": P("<p>I</p>"), "src/pages/target.bstro": P("<p>TARGET</p>"),
             "src/middleware.blood": 'namespace site.middleware\n\npub fn before(mut ctx: bloodstro.rt.Ctx) -> Option<http.Response> {\n'
             '    if ctx.path == "/mw-rewrite" { return .Some(ctx.rewrite("/target")) }\n    .None\n}\n\n'
             'pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {\n}\n'}
    s = Site("rewrite", files)
    su = Suite(s, "rewrite", "rt (no ctx.rewrite API; see rt/src/ctx.blood)")
    A = "docs.astro.build/en/guides/routing/#rewrites"
    su.t("middleware rewrite serves target content, URL unchanged (200)", A + ": rewrite serves another route without changing the URL",
         "200 TARGET at /mw-rewrite", lambda s: ("TARGET" in s.get("/mw-rewrite").text and s.get("/mw-rewrite").status == 200, s.get("/mw-rewrite")))
    return [su]


def suites():
    return trailing_suites() + base_suite() + format_suite() + redirect_suite() + notfound_suite() + rewrite_suite()
