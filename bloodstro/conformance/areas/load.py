"""Concurrency: 200 parallel requests must all succeed with the right bodies (no cross-talk, no drops)."""
import http.client, hashlib
from concurrent.futures import ThreadPoolExecutor
from lib import *

SUSPECT = "rt/src/server.blood (shards, connection handling), pkg/http h1 server"

FILES = {
    "src/pages/index.bstro": "---\nexport prerender = true\n---\n<p>INDEX</p>\n",
    "src/pages/[slug].bstro": "---\nexport prerender = false\nlet slug = ctx.param(\"slug\")\nlet q = ctx.query_param(\"q\") ?? \"\"\n---\n<p>S:{slug}:{q}</p>\n",
    "src/pages/api/echo.blood": ("namespace site.api.echo\n\npub const prerender: bool = false\n\n"
                                 "pub fn post(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"echo:${ctx.body_text()}\")\n}\n"),
    "public/big.bin": os.urandom(300000),
}
N = 200


def hc(s, method, path, body=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=30)
    try:
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def suites():
    s = Site("load", FILES)
    su = Suite(s, "load", SUSPECT)
    L = "contract: 200 parallel requests; RFC 9112 (connections are independent)"

    def par(fn, n=N, workers=N):
        t0 = time.time()
        with ThreadPoolExecutor(workers) as ex:
            res = list(ex.map(fn, range(n)))
        return res, time.time() - t0

    def static(s):
        res, dt = par(lambda i: hc(s, "GET", "/"))
        bad = [r for r in res if r != (200, b"<p>INDEX</p>")]
        return not bad, "%d/%d ok in %.2f s; first bad %r" % (N - len(bad), N, dt, bad[:1])
    su.t("200 parallel GET of a static page", L, "all 200 with the same body", static)

    def ssr(s):
        res, dt = par(lambda i: (i, hc(s, "GET", "/p%d?q=%d" % (i, i * 7))))
        bad = [(i, r) for i, r in res if r != (200, ("<p>S:p%d:%d</p>" % (i, i * 7)).encode())]
        return not bad, "%d/%d ok in %.2f s; first bad %r" % (N - len(bad), N, dt, bad[:1])
    su.t("200 parallel on-demand renders, each response matches its own request", L, "no cross-talk", ssr)

    def post(s):
        res, dt = par(lambda i: (i, hc(s, "POST", "/api/echo", body=("body-%d-" % i) + "z" * (i * 50), headers={"Content-Type": "text/plain"})))
        bad = [(i, r) for i, r in res if r != (200, ("echo:body-%d-" % i + "z" * (i * 50)).encode())]
        return not bad, "%d/%d ok in %.2f s; first bad %r" % (N - len(bad), N, dt, str(bad[:1])[:200])
    su.t("200 parallel POST bodies (0 to 10 KB) echoed intact", L, "each echo equals its own body", post)

    def big(s):
        want = hashlib.md5(s.file("public/big.bin")).hexdigest()
        res, dt = par(lambda i: hc(s, "GET", "/big.bin"), n=50, workers=50)
        bad = [r for r in res if r[0] != 200 or hashlib.md5(r[1]).hexdigest() != want]
        return not bad, "%d/50 intact 300 KB downloads in %.2f s" % (50 - len(bad), dt)
    su.t("50 parallel 300 KB downloads are byte-identical", L, "md5 equal", big)

    def mixed(s):
        def one(i):
            k = i % 4
            if k == 0:
                return hc(s, "GET", "/") == (200, b"<p>INDEX</p>")
            if k == 1:
                return hc(s, "GET", "/m%d" % i) == (200, ("<p>S:m%d:</p>" % i).encode())
            if k == 2:
                return hc(s, "HEAD", "/")[0] == 200
            return hc(s, "GET", "/nope/zz")[0] == 404
        res, dt = par(one, n=800, workers=200)
        return all(res), "%d/800 correct in %.2f s" % (sum(res), dt)
    su.t("800 mixed requests over 200 workers (GET/HEAD/404/SSR)", L, "all correct", mixed)

    def keepalive(s):
        def worker(i):
            c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=30)
            ok = 0
            try:
                for j in range(20):
                    c.request("GET", "/k%d_%d" % (i, j))
                    r = c.getresponse()
                    b = r.read()
                    ok += (r.status == 200 and b == ("<p>S:k%d_%d:</p>" % (i, j)).encode())
            finally:
                c.close()
            return ok
        res, dt = par(worker, n=N, workers=N)
        return sum(res) == N * 20, "%d/%d keep-alive requests correct in %.2f s" % (sum(res), N * 20, dt)
    su.t("200 keep-alive connections x 20 sequential requests", L, "4000 correct responses", keepalive)

    def held(s):
        socks = []
        try:
            for _ in range(N):
                socks.append(socket.create_connection(("127.0.0.1", s.port), timeout=10))
            for i, so in enumerate(socks):
                # Host is the server's own address: the host check (allowedHosts, as Astro preview) answers 403 to "Host: x"
                so.sendall(("GET /h%d HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nConnection: close\r\n\r\n" % (i, s.port)).encode())
            ok = 0
            for i, so in enumerate(socks):
                so.settimeout(15)
                d = b""
                try:
                    while True:
                        b = so.recv(65536)
                        if not b:
                            break
                        d += b
                except OSError:
                    pass
                ok += (d.startswith(b"HTTP/1.1 200") and d.endswith(("<p>S:h%d:</p>" % i).encode()))
            return ok == N, "%d/%d of 200 simultaneously open connections answered" % (ok, N)
        finally:
            for so in socks:
                so.close()
    su.t("200 connections opened first, then all send at once", L, "200 answers", held)
    su.t("server still healthy afterwards", L, "GET / 200", lambda s: (s.get("/").status == 200, s.get("/").status))
    return [su]
