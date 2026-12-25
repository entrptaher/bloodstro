"""rt: L69 `src/fetch.blood` advanced routing composing the individual pipeline handlers (`Steps`: `pages`,
`middleware`, `actions`, `astro`) vs live Astro 7.5.3 `src/fetch.ts` composing `astro/fetch` handlers
(`pages(state)`, `middleware(state, next)`, `actions(state)`, `astro(state)`) on a @astrojs/node server."""
import os, re, shutil
from lib import *
from _twin import AstroServer

REF = "docs.astro.build/en/guides/routing/#advanced-routing (src/fetch.ts astro/fetch steps vs src/fetch.blood Steps)"

ASTRO_FETCH = """import { FetchState, astro, middleware, actions, pages } from 'astro/fetch';
export default {
  async fetch(request) {
    const url = new URL(request.url);
    const state = new FetchState(request);
    const tag = (res, label) => { const r = new Response(res.body, res); r.headers.set('X-Step', label); return r; };
    if (url.pathname === '/early') return tag(new Response('early-fetch', { status: 418 }), 'early');
    if (url.pathname === '/via-astro' || url.pathname === '/api/e' || url.pathname === '/via-astro-missing') {
      return tag(await astro(state), 'astro');
    }
    if (url.pathname.startsWith('/_actions/') || url.pathname === '/form-target') {
      const a = await actions(state);
      if (a) return tag(a, 'actions');
      return tag(await pages(state), 'actions-then-pages');
    }
    if (['/rewrite-src', '/target', '/mw-short', '/mw-page'].includes(url.pathname)) {
      const res = await middleware(state, (s) => {
        if (new URL(s.request.url).pathname === '/mw-short') return new Response('mw-custom-next', { status: 200 });
        return pages(s);
      });
      return tag(res, 'mw-pages');
    }
    return tag(await pages(state), 'pages-only');
  },
};
"""

BLOOD_FETCH = """namespace site.fetch

fn tagged(move res: http.Response, label: str) -> http.Response {
    res.with_header("X-Step", label.clone())
}

pub fn fetch(st: bloodstro.rt.State, mut ctx: bloodstro.rt.Ctx, steps: site.routes.Steps) -> http.Response needs { site.caps.Sys, bloodstro.rt.Stream } {
    if ctx.path == "/early" {
        return tagged(http.Response.text(418, "early-fetch"), "early")
    }
    if ctx.path == "/via-astro" || ctx.path == "/api/e" || ctx.path == "/via-astro-missing" {
        let r = site.routes.Steps.astro(steps, st, mut ctx)
        return tagged(r, "astro")
    }
    if ctx.path.starts_with("/_actions/") || ctx.path == "/form-target" {
        if site.routes.Steps.actions(steps, st, mut ctx) is .Some(a) {
            return tagged(a, "actions")
        }
        let p = site.routes.Steps.pages(steps, st, mut ctx)
        return tagged(p, "actions-then-pages")
    }
    if ctx.path == "/rewrite-src" || ctx.path == "/target" || ctx.path == "/mw-short" || ctx.path == "/mw-page" {
        let res = site.routes.Steps.middleware(steps, st, mut ctx, { mut c =>
            if c.path == "/mw-short" { return http.Response.text(200, "mw-custom-next") }
            site.routes.Steps.pages(steps, st, mut c)
        })
        return tagged(res, "mw-pages")
    }
    let p = site.routes.Steps.pages(steps, st, mut ctx)
    tagged(p, "pages-only")
}
"""

ASTRO_MW = "export const onRequest = async (ctx, next) => { const r = await next(); r.headers.set('X-Mw', 'yes'); return r; };\n"
BLOOD_MW = """namespace site.middleware

pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {
    ctx.add_header("X-Mw", "yes")
}
"""

ASTRO_ACT = """import { defineAction } from 'astro:actions';
export const server = {
  hi: defineAction({ handler: async () => 'hi' }),
  formHi: defineAction({ accept: 'form', handler: async (fd) => 'form:' + fd.get('a') }),
};
"""
BLOOD_ACT = """namespace site.actions

@derive(std.Json)
pub struct FormIn { pub a: str }

pub fn server(mut ctx: bloodstro.rt.Ctx, name: str) -> bloodstro.rt.ActionResult {
    match name {
        "hi" => bloodstro.rt.action_raw<str>(mut ctx, { c => .Ok("hi") }),
        "formHi" => bloodstro.rt.action<FormIn, str>(mut ctx, .Form, { c, i => .Ok("form:${i.a}") }),
        _ => bloodstro.rt.action_not_found(),
    }
}
"""

ASTRO_FILES = {
    "src/fetch.ts": ASTRO_FETCH,
    "src/middleware.ts": ASTRO_MW,
    "src/actions/index.ts": ASTRO_ACT,
    "src/pages/via-astro.astro": "---\nexport const prerender = false;\n---\n<p>via-astro-body</p>\n",
    "src/pages/mw-page.astro": "---\nexport const prerender = false;\n---\n<p>mw-page-body</p>\n",
    "src/pages/plain-page.astro": "---\nexport const prerender = false;\n---\n<p>plain-body</p>\n",
    "src/pages/target.astro": "---\nexport const prerender = false;\n---\n<p>target-body</p>\n",
    "src/pages/rewrite-src.astro": "---\nexport const prerender = false;\nreturn Astro.rewrite('/target');\n---\n",
    "src/pages/form-target.astro": "---\nimport { actions } from 'astro:actions';\nexport const prerender = false;\nconst r = Astro.getActionResult(actions.formHi);\nconst txt = !r ? 'none' : r.error ? 'error:' + r.error.code : 'ok:' + r.data;\n---\n<p>form-target-body</p><p id=\"r\">{txt}</p>\n",
    "src/pages/api/e.ts": "export const prerender = false;\nexport const GET = () => new Response('endpoint-body');\n",
}

BLOOD_FILES = {
    "src/fetch.blood": BLOOD_FETCH,
    "src/middleware.blood": BLOOD_MW,
    "src/actions.blood": BLOOD_ACT,
    "src/pages/via-astro.bstro": "---\nexport prerender = false\n---\n<p>via-astro-body</p>\n",
    "src/pages/mw-page.bstro": "---\nexport prerender = false\n---\n<p>mw-page-body</p>\n",
    "src/pages/plain-page.bstro": "---\nexport prerender = false\n---\n<p>plain-body</p>\n",
    "src/pages/target.bstro": "---\nexport prerender = false\n---\n<p>target-body</p>\n",
    "src/pages/rewrite-src.bstro": "---\nexport prerender = false\nlet _ = ctx.rewrite(\"/target\")\n---\n",
    "src/pages/form-target.bstro": "---\nexport prerender = false\nlet r = ctx.action_result<str>(\"formHi\")\nlet txt: str = match r {\n    .None => \"none\",\n    .Some(.Ok(.Some(d))) => \"ok:${d}\",\n    .Some(.Ok(.None)) => \"ok\",\n    .Some(.Err(e)) => \"error:${e.code}\",\n}\n---\n<p>form-target-body</p><p id=\"r\">{txt}</p>\n",
    "src/pages/api/e.blood": "namespace site.api.e\n\npub const prerender: bool = false\n\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"endpoint-body\")\n}\n",
}

# (title, method, path, body, headers, compare_body_exactly)
CASES = [
    ("early return before all steps", "GET", "/early", None, {}, True),
    ("steps.astro full pipeline on page", "GET", "/via-astro", None, {}, True),
    ("steps.astro full pipeline on endpoint", "GET", "/api/e", None, {}, True),
    ("steps.astro unmatched route 404", "GET", "/via-astro-missing", None, {}, False),
    ("steps.middleware wrapping custom next and pages", "GET", "/mw-page", None, {}, True),
    ("steps.middleware custom next short-circuit still runs middleware", "GET", "/mw-short", None, {}, True),
    ("bare steps.pages without middleware wrapper", "GET", "/plain-page", None, {}, True),
    ("steps.pages rewrite loop to another route", "GET", "/rewrite-src", None, {}, True),
    ("steps.actions RPC action result", "POST", "/_actions/hi", "", {"Content-Type": "application/json"}, False),
    ("steps.actions unknown action 404", "POST", "/_actions/nope", "", {"Content-Type": "application/json"}, False),
    ("steps.actions non-action POST returns None so pages renders target", "POST", "/plain-page", "", {"Content-Type": "application/json"}, True),
    ("steps.actions form action returns None so pages renders target", "POST", "/form-target?_action=formHi", "a=1", {"Content-Type": "application/x-www-form-urlencoded"}, True),
    ("steps.actions form action given JSON returns 415 status on rendered page", "POST", "/form-target?_action=formHi", '{"a":"1"}', {"Content-Type": "application/json"}, True),
]


def view(r, exact_body):
    body = re.sub(r"^<!doctype html>\s*", "", r.text.strip(), flags=re.I)
    if not exact_body:
        body = "<status %d>" % r.status if r.status != 200 else body[:120]
    return (r.status, body, r.h("x-step") or "-", r.h("x-mw") or "-")


class FetchStepsSuite:
    def __init__(self):
        self.site = Site("rt-fetch-steps", BLOOD_FILES, output="server")
        self.astro = AstroServer("rt-fetch-steps", ASTRO_FILES, fixed_port(__name__, 0))

    def run(self):
        area = "rt_fetch_steps"
        s, a = self.site, self.astro
        ab = a.build()
        au = ab and a.start()
        bb = s.build()
        bu = bb and s.start()
        try:
            for title, method, path, data, hdrs, exact in CASES:
                name = "%s (%s %s)" % (title, method, path)
                if not (au and bu):
                    record(area, name, REF, "same as Astro", False,
                           "astro build=%s up=%s %s | blood build=%s up=%s %s" % (ab, au, tail(a.log, 200), bb, bu, tail(s.build_log, 400)))
                    continue
                theirs = a.req(path, method=method, data=data, headers=hdrs, args=["-H", "Expect:"])
                ours = s.req(path, method=method, data=data, headers=hdrs, args=["-H", "Expect:"])
                tv, ov = view(theirs, exact), view(ours, exact)
                record(area, name, REF, str(tv), ov == tv,
                       str(ov), "fixture %s vs %s" % (s.dir, a.dir), "gen.blood Steps (fetch_steps)")
        finally:
            s.stop()
            a.stop()
        if not any((not r["ok"]) for r in RESULTS if r["area"] == area) and not os.environ.get("KEEP_FIXTURES"):
            shutil.rmtree(a.dir, ignore_errors=True)


def suites():
    return [FetchStepsSuite()]
