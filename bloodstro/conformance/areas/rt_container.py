"""rt: render_to_string (Astro Container API renderToString): a component rendered by an endpoint through
bloodstro.rt.render_to_string gives the same HTML as the same component with the same props and slot inside a page."""
import os, re
from lib import *

# with rt/patches/08-codegen-stream.py applied, compiled components need bloodstro.rt.Stream like every page
_CG = os.path.join(os.environ.get("BLOODSTRO_HOME", os.path.join(HERE, "..")), "cli", "src", "codegen.blood")
STREAM = ", bloodstro.rt.Stream" if os.path.exists(_CG) and "head_here_streamed" in open(_CG).read() else ""

DOC = "docs.astro.build/en/reference/container-reference/#rendertostring"

CARD = """---
struct Props { title: str, n: u64 }
let { title, n } = props
---
<article class="card"><h2>{title}</h2><p>{n * 2}</p><slot /></article>
<style>.card { color: red; }</style>
"""
PAGE = """---
import Card from "../components/Card.bstro"
export prerender = false
---
<html><head><title>p</title></head><body><div id="start"></div><Card title="Hi <b>" n={3}><em>slot</em></Card><div id="end"></div></body></html>
"""
EP = """namespace site.api.card

pub const prerender: bool = false

pub fn get(mut ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process%s } {
    let c = bloodstro.rt.container_ctx()
    let slots = bloodstro.rt.Slots.new()
    slots.put("default", "<em>slot</em>")
    let html: str = try {
        bloodstro.rt.render_to_string(mut c, { out, cx =>
            site.c.components__Card.render(mut out, mut cx, site.c.components__Card.Props { title: "Hi <b>", n: 3 }, slots)?
        })?
    } catch { _ => "render failed" }
    http.Response { status: 200, content_type: "text/html; charset=utf-8", headers: "", body: .Text(html) }
}
""".replace("%s", STREAM)


def suites():
    s = Site("rt-container", {"src/components/Card.bstro": CARD, "src/pages/p.bstro": PAGE, "src/pages/api/card.blood": EP}, output="server")
    su = Suite(s, "rt_container", "rt/src/container.blood")

    def same(s):
        page = s.get("/p").text
        m = re.search(r'<div id="start"></div>(.*)<div id="end"></div>', page, re.S)
        frag = m.group(1).strip() if m else None
        r = s.get("/api/card")
        return frag is not None and r.status == 200 and r.text.strip() == frag, "page %r | container %r" % (frag, r.text[:200])
    su.t("render_to_string(Card, props, slot) equals Card rendered in a page", DOC, "identical HTML (scoped class, escaped prop, slot)", same)

    def escaped(s):
        t = s.get("/api/card").text
        return "Hi &lt;b&gt;</h2>" in t and ">6</p>" in t and "<em>slot</em>" in t, t[:200]
    su.t("render_to_string escapes props and renders the slot", DOC, "Hi &lt;b&gt;, 6, <em>slot</em>", escaped)
    return [su]
