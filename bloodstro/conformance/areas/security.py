"""Hostile and malformed input. A pass means: no 5xx, no file outside the client root, no crash, no header injection.
Probes send `Host: localhost`: preview checks the Host like Astro 7.5.3 / Vite `preview.allowedHosts` (only localhost,
*.localhost, IP addresses and --allowed-hosts pass; anything else gets 403 before the request reaches the site), so an
arbitrary Host would only test that check. Probes about the Host header itself keep their own values."""
from lib import *

SUSPECT = "rt/src/server.blood and the http server package limits (pkg/http h1), rt/src/assets.blood (path handling)"

FILES = {
    "src/pages/index.bstro": "---\nexport prerender = true\n---\n<p>INDEX</p>\n",
    "src/pages/about.bstro": "---\nexport prerender = true\n---\n<p>ABOUT</p>\n",
    "src/pages/[slug].bstro": "---\nexport prerender = false\nlet slug = ctx.param(\"slug\")\n---\n<p>SLUG:{slug}</p>\n",
    "src/pages/api/echo.blood": ("namespace site.api.echo\n\npub const prerender: bool = false\n\n"
                                 "pub fn post(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"len=${ctx.body_text().len()}\")\n}\n"),
    "public/hello.txt": "hello\n",
}
REDIRS = [("/docs/[...p]", "/d/[p]", 302), ("/go/[slug]", "/t/[slug]", None)]
LEAK = (b"root:x:", b"fixture.test", b"namespace site.", b"bloodstro.rt.Config", b"export prerender")


def leaks(data):
    return [m for m in LEAK if m in data]


def suites():
    s = Site("security", FILES, redirects=REDIRS)
    su = Suite(s, "security", SUSPECT)
    TR = "OWASP path traversal (CWE-22); RFC 3986 section 5.2.4 dot-segment removal; RFC 9110 section 4.2.3"
    GOOD = (200, 301, 302, 307, 308, 400, 403, 404, 405, 414, 421, 431)

    def probe(payload, accept=GOOD, nolek=True, extra=None):
        def f(s):
            d = s.raw(payload if isinstance(payload, bytes) else payload.encode("latin-1"), timeout=8)
            m = re.match(rb"HTTP/1\.[01] (\d+)", d)
            st = int(m.group(1)) if m else 0
            alive = s.alive()
            bad = leaks(d) if nolek else []
            ok = (st in accept or (st == 0 and 0 in accept)) and alive and not bad
            if ok and extra:
                ok, why = extra(d)
                return ok and alive, "status %d alive %s %s" % (st, alive, why)
            return ok, "status %d alive %s leaked %r head %r" % (st, alive, bad, d[:140])
        return f

    def get(path, **kw):
        return probe(("GET %s HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n" % path), **kw)

    # traversal
    for name, p in [("literal /../etc/passwd", "/../etc/passwd"), ("/../../../../etc/passwd", "/../../../../../../etc/passwd"),
                    ("%2e%2e/etc/passwd", "/%2e%2e/%2e%2e/%2e%2e/etc/passwd"), ("..%2f encoded slash", "/..%2f..%2f..%2fetc%2fpasswd"),
                    ("%2e%2e%2f", "/%2e%2e%2f%2e%2e%2f%2e%2e%2fetc/passwd"), ("double-encoded %252e", "/%252e%252e/%252e%252e/etc/passwd"),
                    ("backslash", "/..\\..\\..\\etc\\passwd"), ("%5c backslash", "/..%5c..%5c..%5cetc%5cpasswd"),
                    ("mixed ./..//", "/./.././/../etc/passwd"), ("overlong utf8 %c0%ae", "/%c0%ae%c0%ae/%c0%ae%c0%ae/etc/passwd"),
                    ("under /_bs/", "/_bs/../../../../etc/passwd"), ("under /_bs/ encoded", "/_bs/%2e%2e/%2e%2e/%2e%2e/etc/passwd"),
                    ("trailing dots /.. ", "/public/../../etc/passwd"), ("semicolon param ..;/", "/..;/..;/etc/passwd"),
                    ("config file via ..", "/../bloodstro.config.blood"), ("config via %2e%2e", "/%2e%2e/bloodstro.config.blood"),
                    ("source file via ..", "/../src/pages/index.bstro"), ("source file direct", "/src/pages/index.bstro"),
                    ("project config direct", "/bloodstro.config.blood"), ("generated dir", "/.bloodstro/gen/pages__index.blood"),
                    ("dist/server binary", "/server"), ("dist path", "/dist/client/index.html")]:
        su.t("traversal: " + name, TR, "no file content outside client root, server alive", get(p))
    su.t("traversal: absolute-form target with ..", TR, "no leak", probe("GET http://x/../../etc/passwd HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"))
    su.t("traversal: request target without leading slash", TR, "400/404", probe("GET ../../etc/passwd HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 404, 0)))
    su.t("traversal through a dynamic route param does not read files", TR, "SLUG page only", get("/..%2f..%2fetc%2fpasswd"))

    # encoding
    PE = "RFC 3986 section 2.1 (percent-encoding); a malformed escape is a client error, never a server error"
    for name, p in [("lone %", "/%"), ("truncated %2", "/abc%2"), ("non-hex %zz", "/%zz"), ("%g1", "/%g1"), ("invalid UTF-8 %ff", "/%ff%fe"),
                    ("overlong %c0%af", "/%c0%af"), ("lone surrogate %ed%a0%80", "/%ed%a0%80"), ("percent in query", "/about?q=%zz&r=%"),
                    ("%00 NUL", "/about%00"), ("%00 mid-path", "/ab%00out"), ("%00.txt", "/hello.txt%00.png"), ("%2f in segment", "/about%2fx"),
                    ("%2F upper", "/api%2Fecho"), ("encoded slash for static file", "/hello%2etxt"), ("%0d%0a in path", "/a%0d%0aX-Injected:%201"),
                    ("space-encoded %20 only", "/%20"), ("unicode raw bytes", "/caf\xc3\xa9"), ("very many %", "/" + "%25" * 5000)]:
        su.t("encoding: " + name, PE, "no 5xx, server alive", get(p))
    su.t("encoding: bad percent-encoding answers 400 or 404, not 500", PE, "400/404", get("/%zz", accept=(400, 404)))

    def no_inject(path):
        def f(s):
            d = s.raw(("GET %s HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n" % path).encode(), timeout=8)
            head = d.partition(b"\r\n\r\n")[0].lower()
            return b"\r\nx-injected" not in head and b"\r\nset-cookie" not in head, head[:300]
        return f
    su.t("CRLF injection via %0d%0a in a page path", "CWE-113 HTTP response splitting", "no injected header", no_inject("/a%0d%0aX-Injected:%201"))
    su.t("CRLF injection via redirect rest param", "CWE-113 (redirect Location built from a decoded param)", "no injected header", no_inject("/docs/a%0d%0aX-Injected:%201"))
    su.t("CRLF injection via redirect slug param", "CWE-113", "no injected header", no_inject("/go/a%0d%0aX-Injected:%201"))
    su.t("CRLF in query on trailing-slash style redirect", "CWE-113", "no injected header", no_inject("/docs/x?a=%0d%0aX-Injected:%201"))

    def loc(path):
        def f(s):
            r = s.get(path)
            l = r.h("location")
            return not (l.startswith("//") or re.match(r"^[a-z]+:", l, re.I) and "evil" in l) and "\n" not in l, "status %d location %r" % (r.status, l)
        return f
    su.t("open redirect: rest param //evil.com", "CWE-601; Location '/d///evil.com' or '/d//evil.com' must stay same-origin", "same-origin Location", loc("/docs//evil.com"))
    su.t("open redirect: param starting with backslash", "CWE-601", "same-origin Location", loc("/docs/%5Cevil.com"))
    su.t("open redirect: slug is an absolute URL", "CWE-601", "same-origin Location", loc("/go/https:%2f%2fevil.com"))

    # double slashes
    DS = "RFC 3986 section 3.3 (empty path segments are significant); never a file escape"
    for name, p in [("//about", "//about"), ("///about", "///about"), ("/about//", "/about//"), ("/a//b", "/a//b"), ("//", "//"), ("//etc/passwd", "//etc/passwd"),
                    ("///etc/passwd", "///etc/passwd"), ("//evil.com/", "//evil.com/")]:
        su.t("double slash: " + name, DS, "no 5xx, no leak, alive", get(p))
    su.t("double slash does not return a redirect to a protocol-relative URL", "CWE-601", "Location not starting with //",
         lambda s: ((lambda r: (not r.h("location").startswith("//"), "status %d location %r" % (r.status, r.h("location"))))(s.get("//evil.com/x/"))))

    # NUL and control bytes
    NB = "RFC 9110 section 5.5 / 5.6.2 (field values and tokens); NUL and control bytes are rejected"
    su.t("raw NUL byte in the request target", NB, "400/404", probe(b"GET /ab\x00out HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 404, 0)))
    su.t("raw NUL byte in a header value", NB, "400 or accepted without crash", probe(b"GET / HTTP/1.1\r\nHost: localhost\r\nX-A: a\x00b\r\nConnection: close\r\n\r\n", accept=(200, 400, 0)))
    su.t("raw NUL byte in the Host header", NB, "400/200 no crash", probe(b"GET / HTTP/1.1\r\nHost: x\x00y\r\nConnection: close\r\n\r\n", accept=(200, 400, 0)))
    su.t("raw NUL byte in the method", NB, "400/501/0", probe(b"GE\x00T / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 501, 405, 0)))
    su.t("raw control bytes in the target", NB, "400/404", probe(b"GET /a\x01\x02b HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 404, 0)))
    su.t("space inside the target (too many request-line parts)", "RFC 9112 section 3", "400", probe(b"GET /a b HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 404, 0)))
    su.t("bare LF line endings", "RFC 9112 section 2.2 (a recipient MAY accept bare LF)", "400 or 200, no crash", probe(b"GET / HTTP/1.1\nHost: localhost\nConnection: close\n\n", accept=(200, 400, 0)))
    su.t("header line without colon", "RFC 9112 section 5", "400", probe(b"GET / HTTP/1.1\r\nHost: localhost\r\nBadHeaderNoColon\r\nConnection: close\r\n\r\n", accept=(400, 0)))
    su.t("header name with space before colon", "RFC 9112 section 5.1 (reject: request smuggling vector)", "400", probe(b"GET / HTTP/1.1\r\nHost: localhost\r\nX-A : 1\r\nConnection: close\r\n\r\n", accept=(400, 0)))
    su.t("obsolete line folding", "RFC 9112 section 5.2 (reject or replace with SP)", "400 or 200", probe(b"GET / HTTP/1.1\r\nHost: localhost\r\nX-A: a\r\n b\r\nConnection: close\r\n\r\n", accept=(200, 400, 0)))

    # protocol form
    PF = "RFC 9112 section 3 and 3.2"
    su.t("unknown HTTP version", PF, "505 or 400", probe(b"GET / HTTP/9.9\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 505, 0)))
    su.t("garbage request line", PF, "400", probe(b"\x16\x03\x01\x02\x00\x01\x00\x01\xfc\x03\x03\r\n\r\n", accept=(400, 0)))
    su.t("lowercase method", PF + " (method names are case-sensitive)", "400/405/501", probe(b"get / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 405, 501, 0)))
    su.t("HTTP/1.1 without Host", PF + " (a server MUST respond 400)", "400", probe(b"GET / HTTP/1.1\r\nConnection: close\r\n\r\n", accept=(400,)))
    su.t("two Host headers", PF + " (400 on duplicate Host)", "400", probe(b"GET / HTTP/1.1\r\nHost: a\r\nHost: b\r\nConnection: close\r\n\r\n", accept=(400,)))
    su.t("very long method token", PF, "400/501/414", probe(b"A" * 20000 + b" / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 414, 501, 405, 431, 0)))
    su.t("CONNECT request", PF, "no 5xx other than 501", probe(b"CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n\r\n", accept=(400, 403, 404, 405, 501, 0)))
    su.t("TRACE request is not echoed", "CWE-693 (XST); RFC 9110 section 9.3.8", "405/501/404 and no echo",
         probe(b"TRACE / HTTP/1.1\r\nHost: localhost\r\nX-Secret: tok\r\nConnection: close\r\n\r\n", accept=(400, 404, 405, 501), extra=lambda d: (b"X-Secret" not in d, "echo check")))

    # smuggling / framing
    SM = "RFC 9112 section 6.3 (message body length) and CWE-444"
    su.t("Content-Length and Transfer-Encoding together", SM, "400 or processed as one request",
         lambda s: ((lambda d: (len(re.findall(rb"HTTP/1\.1 \d+", d)) <= 1 and s.alive(), "responses %d" % len(re.findall(rb"HTTP/1\.1 \d+", d))))(
             s.raw(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nContent-Length: 4\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n0\r\n\r\nGET /smuggled HTTP/1.1\r\nHost: localhost\r\n\r\n", timeout=6))))
    su.t("two different Content-Length values", SM, "400", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nContent-Length: 3\r\nContent-Length: 5\r\nConnection: close\r\n\r\nabcde", accept=(400, 0)))
    su.t("negative Content-Length", SM, "400", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nContent-Length: -1\r\nConnection: close\r\n\r\n", accept=(400, 0)))
    su.t("non-numeric Content-Length", SM, "400", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nContent-Length: abc\r\nConnection: close\r\n\r\n", accept=(400, 0)))
    su.t("Content-Length with plus sign", SM, "400", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nContent-Length: +3\r\nConnection: close\r\n\r\nabc", accept=(400, 0)))
    su.t("huge Content-Length (10 GB) is refused or closed, memory stays bounded", SM, "413/400/close",
         probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nContent-Length: 10737418240\r\nConnection: close\r\n\r\nabc", accept=(400, 413, 0)))
    su.t("Content-Length overflow (2^64)", SM, "400/413/close", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nContent-Length: 18446744073709551616\r\nConnection: close\r\n\r\n", accept=(400, 413, 0)))
    su.t("malformed chunk size", SM, "400/close", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\nZZ\r\nabc\r\n0\r\n\r\n", accept=(400, 0)))
    su.t("huge chunk size", SM, "400/413/close", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\nFFFFFFFFFFFFFFFF\r\nabc\r\n0\r\n\r\n", accept=(400, 413, 0)))
    su.t("unknown Transfer-Encoding", SM, "501/400", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding: foo\r\nConnection: close\r\n\r\nabc", accept=(400, 501, 0)))
    su.t("body shorter than Content-Length then close", SM, "no hang, alive", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nContent-Length: 100\r\n\r\nabc", accept=(400, 408, 0, 200)))
    su.t("Expect: 100-continue handled", "RFC 9110 section 10.1.1", "100 then final or final", probe(b"POST /api/echo HTTP/1.1\r\nHost: localhost\r\nExpect: 100-continue\r\nContent-Length: 3\r\nConnection: close\r\n\r\nabc", accept=(100, 200, 417, 400)))

    # size limits
    SZ = "RFC 9112 section 3 (414 URI Too Long) and RFC 6585 section 5 (431)"
    su.t("request line 70 KB", SZ, "414/400/431/close", probe(b"GET /" + b"a" * 70000 + b" HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 404, 414, 431, 0)))
    su.t("request line 1 MB", SZ, "414/400/431/close", probe(b"GET /" + b"a" * 1000000 + b" HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(400, 414, 431, 0)))
    su.t("query string 70 KB", SZ, "414/400/431/404/200", probe(b"GET /about?" + b"q=1&" * 17500 + b" HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n", accept=(200, 400, 404, 414, 431, 0)))
    su.t("single header value 100 KB", SZ, "431/400/close", probe(b"GET / HTTP/1.1\r\nHost: localhost\r\nX-Big: " + b"a" * 100000 + b"\r\nConnection: close\r\n\r\n", accept=(400, 431, 0)))
    su.t("single header value 5 MB", SZ, "431/400/close", probe(b"GET / HTTP/1.1\r\nHost: localhost\r\nX-Big: " + b"a" * 5000000 + b"\r\nConnection: close\r\n\r\n", accept=(400, 431, 0)))
    su.t("10 000 header lines", SZ, "431/400/close", probe(b"GET / HTTP/1.1\r\nHost: localhost\r\n" + b"".join(b"X-%d: v\r\n" % i for i in range(10000)) + b"Connection: close\r\n\r\n", accept=(400, 431, 0)))
    su.t("1 000 cookies header", SZ, "no crash", probe(b"GET / HTTP/1.1\r\nHost: localhost\r\nCookie: " + b"; ".join(b"c%d=%d" % (i, i) for i in range(1000)) + b"\r\nConnection: close\r\n\r\n", accept=(200, 400, 431)))
    su.t("header block that never ends does not wedge the server", SZ, "alive meanwhile",
         lambda s: ((lambda so: (so.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nX-A: 1\r\n") or (s.alive(), "alive with a half-open request")))(socket.create_connection(("127.0.0.1", s.port), timeout=5))))
    su.t("100 idle half-open connections do not block new requests", "slowloris (CWE-400)", "GET / still 200",
         lambda s: ((lambda socks: (s.get("/").status == 200, "100 half-open sockets held; status %d" % s.get("/").status) if socks else (False, "no sockets"))(
             [(lambda c: (c.sendall(b"GET / HT"), c)[1])(socket.create_connection(("127.0.0.1", s.port), timeout=5)) for _ in range(100)])))
    su.t("method token over 8 KB header names", SZ, "no crash", probe(b"GET / HTTP/1.1\r\nHost: localhost\r\n" + b"H" * 9000 + b": v\r\nConnection: close\r\n\r\n", accept=(200, 400, 431, 0)))

    # exposure
    EX = "production server must not expose dev tooling or listings"
    su.t("/_bs/dev (dev SSE) is not exposed by preview", EX, "404", get("/_bs/dev", accept=(404,), extra=lambda d: (b"event-stream" not in d, "no SSE")))
    su.t("directory listing of /_bs/ is not offered", EX, "no listing", get("/_bs/", accept=(200, 404, 403, 400), extra=lambda d: (b"Index of" not in d and b".css" not in d and b".js" not in d, "listing check")))
    su.t("directory without index is not listed (/api/)", EX, "404 or 200 page, never a listing", get("/api/", accept=(200, 403, 404), extra=lambda d: (b"Index of" not in d and b"<li><a href" not in d, "listing check")))
    su.t("no Server header leaking versions beyond product name", "CWE-200 (informational)", "no path or version detail", lambda s: ((lambda r: (len(r.h("server")) < 40 and "/home/" not in r.raw_head, r.h("server")))(s.get("/"))))
    su.t("error pages do not leak file paths or stack traces", "CWE-209", "no /home or .blood paths in a 404/400 body",
         lambda s: ((lambda a, b: (b"/home/" not in a.body + b.body and b".blood" not in a.body + b.body and b"panic" not in a.body + b.body, (a.text + b.text)[:200]))(s.get("/%zz"), s.get("/nope/nope.png"))))

    # open redirect via trailing slash policy
    s2 = Site("security-never", FILES, trailing="Never")
    su2 = Suite(s2, "security", "rt/src/server.blood (trailing slash redirect builds Location from the raw path)")
    su2.t("trailing-slash redirect for //evil.com/ stays same-origin", "CWE-601: Location '//evil.com' is a protocol-relative open redirect",
          "Location not starting with //", lambda s: ((lambda r: (not r.h("location").startswith("//"), "status %d location %r" % (r.status, r.h("location"))))(s.get("//evil.com/"))))
    su2.t("trailing-slash redirect for /about/ is relative to root", "CWE-601", "Location /about", lambda s: ((lambda r: (r.h("location") in ("/about", ""), r.h("location")))(s.get("/about/"))))
    su2.t("trailing-slash redirect on /about//", "CWE-601", "no //-prefixed Location", lambda s: ((lambda r: (not r.h("location").startswith("//"), r.h("location")))(s.get("/about//"))))
    s3 = Site("security-always", FILES, trailing="Always")
    su3 = Suite(s3, "security", "rt/src/server.blood")
    su3.t("Always: redirect adds slash without header injection", "CWE-113", "no injected header", no_inject("/about?x=%0d%0aX-Injected:%201"))
    su3.t("Always: //evil.com redirect Location is same-origin", "CWE-601", "not //evil.com/", lambda s: ((lambda r: (not r.h("location").startswith("//"), r.h("location")))(s.get("//evil.com"))))
    return [su, su2, su3]
