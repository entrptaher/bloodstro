"""security: a request that carries credentials is neither answered from nor stored in the route cache
(rt/src/gate.blood request_is_private). The key is host, path and query only and a hit is returned before the
middleware runs, so a credentialed visitor would otherwise receive the anonymous copy, and a credentialed response
would be served to the next anonymous visitor."""
import re
from lib import *

AREA = "security_cache_private"
DOC = "bloodstro/rt/src/gate.blood (request_is_private, State.cache_lookup, State.cache_store)"
PAGE = ("---\nexport prerender = false\nctx.cache_set(60, 0)\nlet id = \"r${ctx.request_id}\"\n---\n<p id=\"id\">{id}</p>\n")
CACHE = ("        cache: bloodstro.rt.CacheConfig { enabled: true, rules: [bloodstro.rt.CacheRule { pattern: \"/p\", max_age: 60 }] }")


def body_id(r):
    m = re.search(r'<p id="id">([^<]*)</p>', r.text)
    return m.group(1) if m else None


def line(label, r):
    return "%s %s %s" % (label, r.h("x-astro-cache") or "-", body_id(r))


class Suite:
    def __init__(self):
        self.site = Site("sec-cache-private", {"src/pages/p.bstro": PAGE}, output="server", config_extra=CACHE)

    def run(self):
        s = self.site
        built = s.build()
        started = built and s.start()
        try:
            if not started:
                record(AREA, "credentialed requests bypass the route cache", DOC, "fixture built and started", False, tail(s.build_log, 300))
                return
            a1, a2 = s.req("/p"), s.req("/p")
            c1 = s.req("/p", headers={"Cookie": "a=1"})
            a3 = s.req("/p")
            b1 = s.req("/p", headers={"Authorization": "Bearer t"})
            a4 = s.req("/p")
            first = body_id(a1)
            ok = (first is not None
                  and body_id(a2) == first and a2.h("x-astro-cache") == "HIT"
                  and body_id(c1) != first and c1.h("x-astro-cache") != "HIT"
                  and body_id(a3) == first
                  and body_id(b1) != first and b1.h("x-astro-cache") != "HIT"
                  and body_id(a4) == first)
            record(AREA, "credentialed requests bypass the route cache", DOC,
                   "anonymous MISS then HIT; a Cookie or Authorization request is rendered fresh and never replaces the anonymous entry",
                   ok, " | ".join(line(l, r) for l, r in (("anon1", a1), ("anon2", a2), ("cookie", c1), ("anon3", a3), ("auth", b1), ("anon4", a4))),
                   "fixture %s" % s.dir, "rt/src/gate.blood (request_is_private)")
        finally:
            s.stop()


def suites():
    return [Suite()]
