"""HTTP semantics of the production server: ETag/304, Range, content negotiation, caching, HEAD/OPTIONS, keep-alive."""
import gzip, hashlib
from lib import *

SUSPECT = "rt/src/assets.blood (store.respond), rt/src/server.blood"

BIG = "".join("<p>paragraph %d lorem ipsum dolor sit amet consectetur adipiscing elit</p>" % i for i in range(300))
FILES = {
    "src/pages/index.bstro": "---\nexport prerender = true\n---\n<html><head><title>t</title></head><body><p class=\"c\">hello</p>" + BIG + "<style>.c{color:red}</style><script>console.log(1)</script></body></html>\n",
    "src/pages/small.bstro": "---\nexport prerender = true\n---\n<p>tiny</p>\n",
    "src/pages/ssr.bstro": "---\nexport prerender = false\n---\n<p>dynamic " + "x" * 3000 + "</p>\n",
    "public/hello.txt": "hello world\n",
    "public/a b.txt": "SPACE\n",
    "public/data.bin": os.urandom(100000),
    "public/x.svg": "<svg xmlns=\"http://www.w3.org/2000/svg\"/>",
    "public/d.json": "{\"a\":1}",
    "public/noext": "NOEXT",
    "public/.hidden": "HIDDEN",
}


def assets(s):
    h = s.get("/").text
    css = re.search(r'href="(/_bs/[^"]+\.css)"', h)
    js = re.search(r'src="(/_bs/[^"]+\.js)"', h)
    return (css.group(1) if css else None), (js.group(1) if js else None)


def suites():
    s = Site("transport", FILES, config_extra='        inline_stylesheets: "never"')
    su = Suite(s, "http", SUSPECT)
    E = "RFC 9110 section 8.8.3 (ETag) / 13.1.2 (If-None-Match) / 15.4.5 (304)"
    N = "RFC 9110 section 12.5.3 (Accept-Encoding) and 8.8.3: distinct representations need distinct validators"

    def hdr(path, name, **kw):
        return s.get(path, **kw).h(name)

    def etag_present(s):
        r = s.get("/small")
        return re.fullmatch(r'(W/)?"[^"]+"', r.h("etag")) is not None, "etag %r" % r.h("etag")
    su.t("ETag is a quoted entity tag on pages", E, '"..." or W/"..."', etag_present)

    def etag_stable(s):
        a, b = s.get("/small").h("etag"), s.get("/small").h("etag")
        return a == b and a != "", "%r %r" % (a, b)
    su.t("ETag stable across requests", E, "same value", etag_stable)
    su.t("ETag differs between different pages", E, "different", lambda s: (s.get("/small").h("etag") != s.get("/").h("etag"), "%r %r" % (s.get("/small").h("etag"), s.get("/").h("etag"))))

    def inm(path, mk, want, **kw):
        def f(s):
            et = s.get(path).h("etag")
            r = s.get(path, headers=dict({"If-None-Match": mk(et)}, **kw.get("headers", {})))
            return r.status == want and (want != 304 or r.body == b""), "status %d etag %r body %d bytes" % (r.status, et, len(r.body))
        return f
    su.t("If-None-Match exact -> 304 with empty body", E, "304", inm("/small", lambda e: e, 304))
    su.t("304 repeats the ETag", E + " (304 must carry the validator)", "ETag in 304",
         lambda s: ((lambda r, e: (r.h("etag") == e != "", "304 etag %r vs %r" % (r.h("etag"), e)))(s.get("/small", headers={"If-None-Match": s.get("/small").h("etag")}), s.get("/small").h("etag"))))
    su.t("If-None-Match weak form W/ -> 304", E + " (weak comparison for If-None-Match)", "304", inm("/small", lambda e: "W/" + e.removeprefix("W/"), 304))
    su.t("If-None-Match list containing the tag -> 304", E, "304", inm("/small", lambda e: '"zzz", ' + e + ', "yyy"', 304))
    su.t("If-None-Match * -> 304", E, "304", inm("/small", lambda e: "*", 304))
    su.t("If-None-Match different tag -> 200 with body", E, "200", inm("/small", lambda e: '"other"', 200))
    su.t("If-None-Match garbage does not crash -> 200", E, "200", inm("/small", lambda e: "garbage\x01"[:-1] + "x", 200))
    su.t("304 on HEAD", E, "304", lambda s: (s.get("/small", method="HEAD", headers={"If-None-Match": s.get("/small").h("etag")}).status == 304, "no"))
    su.t("304 for POST? (If-None-Match must not make a POST 304)", E, "not 304", lambda s: (s.req("/small", method="POST", data="x", headers={"If-None-Match": "*"}).status != 304, "no"))
    su.t("304 does not carry Content-Length of the full body with a body", E, "no body bytes",
         lambda s: ((lambda r: (len(r.body) == 0, "%d" % len(r.body)))(s.get("/small", headers={"If-None-Match": s.get("/small").h("etag")}))))

    def ssr_etag(s):
        r = s.get("/ssr")
        e = r.h("etag")
        if not e:
            return True, "SSR response has no ETag (acceptable: validators are optional)"
        r2 = s.get("/ssr", headers={"If-None-Match": e})
        return r2.status == 304, "etag %r -> %d" % (e, r2.status)
    su.t("on-demand page: ETag if given must produce 304", E, "304 or no ETag", ssr_etag)

    # caching
    css, js = (None, None)

    def cache_asset(kind):
        def f(s):
            c, j = assets(s)
            p = c if kind == "css" else j
            if not p:
                return False, "no %s asset linked from /" % kind
            r = s.get(p)
            cc = r.h("cache-control")
            return r.status == 200 and "immutable" in cc and "max-age=31536000" in cc and "public" in cc, "status %d cache-control %r" % (r.status, cc)
        return f
    C = "docs.astro.build/en/guides/deploy/ (fingerprinted _astro assets are served with Cache-Control: public, max-age=31536000, immutable)"
    su.t("/_bs/*.css: public, max-age=31536000, immutable", C, "immutable one year", cache_asset("css"))
    su.t("/_bs/*.js: public, max-age=31536000, immutable", C, "immutable one year", cache_asset("js"))

    def ct(path_fn, want):
        def f(s):
            p = path_fn(s)
            if not p:
                return False, "no path"
            r = s.get(p)
            return want in r.h("content-type").lower(), "content-type %r" % r.h("content-type")
        return f
    su.t("css content-type", C, "text/css", ct(lambda s: assets(s)[0], "text/css"))
    su.t("js content-type", C, "javascript", ct(lambda s: assets(s)[1], "javascript"))
    su.t("html content-type has charset=utf-8", "Astro/Node adapter: text/html", "text/html; charset=utf-8", ct(lambda s: "/", "text/html; charset=utf-8"))
    su.t("txt content-type", "static file mime by extension", "text/plain", ct(lambda s: "/hello.txt", "text/plain"))
    su.t("svg content-type", "static file mime by extension", "image/svg+xml", ct(lambda s: "/x.svg", "image/svg+xml"))
    su.t("json content-type", "static file mime by extension", "application/json", ct(lambda s: "/d.json", "application/json"))
    su.t("unknown extension falls back to octet-stream", "static file mime by extension", "application/octet-stream", ct(lambda s: "/data.bin", "application/octet-stream"))

    def html_cc(s):
        cc = s.get("/small").h("cache-control")
        return "immutable" not in cc and "max-age=31536000" not in cc, "cache-control %r" % cc
    su.t("html pages are not immutable", C + " (HTML must revalidate)", "no immutable on html", html_cc)
    su.t("public files are not immutable", C, "no immutable", lambda s: ("immutable" not in s.get("/hello.txt").h("cache-control"), s.get("/hello.txt").h("cache-control")))
    su.t("missing /_bs/ file is 404 and not cached immutable", C, "404, no immutable",
         lambda s: ((lambda r: (r.status == 404 and "immutable" not in r.h("cache-control"), "status %d cc %r" % (r.status, r.h("cache-control"))))(s.get("/_bs/nope.12345678.js"))))

    # negotiation
    def enc(ae, want, path="/"):
        def f(s):
            r = s.get(path, headers={"Accept-Encoding": ae})
            got = r.h("content-encoding")
            return got == want, "Accept-Encoding %r -> Content-Encoding %r (status %d)" % (ae, got, r.status)
        return f
    su.t("br negotiated", N, "br", enc("br", "br"))
    su.t("gzip negotiated", N, "gzip", enc("gzip", "gzip"))
    su.t("br preferred over gzip when both accepted", N, "br", enc("gzip, br", "br"))
    su.t("deflate only: identity", N, "none", enc("deflate", ""))
    su.t("identity only: identity", N, "none", enc("identity", ""))
    su.t("no Accept-Encoding: identity", N, "none", lambda s: (s.get("/").h("content-encoding") == "", s.get("/").h("content-encoding")))
    su.t("q=0 excludes br", N, "gzip", enc("br;q=0, gzip", "gzip"))
    su.t("q-values: gzip;q=1, br;q=0.5 prefers gzip", N + " (q-values rank the codings)", "gzip", enc("gzip;q=1.0, br;q=0.5", "gzip"))
    su.t("mixed case token BR accepted", N + " (content codings are case-insensitive)", "br", enc("BR", "br"))
    su.t("Accept-Encoding: * served compressed", N, "br or gzip", lambda s: (s.get("/", headers={"Accept-Encoding": "*"}).h("content-encoding") in ("br", "gzip"), s.get("/", headers={"Accept-Encoding": "*"}).h("content-encoding")))
    su.t("Vary: Accept-Encoding on negotiated resource", "RFC 9110 section 12.5.5", "Vary contains Accept-Encoding", lambda s: ("accept-encoding" in s.get("/", headers={"Accept-Encoding": "br"}).h("vary").lower(), s.get("/", headers={"Accept-Encoding": "br"}).h("vary")))
    su.t("Vary: Accept-Encoding also on the identity response", "RFC 9110 section 12.5.5", "Vary contains Accept-Encoding", lambda s: ("accept-encoding" in s.get("/").h("vary").lower(), s.get("/").h("vary")))

    def gz_round(s):
        r = s.raw(b"GET / HTTP/1.1\r\nHost: localhost\r\nAccept-Encoding: gzip\r\nConnection: close\r\n\r\n")
        h, _, b = r.partition(b"\r\n\r\n")
        plain = s.raw(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n").partition(b"\r\n\r\n")[2]
        try:
            d = gzip.decompress(b)
        except Exception as e:
            return False, "gzip decode failed: %r (%d bytes)" % (e, len(b))
        return d == plain, "decoded %d bytes vs identity %d bytes" % (len(d), len(plain))
    su.t("gzip body decodes to the identity body", N, "same bytes", gz_round)

    def br_round(s):
        r = s.get("/", args=("--compressed",), headers={"Accept-Encoding": "br"})
        plain = s.get("/").body
        return r.body == plain and r.h("content-encoding") == "br", "decoded %d vs %d, ce %r" % (len(r.body), len(plain), r.h("content-encoding"))
    su.t("br body decodes to the identity body (curl --compressed)", N, "same bytes", br_round)

    def cl_ok(s):
        r = s.raw(b"GET / HTTP/1.1\r\nHost: localhost\r\nAccept-Encoding: gzip\r\nConnection: close\r\n\r\n")
        h, _, b = r.partition(b"\r\n\r\n")
        m = re.search(rb"(?i)content-length:\s*(\d+)", h)
        return bool(m) and int(m.group(1)) == len(b), "content-length %r body %d" % (m.group(1) if m else None, len(b))
    su.t("Content-Length of compressed response equals body size", N, "equal", cl_ok)

    def etag_per_enc(s):
        a = s.get("/", headers={"Accept-Encoding": "identity"}).h("etag")
        b = s.get("/", headers={"Accept-Encoding": "br"}).h("etag")
        g = s.get("/", headers={"Accept-Encoding": "gzip"}).h("etag")
        return len({a, b, g}) == 3 or all(x.startswith("W/") for x in (a, b, g)), "identity %r br %r gzip %r" % (a, b, g)
    su.t("ETag differs per content coding (or is weak)", N, "3 distinct validators", etag_per_enc)

    def inm_enc(s):
        e = s.get("/", headers={"Accept-Encoding": "br"}).h("etag")
        r = s.get("/", headers={"Accept-Encoding": "br", "If-None-Match": e})
        r2 = s.get("/", headers={"Accept-Encoding": "identity", "If-None-Match": e})
        return r.status == 304 and (r2.status == 200 or e.startswith("W/")), "br+etag %d, identity+br etag %d" % (r.status, r2.status)
    su.t("br ETag revalidates br response; not the identity one", E, "304 / 200", inm_enc)
    su.t("tiny page is not compressed or still decodes (no corrupt short bodies)", N, "valid",
         lambda s: ((lambda r: (r.status == 200 and "tiny" in r.text, "status %d ce %r" % (r.status, r.h("content-encoding"))))(s.get("/small", args=("--compressed",), headers={"Accept-Encoding": "gzip, br"}))))
    su.t("on-demand (SSR) page honours gzip", N, "gzip or identity, body decodes", lambda s: ((lambda r: (r.status == 200 and "dynamic" in r.text, "ce %r" % r.h("content-encoding")))(s.get("/ssr", args=("--compressed",), headers={"Accept-Encoding": "gzip"}))))
    su.t("already-compressed binary is not double-encoded", N, "no Content-Encoding for data.bin or round-trips",
         lambda s: ((lambda r: (r.body == s.file("public/data.bin"), "ce %r len %d" % (r.h("content-encoding"), len(r.body))))(s.get("/data.bin", args=("--compressed",), headers={"Accept-Encoding": "gzip, br"}))))

    # Range
    def range_ok(s):
        full = s.get("/data.bin")
        adv = full.h("accept-ranges")
        r = s.get("/data.bin", headers={"Range": "bytes=10-19"})
        if adv.lower() == "bytes":
            ok = r.status == 206 and r.body == full.body[10:20] and r.h("content-range") == "bytes 10-19/%d" % len(full.body)
            return ok, "advertised; status %d content-range %r len %d" % (r.status, r.h("content-range"), len(r.body))
        return r.status == 200 and r.body == full.body and r.h("content-range") == "", "not advertised; Range ignored: status %d" % r.status
    R = "RFC 9110 section 14 (Range requests; optional) and docs: servers that do not support ranges must ignore Range"
    su.t("Range bytes=10-19: 206 slice if supported, else 200 whole body", R, "consistent with Accept-Ranges", range_ok)

    def range_suffix(s):
        full = s.get("/data.bin")
        if full.h("accept-ranges").lower() != "bytes":
            return True, "ranges not supported (skipped)"
        r = s.get("/data.bin", headers={"Range": "bytes=-5"})
        r2 = s.get("/data.bin", headers={"Range": "bytes=%d-" % (len(full.body) - 3)})
        return r.status == 206 and r.body == full.body[-5:] and r2.status == 206 and r2.body == full.body[-3:], "suffix %d %d" % (r.status, r2.status)
    su.t("Range suffix and open-ended forms", R, "206 slices", range_suffix)

    def range_bad(s):
        full = s.get("/data.bin")
        if full.h("accept-ranges").lower() != "bytes":
            return True, "ranges not supported (skipped)"
        r = s.get("/data.bin", headers={"Range": "bytes=999999-"})
        return r.status == 416 and r.h("content-range") == "bytes */%d" % len(full.body), "status %d content-range %r" % (r.status, r.h("content-range"))
    su.t("Range beyond end: 416 with Content-Range */len", R, "416", range_bad)
    su.t("Range garbage ignored (200) or 416, never a 5xx / crash", R, "200/206/416",
         lambda s: ((lambda r: (r.status in (200, 206, 416), "status %d" % r.status))(s.get("/data.bin", headers={"Range": "bytes=abc-def,,-"}))))
    su.t("Range on a text page does not corrupt it", R, "status in 200/206", lambda s: (s.get("/small", headers={"Range": "bytes=0-2"}).status in (200, 206), "x"))

    # HEAD / OPTIONS
    def head_same(path):
        def f(s):
            g, h = s.get(path), s.get(path, method="HEAD")
            ok = h.status == g.status and h.body == b"" and h.h("content-type") == g.h("content-type") and h.h("content-length") == g.h("content-length") and h.h("etag") == g.h("etag")
            return ok, "GET %d len %r etag %r | HEAD %d len %r etag %r body %d" % (g.status, g.h("content-length"), g.h("etag"), h.status, h.h("content-length"), h.h("etag"), len(h.body))
        return f
    H = "RFC 9110 section 9.3.2: HEAD returns the headers GET would"
    su.t("HEAD page: same headers, no body", H, "equal headers", head_same("/small"))
    su.t("HEAD asset: same headers, no body", H, "equal headers", lambda s: head_same(assets(s)[0] or "/nope")(s))
    su.t("HEAD public file", H, "equal headers", head_same("/hello.txt"))
    su.t("HEAD 404", H, "404 empty", lambda s: ((lambda r: (r.status == 404 and r.body == b"", "status %d body %d" % (r.status, len(r.body))))(s.get("/nothing-here", method="HEAD"))))
    su.t("HEAD with Accept-Encoding: br keeps Content-Encoding", H, "br", lambda s: (s.get("/", method="HEAD", headers={"Accept-Encoding": "br"}).h("content-encoding") == "br", s.get("/", method="HEAD", headers={"Accept-Encoding": "br"}).headers))
    su.t("OPTIONS on static page: Allow header with GET and HEAD", "RFC 9110 section 9.3.7", "Allow: GET, HEAD, OPTIONS",
         lambda s: ((lambda r: (r.status in (200, 204) and "GET" in r.h("allow") and "HEAD" in r.h("allow"), "status %d allow %r" % (r.status, r.h("allow"))))(s.req("/small", method="OPTIONS"))))
    su.t("OPTIONS * (server-wide) answered, not a crash", "RFC 9110 section 9.3.7", "2xx or 4xx but a valid response",
         lambda s: ((lambda d: (re.match(rb"HTTP/1\.[01] [2345]\d\d", d) is not None, d[:60]))(s.raw(b"OPTIONS * HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"))))
    su.t("POST to a static page does not 200 with the page", "static host semantics", "404/405/200-from-page-handler but never 304/5xx",
         lambda s: ((lambda r: (r.status < 500 and r.status != 304, "status %d" % r.status))(s.req("/small", method="POST", data="x"))))
    su.t("unsupported method (PROPFIND) -> 4xx not 5xx", "RFC 9110 section 15.5.6 / 15.6.2", "405/501/404",
         lambda s: ((lambda r: (r.status in (400, 404, 405, 501), "status %d" % r.status))(s.req("/small", method="PROPFIND"))))

    # connection handling
    def keepalive(s):
        d = s.raw(b"GET /small HTTP/1.1\r\nHost: localhost\r\n\r\nGET /hello.txt HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
        n = len(re.findall(rb"HTTP/1\.1 200", d))
        return n == 2, "%d responses in %d bytes" % (n, len(d))
    su.t("keep-alive + pipelining: two requests, two responses on one connection", "RFC 9112 section 9.3", "2 responses", keepalive)
    su.t("HTTP/1.0 request answered", "RFC 9112 section 9.3", "status line HTTP/1.x 200",
         lambda s: ((lambda d: (re.match(rb"HTTP/1\.[01] 200", d) is not None, d[:50]))(s.raw(b"GET /small HTTP/1.0\r\n\r\n"))))
    su.t("Date header present", "RFC 9110 section 6.6.1", "Date header", lambda s: (s.get("/small").h("date") != "", s.get("/small").headers))
    su.t("Content-Length equals the body on identity", "RFC 9110 section 8.6", "equal",
         lambda s: ((lambda r: (r.h("content-length") == str(len(r.body)), "%r vs %d" % (r.h("content-length"), len(r.body))))(s.get("/small"))))
    su.t("public file with space in name via %20", "Astro public/ files are served as is", "SPACE", lambda s: (s.get("/a%20b.txt").text == "SPACE\n", s.get("/a%20b.txt")))
    su.t("extension-less public file", "Astro public/ files", "NOEXT", lambda s: (s.get("/noext").text == "NOEXT", s.get("/noext")))
    su.t("dotfile in public/ is served like any file (Astro copies public/ verbatim)", "Astro public/ copy", "HIDDEN or 404 (documented)", lambda s: (s.get("/.hidden").status in (200, 404), s.get("/.hidden").status))
    su.t("query string ignored when serving a static file", "static host semantics", "hello", lambda s: (s.get("/hello.txt?v=123").text == "hello world\n", s.get("/hello.txt?v=123")))
    su.t("large binary served intact (100 KB, md5)", "static host semantics", "same md5",
         lambda s: ((lambda r: (hashlib.md5(r.body).hexdigest() == hashlib.md5(s.file("public/data.bin")).hexdigest(), "len %d" % len(r.body)))(s.get("/data.bin"))))
    return [su]
