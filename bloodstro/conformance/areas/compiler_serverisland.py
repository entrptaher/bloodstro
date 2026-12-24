"""Compiler: server islands (`<C server:defer>`). Docs: docs.astro.build/en/guides/server-islands. The page ships the
fallback and a script that fetches `/_server-islands/<Name>?p=<sealed props>`; the endpoint renders the component with the
props from the sealed token only. Astro's own output needs an adapter, so the contract is checked directly."""
import re
from lib import *
import _cmp

SUSPECT = "cli/src/codegen.blood gen_server_defer, gen.blood render_server_island, rt/src/server_islands.blood"

CARD = """---
struct Props { title: str, n: u64, on: bool }
let { title, n, on } = props
---
<div class="card">{title}-{n}-{on}</div>
"""
PAGE = """---
import Card from "../components/Card.bstro"
---
<html><body><h1>page</h1>
<Card server:defer title="Secret <&> Title" n={5} on><p slot="fallback" id="fb">loading</p></Card>
<Card server:defer title="Two" n={6} on={false}><span slot="fallback">wait</span></Card>
</body></html>
"""
FILES = {"src/components/Card.bstro": CARD, "src/pages/index.bstro": PAGE}
STATIC_FILES = {"src/components/Card.bstro": CARD, "src/pages/index.bstro": PAGE}


def island_urls(html):
    return re.findall(r'__bsSI\(document\.currentScript,"([^"]+)"\)', html)


def suites():
    site = Site("csrvisl", FILES, output="server")
    su = Suite(site, "compiler_serverisland", SUSPECT)

    def page(s):
        h = s.get("/").text
        urls = island_urls(h)
        ok = (len(urls) == 2 and 'id="fb"' in h and ">loading<" in h and ">wait<" in h
              and "server-island-start" in h and "Secret" not in h and h.count("window.__bsSI=") == 1
              and all(u.startswith("/_server-islands/Card?p=") for u in urls))
        return ok, "urls=%s helper-count=%d" % (urls, h.count("window.__bsSI="))
    su.t("page has the fallback, one helper script and a sealed URL per island; props are not in the HTML",
         "docs.astro.build/en/guides/server-islands#server-island-fallback-content", "2 sealed URLs, fallbacks present, props hidden", page)

    def render(s):
        urls = island_urls(s.get("/").text)
        a = s.get(urls[0])
        b = s.get(urls[1])
        ok = (a.status == 200 and '<div class="card">Secret &lt;&amp;&gt; Title-5-true</div>' in a.text
              and b.status == 200 and '<div class="card">Two-6-false</div>' in b.text)
        return ok, "a=%d %r | b=%d %r" % (a.status, a.text[:120], b.status, b.text[:80])
    su.t("the endpoint renders the component with the props sealed in the token", "server islands: the island is rendered by its own request",
         "HTML of Card with its own props, escaped", render)

    def headers(s):
        r = s.get(island_urls(s.get("/").text)[0])
        h = {k.lower(): v for k, v in r.headers.items()}
        return "no-store" in h.get("cache-control", "") and "noindex" in h.get("x-robots-tag", ""), str(h)[:200]
    su.t("island responses are never cached or indexed", "docs.astro.build/en/guides/server-islands#caching", "Cache-Control no-store, X-Robots-Tag noindex", headers)

    def tamper(s):
        u = island_urls(s.get("/").text)[0]
        bad = u[:-4] + ("AAAA" if not u.endswith("AAAA") else "BBBB")
        r1 = s.get(bad)
        r2 = s.get("/_server-islands/Card")
        r3 = s.get(u.replace("/Card?", "/Nope?"))
        r4 = s.get(u.replace("/Card?", "/Card2?"))
        return all(r.status == 400 for r in (r1, r2, r3, r4)), "tampered=%d missing=%d other-name=%d unknown-name=%d" % (r1.status, r2.status, r3.status, r4.status)
    su.t("a tampered, missing or reused token is rejected (props cannot be chosen by the client)", "props are encrypted: the client cannot render a component with other props",
         "400 for a changed token, no token, a token for another name", tamper)

    # static output cannot hold a server island
    st = Site("csrvisl-static", STATIC_FILES, output="static")
    out = _cmp.pin_ports([su])
    st.port = su.site.port
    return out + [_StaticFail(st)]


class _StaticFail:
    """The build of a static site with a server island must fail with a clear message."""
    def __init__(self, site):
        self.site = site

    def run(self):
        built = self.site.build()
        log = self.site.build_log
        ok = (not built) and "server:defer" in log and "on demand" in log
        record("compiler_serverisland", "static output with server:defer fails the build with a clear error",
               "docs.astro.build/en/guides/server-islands: server islands need an adapter / on-demand rendering",
               "build fails and the message names server:defer and on-demand rendering", ok,
               "built=%s log=%s" % (built, tail(log, 300)), "", SUSPECT)
