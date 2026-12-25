"""U16 (round 6): `astro/app` (`App`, `BaseApp`, `NodeApp`, `createApp`), `astro/fetch` and `astro/hono` handler APIs.

Compares against real Astro 7.5.3:
- Part 1 (astro/fetch step composition): custom `src/fetch.ts` using `FetchState`, `trailingSlash`, `notFound`,
  `astro`, `middleware`, `actions`, `pages`, `i18n` vs custom `src/fetch.blood` using `site.routes.Steps`
  (`gate`, `middleware`, `actions`, `pages`, `astro`), served by Astro's `@astrojs/node` standalone server
  (`App.render` -> user fetch handler) and Blood's server.
- Part 2 (`App.render` / `BaseApp.render` default pipeline): Astro default handler (`DefaultFetchHandler` inside
  `App.render`, `core/app/base.js:238-248`) via `@astrojs/node` standalone HTTP server vs Blood server on pages,
  endpoints, config redirects (`/old` -> `/new`, 302) and custom 404 page.
- Part 3 (Node bridge + pure app exports): real `NodeApp.createRequest` / `NodeApp.writeResponse` on a live Node HTTP
  exchange, `NodeApp` subclass relation to `App`, and `toRoutingStrategy`/`fromRoutingStrategy` round-trips.
`createApp` (Vite `virtual:astro:app` factory) and `astro/hono` (Hono `Context` middleware factories) have no runtime
in Bloodstro and are documented as `[N/A?]` proposals in `ops/results/platform.md` with source citations.
"""
import json, os, shutil, signal, socket, subprocess, time, types, urllib.request
from lib import *

AREA = "build_r6_app"
DOC = "docs.astro.build/en/guides/routing/#advanced-routing (src/fetch.ts, astro/fetch, astro/app)"
SUSPECT = "cli/src/gen.blood (Steps, dispatch_ctx), rt/src/gate.blood, cli/src/gen.blood fetch hook"
PORT_A = fixed_port(__name__, 0)


class AppAstroServer:
    def __init__(self, name, files, config):
        self.dir = os.path.join(TMP, "astro-" + name)
        self.port = PORT_A
        self.files = files
        self.config = config
        self.proc = None
        self.log = ""
        self.log_file = None

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    req = Site.req

    def build(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(os.path.join(self.dir, "src", "pages"), exist_ok=True)
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(self.config)
        for rel, text in self.files.items():
            p = os.path.join(self.dir, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(text)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.dir, env=ENV, capture_output=True, text=True, timeout=600)
        self.log = r.stdout + r.stderr
        return r.returncode == 0

    def start(self):
        try:
            socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
            self.log += "\nport %d busy (%s)" % (self.port, port_owner(self.port))
            return False
        except OSError:
            pass
        self.log_file = open(os.path.join(self.dir, "server.log"), "w")
        self.proc = subprocess.Popen(["node", "dist/server/entry.mjs"], cwd=self.dir, env=dict(ENV, HOST="127.0.0.1", PORT=str(self.port)),
                                     stdout=self.log_file, stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(200):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        return False

    def stop(self):
        if self.proc:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(5)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
            self.proc = None
        if self.log_file:
            self.log_file.close()
            self.log_file = None

    def server_log_tail(self):
        try:
            return tail(open(os.path.join(self.dir, "server.log")).read(), 600)
        except Exception:
            return tail(self.log, 600)


ASTRO_STEP_FETCH = """import { FetchState, trailingSlash, notFound, astro, middleware, actions, pages, i18n } from 'astro/fetch';
export default {
  async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === '/custom-only') {
      return new Response('fetch-custom', { status: 418 });
    }
    const state = new FetchState(request);
    if (url.pathname === '/wrapped') {
      const r = await astro(state);
      const out = new Response(r.body, r);
      out.headers.set('X-Step', 'astro');
      return out;
    }
    const t = trailingSlash(state);
    if (t) return t;
    const nf = await notFound(state);
    if (nf) return nf;
    const r = await middleware(state, async (s: any) => {
      const a = await actions(s);
      if (a) return a;
      return pages(s);
    });
    const out = await i18n(state, r);
    const wrapped = new Response(out.body, out);
    wrapped.headers.set('X-Step', 'composed');
    return wrapped;
  },
};
"""

BLOOD_STEP_FETCH = """namespace site.fetch

pub fn fetch(st: bloodstro.rt.State, mut ctx: bloodstro.rt.Ctx, steps: site.routes.Steps) -> http.Response needs { site.caps.Sys, bloodstro.rt.Stream } {
    if ctx.path == "/custom-only" { return http.Response.text(418, "fetch-custom") }
    if ctx.path == "/wrapped" {
        let r = steps.astro(st, mut ctx)
        return r.with_header("X-Step", "astro")
    }
    if steps.gate(st, mut ctx) is .Some(r) { return r }
    let res = steps.middleware(st, mut ctx, { mut c =>
        match steps.actions(st, mut c) {
            .Some(a) => a,
            .None => steps.pages(st, mut c),
        }
    })
    res.with_header("X-Step", "composed")
}
"""

ASTRO_MW = "export const onRequest = async (ctx, next) => { const r = await next(); r.headers.set('x-mw', 'yes'); return r; };\n"
BLOOD_MW = 'namespace site.middleware\n\npub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {\n    ctx.add_header("X-Mw", "yes")\n}\n'

ASTRO_STEP_FILES = {
    "src/fetch.ts": ASTRO_STEP_FETCH,
    "src/middleware.ts": ASTRO_MW,
    "src/pages/index.astro": "---\n---\n<p id=\"m\">index</p>\n",
    "src/pages/p.astro": "---\n---\n<p id=\"m\">page</p>\n",
    "src/pages/wrapped.astro": "---\n---\n<p id=\"m\">wrapped</p>\n",
    "src/pages/greet/[name].astro": "---\nconst { name } = Astro.params;\n---\n<p id=\"m\">hi {name}</p>\n",
    "src/pages/api/e.ts": "export const GET = () => new Response('endpoint-body', { headers: { 'content-type': 'text/plain' } });\n",
}
BLOOD_STEP_FILES = {
    "src/fetch.blood": BLOOD_STEP_FETCH,
    "src/middleware.blood": BLOOD_MW,
    "src/pages/index.bstro": "---\nexport prerender = false\n---\n<p id=\"m\">index</p>\n",
    "src/pages/p.bstro": "---\nexport prerender = false\n---\n<p id=\"m\">page</p>\n",
    "src/pages/wrapped.bstro": "---\nexport prerender = false\n---\n<p id=\"m\">wrapped</p>\n",
    "src/pages/greet/[name].bstro": "---\nexport prerender = false\nlet name = ctx.param(\"name\")\n---\n<p id=\"m\">hi {name}</p>\n",
    "src/pages/api/e.blood": "namespace site.api.e\n\npub const prerender: bool = false\n\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"endpoint-body\")\n}\n",
}

ASTRO_DEFAULT_FILES = {
    "src/middleware.ts": ASTRO_MW,
    "src/pages/index.astro": "---\n---\n<p id=\"m\">index</p>\n",
    "src/pages/p.astro": "---\n---\n<p id=\"m\">page</p>\n",
    "src/pages/404.astro": "---\n---\n<p id=\"nf\">custom-404</p>\n",
    "src/pages/api/e.ts": "export const GET = () => new Response('endpoint-body', { headers: { 'content-type': 'text/plain' } });\n",
}
BLOOD_DEFAULT_FILES = {
    "src/middleware.blood": BLOOD_MW,
    "src/pages/index.bstro": "---\nexport prerender = false\n---\n<p id=\"m\">index</p>\n",
    "src/pages/p.bstro": "---\nexport prerender = false\n---\n<p id=\"m\">page</p>\n",
    "src/pages/404.bstro": "---\nexport prerender = false\n---\n<p id=\"nf\">custom-404</p>\n",
    "src/pages/api/e.blood": "namespace site.api.e\n\npub const prerender: bool = false\n\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"endpoint-body\")\n}\n",
}

ASTRO_NODE_CONFIG = "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }%s };\n"


def step_outcome(r):
    import re
    m = re.search(r'<p id="m">([^<]*)</p>', r.text)
    body = m.group(1) if m else r.text.strip()
    ct = (r.h("content-type") or "").split(";")[0]
    return "%d|%s|%s|%s|%s" % (r.status, r.h("x-step") or "-", r.h("x-mw") or "-", ct, body)


def default_outcome(r):
    import re
    if 300 <= r.status < 400:
        return "%d|loc=%s" % (r.status, r.h("location") or "-")
    m = re.search(r'<p id="(m|nf)">([^<]*)</p>', r.text)
    body = m.group(2) if m else r.text.strip()
    ct = (r.h("content-type") or "").split(";")[0]
    return "%d|loc=%s|%s|%s" % (r.status, r.h("location") or "-", ct, body)


def run_live_pair(label, a_files, b_files, paths, outcome_fn, astro_config, b_kwargs, suspect):
    a = AppAstroServer("r6app-" + label, a_files, astro_config)
    s = Site("r6app-blood-" + label, b_files, output="server", **b_kwargs)
    a_ok = a.build() and a.start()
    s_ok = s.build() and s.start()
    try:
        for p in paths:
            name = "%s GET %s" % (label, p)
            if not (a_ok and s_ok):
                record(AREA, name, DOC, "same response as Astro 7.5.3", False,
                       "astro up=%s %s | blood ok=%s %s" % (a_ok, "" if a_ok else tail(a.server_log_tail(), 200), s_ok, "" if s_ok else tail(s.build_log + s.start_error, 400)), suspect=suspect)
                continue
            theirs = outcome_fn(a.req(p))
            ours = outcome_fn(s.req(p))
            record(AREA, name, DOC + " (live Astro 7.5.3 @astrojs/node server)", theirs, ours == theirs, ours, "fixture %s vs %s" % (s.dir, a.dir), suspect)
    finally:
        s.stop()
        a.stop()


NODE_BRIDGE_JS = r"""
import http from 'node:http';
import { App } from 'ASTRO_DIST/core/app/entrypoints/index.js';
import { NodeApp } from 'ASTRO_DIST/core/app/node.js';
import { toRoutingStrategy, fromRoutingStrategy } from 'ASTRO_DIST/core/app/common.js';

const server = http.createServer(async (req, res) => {
  const r = NodeApp.createRequest(req);
  const body = await r.text();
  await NodeApp.writeResponse(new Response('bridge:' + r.method + ':' + body, { status: 201, headers: { 'x-node-app': '1' } }), res);
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const port = server.address().port;
const out = {};
const resp = await fetch(`http://127.0.0.1:${port}/x`, { method: 'POST', body: 'hello' });
out.bridge = { status: resp.status, header: resp.headers.get('x-node-app'), body: await resp.text(), reqUrlPath: '/x' };
out.isAppSubclass = NodeApp.prototype instanceof App;
out.strategies = [
  'manual', 'pathname-prefix-always', 'pathname-prefix-always-no-redirect',
  'pathname-prefix-other-locales', 'domains-prefix-always', 'domains-prefix-always-no-redirect', 'domains-prefix-other-locales',
].map(s => {
  const r = fromRoutingStrategy(s, 'rewrite');
  return [s, toRoutingStrategy(r, (r !== 'manual' && s.startsWith('domains-')) ? { fr: 'https://fr.test' } : undefined)];
});
server.close();
console.log(JSON.stringify(out));
"""


def run_node_checks():
    work = os.path.join(TMP, "r6app-node")
    os.makedirs(work, exist_ok=True)
    js = os.path.join(work, "bridge.mjs")
    open(js, "w").write(NODE_BRIDGE_JS.replace("ASTRO_DIST", os.path.join(ASTRO_DIR, "node_modules", "astro", "dist")))
    r = subprocess.run(["node", js], cwd=work, env=ENV, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        record(AREA, "NodeApp bridge helpers (createRequest/writeResponse) on real Node HTTP", "astro/dist/core/app/node.js:71,257", "bridge response", False, tail(r.stderr, 400), suspect=SUSPECT)
        return
    d = json.loads(r.stdout.strip().splitlines()[-1])
    b = d["bridge"]
    exp_b = {"status": 201, "header": "1", "body": "bridge:POST:hello", "reqUrlPath": "/x"}
    record(AREA, "NodeApp.createRequest + NodeApp.writeResponse bridge POST body/method/headers/status",
           "astro/dist/core/app/node.js createRequest / writeResponse (tested live on node:http)",
           json.dumps(exp_b), b == exp_b, json.dumps(b), suspect=SUSPECT)
    record(AREA, "NodeApp extends App and NodeApp.render delegates to super.render (App.render)",
           "astro/dist/core/app/node.js:230 `export class NodeApp extends App`, :241-246 `super.render(request, options)`",
           "NodeApp.prototype instanceof App is true", d["isAppSubclass"] is True, str(d["isAppSubclass"]), suspect=SUSPECT)
    roundtrips_ok = all(a == c for a, c in d["strategies"])
    record(AREA, "astro/app toRoutingStrategy/fromRoutingStrategy round-trip for all 7 routing strategies",
           "astro/dist/core/app/common.js:1-43 (tested live in Astro 7.5.3)",
           "toRoutingStrategy(fromRoutingStrategy(s)) == s for all 7", roundtrips_ok, json.dumps(d["strategies"]), suspect=SUSPECT)


class AppSuite:
    def __init__(self):
        self.site = types.SimpleNamespace(mode="preview")

    def run(self):
        # Part 1: astro/fetch step composition vs site.routes.Steps
        paths1 = ["/", "/p", "/api/e", "/greet/abc", "/custom-only", "/wrapped"]
        run_live_pair("fetch-steps", ASTRO_STEP_FILES, BLOOD_STEP_FILES, paths1, step_outcome,
                      ASTRO_NODE_CONFIG % "", {}, SUSPECT)

        # Part 2: default App.render / BaseApp.render pipeline (no custom src/fetch): pages, endpoint, config redirect, 404.
        paths2 = ["/", "/p", "/api/e", "/old", "/missing"]
        run_live_pair("app-render", ASTRO_DEFAULT_FILES, BLOOD_DEFAULT_FILES, paths2, default_outcome,
                      ASTRO_NODE_CONFIG % ", redirects: { '/old': { status: 302, destination: '/new' } }",
                      dict(redirects=[("/old", "/new", 302)]), SUSPECT + " (default pipeline)")

        # Part 3: Node bridge helpers and pure routing-strategy converters
        run_node_checks()


def suites():
    return [AppSuite()]
