"""rt: the /_server-islands/<Name> endpoint (rt/src/server_islands.blood). Docs: docs.astro.build/en/guides/server-islands.
Astro's own output needs an adapter and encrypts props with its own key, so the endpoint contract is checked directly:
sealed props, rejection of tampered or foreign tokens, the POST transport Astro uses for long props, base paths and a
fresh start of several worker processes without BLOODSTRO_KEY (all workers must share one key)."""
import json, os, re
from lib import *

DOC = "docs.astro.build/en/guides/server-islands/"
SUSPECT = "rt/src/server_islands.blood, rt/src/gate.blood load_key/prepare_key_file, rt/src/supervisor.blood"

CARD = """---
struct Props { title: str, n: u64 }
let { title, n } = props
---
<div class="card">{title}|{n}|{title.len()}</div>
"""
LONG = "x" * 2500
PAGE = """---
import Card from "../components/Card.bstro"
let long: str = "%s"
---
<html><body><h1>page</h1>
<Card server:defer title="short <b>" n={1}><p slot="fallback">fb1</p></Card>
<Card server:defer title={long} n={2}><p slot="fallback">fb2</p></Card>
</body></html>
""" % LONG
FILES = {"src/components/Card.bstro": CARD, "src/pages/index.bstro": PAGE}


def calls(html):
    """[(url, token or None)] for each island script, in page order."""
    out = []
    for m in re.finditer(r'__bsSI\(document\.currentScript,("(?:[^"\\]|\\.)*")(?:,("(?:[^"\\]|\\.)*"))?\)', html):
        out.append((json.loads(m.group(1)), json.loads(m.group(2)) if m.group(2) else None))
    return out


def fetch(s, call):
    url, token = call
    if token is None:
        return s.get(url)
    return s.req(url, method="POST", headers={"Content-Type": "application/json"}, data=json.dumps({"p": token}))


def suite_for(base):
    name = "rt-srvisl" + ("-base" if base else "")
    s = Site(name, FILES, output="server", base=base)
    su = Suite(s, "rt_server_islands", SUSPECT)
    tag = "[base %s] " % base if base else ""

    def shape(s):
        h = s.get(base + "/").text
        c = calls(h)
        ok = (len(c) == 2 and c[0][1] is None and c[0][0].startswith(base + "/_server-islands/Card?p=")
              and c[1][1] is not None and c[1][0] == base + "/_server-islands/Card" and LONG not in h and "fb2" in h)
        return ok, "calls %r" % [(u[:60], (t or "")[:20]) for u, t in c]
    su.t(tag + "short props travel in ?p=, long props (URL over 2000 chars) in a POST body; props are not in the page",
         DOC + " (Astro switches to POST for long props)", "GET for island 1, POST for island 2", shape)

    def render(s):
        c = calls(s.get(base + "/").text)
        a, b = fetch(s, c[0]), fetch(s, c[1])
        ok = (a.status == 200 and '<div class="card">short &lt;b&gt;|1|9</div>' in a.text
              and b.status == 200 and '<div class="card">%s|2|2500</div>' % LONG in b.text)
        return ok, "a=%d %r b=%d %r" % (a.status, a.text[:80], b.status, b.text[:60])
    su.t(tag + "GET and POST transports both render the component with the sealed props", DOC, "card HTML for both", render)

    def tamper(s):
        c = calls(s.get(base + "/").text)
        url, _ = c[0]
        tok = url.split("?p=", 1)[1]
        flipped = tok[:-3] + ("A" if tok[-3] != "A" else "B") + tok[-2:]
        bad = [
            s.get(url.split("?p=")[0] + "?p=" + flipped),
            s.get(url.split("?p=")[0]),
            s.get(url.replace("/Card?", "/Other?")),
            s.req(c[1][0], method="POST", headers={"Content-Type": "application/json"}, data=json.dumps({"p": c[1][1][:-2] + "zz"})),
            s.req(c[1][0], method="POST", headers={"Content-Type": "application/json"}, data="not json"),
            s.req(url, method="PUT"),
        ]
        return all(r.status == 400 for r in bad), "statuses %r" % [r.status for r in bad]
    su.t(tag + "tampered token, missing token, token for another component, bad POST body or method answer 400",
         DOC + " (props are encrypted)", "400 x6", tamper)

    if not base:
        def workers(s):
            # Site.start runs `bloodstro preview`, which starts several workers; the fixture has no BLOODSTRO_KEY and
            # no .bs-key before the first start. Each request may hit any worker: all must open every token.
            st = []
            for _ in range(6):
                c = calls(s.get("/").text)
                for call in c:
                    st.append(fetch(s, call).status)
            return all(x == 200 for x in st), "statuses %r" % st
        su.t("fresh start with several workers and no BLOODSTRO_KEY: every worker opens every token (one key file)",
             "@astrojs/node runs one key per deployment (ASTRO_KEY)", "24 x 200", workers)
    return su


def suites():
    return [suite_for(""), suite_for("/docs")]
