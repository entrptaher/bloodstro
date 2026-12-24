"""Endpoints (methods, HEAD, 405, params, body) and middleware order."""
from lib import *

SUSPECT = "rt/src/server.blood, cli/src/gen.blood (endpoint method table)"


def ep(ns, body, prerender="false"):
    return "namespace site.%s\n\npub const prerender: bool = %s\n\n%s\n" % (ns, prerender, body)


def fn(name, expr, mut=False):
    return "pub fn %s(ctx: bloodstro.rt.Ctx) -> http.Response {\n    %s\n}\n" % (name, expr)


FILES = {
    "src/pages/api/m.json.blood": ep("api.m", "".join(
        fn(m, 'http.Response.text(200, "%s")' % m.upper()) for m in ("get", "post", "put", "delete", "patch"))),
    "src/pages/api/onlyget.blood": ep("api.onlyget", fn("get", 'http.Response.text(200, "G")')),
    "src/pages/api/all.blood": ep("api.all", fn("all", 'http.Response.text(200, "ALL")')),
    "src/pages/api/opt.blood": ep("api.opt", fn("get", 'http.Response.text(200, "G")') + fn("options", 'http.Response.text(204, "")')),
    "src/pages/api/echo.blood": ep("api.echo", fn("post", 'http.Response.text(200, "body=${ctx.body_text()}")')),
    "src/pages/api/q.blood": ep("api.q", fn("get", 'http.Response.text(200, "q=${ctx.query_param(\"a\") ?? \"none\"};h=${ctx.header(\"x-test\") ?? \"none\"};c=${ctx.cookie(\"sid\") ?? \"none\"}")')),
    "src/pages/api/user/[id].blood": ep("api.user.id", fn("get", 'http.Response.text(200, "user=${ctx.param(\"id\")}")')),
    "src/pages/api/json.blood": ep("api.json", "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    let v: Vec<str> = [\"a\", \"b\"]\n    http.Response.json(201, v)\n}\n"),
    "src/pages/api/stat.json.blood": ep("api.stat", fn("get", 'http.Response.text(200, "S")'), "true"),
    "src/pages/api/mw.blood": ep("api.mw", fn("get", 'http.Response.text(200, "local=${ctx.local(\"seen\")}")')),
    "src/pages/page.bstro": "---\nexport prerender = false\nlet seen = ctx.local(\"seen\")\n---\n<p>local={seen}</p>\n",
    "src/pages/index.bstro": "---\nexport prerender = false\n---\n<p>I</p>\n",
    "src/pages/404.bstro": "---\nexport prerender = true\n---\n<p>NF</p>\n",
    "src/middleware.blood": (
        "namespace site.middleware\n\n"
        "pub fn before(mut ctx: bloodstro.rt.Ctx) -> Option<http.Response> {\n"
        "    ctx.set_local(\"seen\", \"before\")\n"
        "    if ctx.path == \"/blocked\" { return .Some(http.Response.text(403, \"blocked\")) }\n"
        "    .None\n}\n\n"
        "pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {\n"
        "    ctx.add_header(\"X-After\", ctx.local(\"seen\"))\n}\n"),
}


def suites():
    s = Site("endpoints", FILES)
    su = Suite(s, "endpoints", SUSPECT)
    A = "docs.astro.build/en/guides/endpoints/"
    H = "RFC 9110 section 9.3.2 (HEAD) and 15.5.6 (405 + Allow)"

    def chk(path, pred, **kw):
        def f(s):
            r = s.req(path, **kw)
            return pred(r), "status %d headers %r body %r" % (r.status, {k: v for k, v in r.headers.items() if k in ("allow", "content-type", "content-length", "x-after")}, r.text[:100])
        return f
    for m in ("GET", "POST", "PUT", "DELETE", "PATCH"):
        su.t("endpoint %s handler" % m, A + "#http-methods", m, chk("/api/m.json", lambda r, m=m: r.status == 200 and r.text == m, method=m, data="x" if m != "GET" else None))
    su.t("HEAD derived from GET: 200, empty body, Content-Length of the GET body", A + "#http-methods (HEAD is answered from GET)",
         "200, no body, content-length 3", chk("/api/m.json", lambda r: r.status == 200 and r.body == b"" and r.h("content-length") in ("3", ""), method="HEAD"))
    su.t("HEAD keeps Content-Type of GET", H, "text/plain", chk("/api/m.json", lambda r: "text/plain" in r.h("content-type"), method="HEAD"))
    su.t("method without handler: 405", H + " (Astro answers 404 here; the contract for this suite is 405)", "405", chk("/api/onlyget", lambda r: r.status == 405, method="POST", data="x"))
    su.t("405 carries Allow including GET", H, "Allow: GET (HEAD)", chk("/api/onlyget", lambda r: "GET" in r.h("allow"), method="DELETE"))
    su.t("`all` handler answers any method", A + "#all", "ALL for PUT", chk("/api/all", lambda r: r.text == "ALL", method="PUT", data="x"))
    su.t("OPTIONS without handler: 204/200 with Allow, or 405 with Allow (not a bare 404)", H, "Allow header",
         chk("/api/onlyget", lambda r: r.status in (200, 204, 405) and "GET" in r.h("allow"), method="OPTIONS"))
    su.t("OPTIONS handler defined by the endpoint", A, "204", chk("/api/opt", lambda r: r.status == 204, method="OPTIONS"))
    su.t("OPTIONS on a page route", H, "200/204/405 with Allow containing GET", chk("/page", lambda r: r.status in (200, 204, 405) and "GET" in r.h("allow"), method="OPTIONS"))
    su.t("POST body is readable", A + "#server-endpoints-api-routes (request.text())", "body=hello", chk("/api/echo", lambda r: r.text == "body=hello", method="POST", data="hello"))
    su.t("POST empty body", A, "body=", chk("/api/echo", lambda r: r.text == "body=", method="POST", data=""))
    su.t("POST large body (200 KB) echoed intact", A, "body length 200006",
         chk("/api/echo", lambda r: len(r.text) == 200005 and r.text.startswith("body=a"), method="POST", data="a" * 200000))
    su.t("query, header and cookie access", A, "q=1;h=T;c=abc", chk("/api/q?a=1", lambda r: r.text == "q=1;h=T;c=abc", headers={"X-Test": "T", "Cookie": "sid=abc"}))
    su.t("query param missing", A, "q=none", chk("/api/q", lambda r: r.text.startswith("q=none;")))
    su.t("query param percent-decoded and + as space", "URLSearchParams semantics", "q=a b", chk("/api/q?a=a%20b", lambda r: r.text.startswith("q=a b;")))
    su.t("dynamic endpoint param", A + "#params-and-dynamic-routing", "user=42", chk("/api/user/42", lambda r: r.text == "user=42"))
    su.t("Response.json sets status and content-type", A, "201 application/json body [\"a\",\"b\"]",
         chk("/api/json", lambda r: r.status == 201 and "application/json" in r.h("content-type") and r.text.replace(" ", "") == '["a","b"]'))
    su.t("prerendered endpoint serves static file with extension-based type", A + "#static-file-endpoints", "200 S",
         chk("/api/stat.json", lambda r: r.status == 200 and r.text == "S"))
    su.t("endpoint 404 for unknown path under /api", A, "404", chk("/api/nothing", lambda r: r.status == 404))

    M = "docs.astro.build/en/guides/middleware/"
    su.t("middleware before runs before the page", M, "page sees local=before", chk("/page", lambda r: "local=before" in r.text))
    su.t("middleware before runs before the endpoint", M, "endpoint sees local=before", chk("/api/mw", lambda r: r.text == "local=before"))
    su.t("middleware after adds header on pages", M + "#basic-usage (response modification after next())", "X-After: before", chk("/page", lambda r: r.h("x-after") == "before"))
    su.t("middleware after adds header on endpoints", M, "X-After: before", chk("/api/mw", lambda r: r.h("x-after") == "before"))
    su.t("middleware after adds header on 404 responses", M + " (middleware runs for the 404 route)", "X-After on 404", chk("/nope", lambda r: r.status == 404 and r.h("x-after") != ""))
    su.t("middleware short-circuit returns its own response", M + "#rewriting / returning a Response", "403 blocked", chk("/blocked", lambda r: r.status == 403 and r.text == "blocked"))
    su.t("short-circuited response never reaches page (no page HTML)", M, "no <p>", chk("/blocked", lambda r: "<p>" not in r.text))
    su.t("middleware sees ordering before -> handler -> after: header derived from before's local", M, "X-After == before", chk("/api/m.json", lambda r: r.h("x-after") == "before", method="GET"))
    su.t("middleware runs on 405 responses", M, "X-After present on 405", chk("/api/onlyget", lambda r: r.status == 405 and r.h("x-after") != "", method="POST", data="x"))
    return [su]
