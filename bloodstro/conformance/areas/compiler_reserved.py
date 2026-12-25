"""Compiler: reserved route names (PARITY_PLAN row 138), diffed against a live Astro 7.5.3 @astrojs/node server.
Project: a catch-all `[...rest]` page (on demand), a page file `_image` (underscore files are not routes), an index, an
action and a server island. Astro answers `/_image`, `/_actions/*` (POST) and `/_server-islands/*` from the framework
before any user route; everything else, including a `/_x` path, reaches the catch-all. Bloodstro must answer the same."""
import os
from lib import *
from _twin import AstroServer

SUSPECT = "cli/src/gen.blood handle (framework routes before the router), rt/src/router.blood"
DOCS = "docs.astro.build/en/guides/routing/ (reserved framework routes) + astro 7.5.3 core/routing"

ASTRO = {
    "src/pages/[...rest].astro": "---\nexport const prerender = false\n---\n<p>CATCH {Astro.params.rest}</p>\n",
    "src/pages/_image.astro": "<p>userimage</p>\n",
    "src/pages/index.astro": "<p>idx</p>\n",
    "src/actions/index.ts": "import { defineAction } from 'astro:actions';\nexport const server = { hi: defineAction({ handler: async () => 'hi' }) };\n",
    "src/components/Card.astro": "<b>card</b>\n",
    "src/pages/island.astro": "---\nexport const prerender = false\nimport Card from '../components/Card.astro'\n---\n<Card server:defer />\n",
}
BLOOD = {
    "src/pages/[...rest].bstro": "---\nexport prerender = false\nlet r = ctx.param(\"rest\")\n---\n<p>CATCH {r}</p>\n",
    "src/pages/_image.bstro": "<p>userimage</p>\n",
    "src/pages/index.bstro": "---\nexport prerender = false\n---\n<p>idx</p>\n",
    "src/components/Card.bstro": "<b>card</b>\n",
    "src/pages/island.bstro": "---\nexport prerender = false\nimport Card from \"../components/Card.bstro\"\n---\n<Card server:defer />\n",
    "src/actions.blood": """namespace site.actions

pub fn server(mut ctx: bloodstro.rt.Ctx, name: str) -> bloodstro.rt.ActionResult {
    match name {
        "hi" => bloodstro.rt.action_raw<str>(mut ctx, { c => .Ok("hi") }),
        _ => bloodstro.rt.action_not_found(),
    }
}
""",
}

CASES = [
    ("GET /_image: the image endpoint, not the catch-all", "GET", "/_image"),
    ("GET /_image?href=/missing.png: 404 from the endpoint", "GET", "/_image?href=/missing.png"),
    ("GET /_actions/hi: no GET route, not the catch-all page", "GET", "/_actions/hi"),
    ("POST /_actions/hi: the action runs", "POST", "/_actions/hi"),
    ("POST /_actions/nope: unknown action", "POST", "/_actions/nope"),
    ("GET /_server-islands/Card without query: 400", "GET", "/_server-islands/Card"),
    ("GET /_x: an underscore path is an ordinary catch-all path", "GET", "/_x"),
    ("GET /foo: catch-all", "GET", "/foo"),
]


def view(r):
    body = r.text
    kind = "catch" if "CATCH" in body else "userimage" if "userimage" in body else "idx" if "idx" in body else ""
    return r.status, kind


class Reserved:
    def __init__(self):
        self.site = Site("creserved", BLOOD, output="server")
        self.astro = AstroServer("creserved", ASTRO, fixed_port("compiler_reserved", 0))

    def run(self):
        area = "compiler_reserved"
        ab, bb = self.astro.build(), self.site.build()
        a_up = ab and self.astro.start()
        b_up = bb and self.site.start()
        try:
            if not (a_up and b_up):
                record(area, "reserved routes: both servers start", DOCS, "astro and bloodstro up", False,
                       "astro build=%s up=%s | bloodstro build=%s up=%s: %s %s" % (ab, a_up, bb, b_up, tail(self.astro.log, 300), tail(self.site.build_log, 600)), "", SUSPECT)
                return
            for name, method, path in CASES:
                ra, rb = self.astro.req(path, method=method), self.site.req(path, method=method)
                va, vb = view(ra), view(rb)
                record(area, "reserved route: " + name, DOCS, "status %d%s as Astro" % (va[0], " (" + va[1] + ")" if va[1] else ""), va == vb,
                       "astro %s %r | bloodstro %s %r" % (va, ra.text[:60], vb, rb.text[:60]), "curl -X %s %s" % (method, path), SUSPECT)
        finally:
            self.astro.stop()
            self.site.stop()


def suites():
    return [Reserved()]
