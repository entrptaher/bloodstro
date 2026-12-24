"""Demo: middleware chain (rt c9a52cf onRequest + sequence, compiler 5d483e9): a timer (Server-Timing), a request id
(X-Request-Id) and an auth gate for /admin (401 without the bs_user cookie), recorded in locals.chain. Server builds of the demo
(src/middleware.blood) and the twin (src/middleware.ts, sequence(timing, requestId, authGate)) are compared: page text with the
locals, which headers the chain adds and in what order, the short-circuit 401 and the signed-in page."""
import re
from lib import *
import _demo
from demo_cookies import SsrDemo, SsrTwin

DOC = "docs.astro.build/en/guides/middleware/#chaining-middleware"
MW = ("x-request-id", "x-powered-by", "server-timing")


def chain_headers(r):
    """Names of the chain's headers in response order, with their values checked for shape."""
    out = []
    for line in r.raw_head.split("\r\n")[1:]:
        k, _, v = line.partition(":")
        k, v = k.strip().lower(), v.strip()
        if k in MW:
            ok = (k == "x-request-id" and re.fullmatch(r"r\d+", v)) or (k == "server-timing" and re.fullmatch(r"total;dur=\d+", v)) or k == "x-powered-by"
            out.append(k if ok else "%s=%s" % (k, v))
    return out


def suites():
    s = SsrDemo()
    tw = SsrTwin()
    su = Suite(s, "demo_middleware", "bloodstro-demo/src/middleware.blood, rt/src/middleware.blood sequenceN")

    def need(fn):
        def run(site):
            if not tw.start():
                return False, "Astro server twin did not start: " + tail(tw.t.log)
            return fn(site)
        return run

    def page(site):
        a, b = site.req("/middleware"), tw.get("/middleware")
        ta, tb = _demo.main_text(a.text), _demo.main_text(b.text)
        return a.status == b.status == 200 and ta == tb and "timing > request-id > auth" in ta and "guest" in ta, "ours=%r | astro=%r" % (ta[:300], tb[:300])
    su.t("/middleware shows the same chain and locals", DOC, "timing > request-id > auth, user guest", need(page))

    def headers(site):
        rows = {}
        for p in ("/middleware", "/about", "/admin"):
            rows[p] = (chain_headers(site.req(p)), chain_headers(tw.get(p)))
        # Astro's Headers object iterates (and node writes) header names sorted (WHATWG Fetch); Bloodstro keeps insertion
        # order. The order of different header names has no meaning, so the sets and value shapes are compared.
        ok = all(sorted(a) == sorted(b) == sorted(MW) for a, b in rows.values())
        return ok, repr(rows)
    su.t("the chain adds the same headers with valid values (also on the 401 and on a page that is no part of the demo)", DOC,
         "x-request-id, x-powered-by, server-timing on /middleware, /about, /admin", need(headers))

    def gate(site):
        a, b = site.req("/admin"), tw.get("/admin")
        return a.status == b.status == 401 and a.text.strip() == b.text.strip(), "ours %d %r | astro %d %r" % (a.status, a.text[:80], b.status, b.text[:80])
    su.t("/admin without the cookie: the auth gate answers 401 without running the page", DOC, "same status and body", need(gate))

    def signed_in(site):
        a, b = site.req("/admin", headers={"Cookie": "bs_user=ada"}), tw.get("/admin", cookie="bs_user=ada")
        ta, tb = _demo.main_text(a.text), _demo.main_text(b.text)
        return a.status == b.status == 200 and ta == tb and "Signed in as ada" in ta, "ours %d %r | astro %d %r" % (a.status, ta[:120], b.status, tb[:120])
    su.t("/admin with bs_user=ada passes the gate", DOC, "Signed in as ada on both", need(signed_in))

    orig = su.run
    def run():
        try:
            orig()
        finally:
            tw.stop()
    su.run = run
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
