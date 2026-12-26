"""rt: Astro 7 advanced routing (src/fetch.ts -> src/fetch.blood): a user fetch handler wraps the whole pipeline
(`astro(state)`), adds a header to every response and answers one path itself; diffed against a live Astro 7.5.3 node
server. The separate step handlers (`middleware(state, next)`, `pages(state)`, ...) are not offered (GAPS.md)."""
import os, re, shutil, socket, subprocess, signal, time
from lib import *

DOC = "docs.astro.build/en/guides/routing/#advanced-routing (astro/fetch)"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))

ASTRO_FETCH = """import { FetchState, astro } from 'astro/fetch';
export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname === '/hook-only') return new Response('answered by fetch', { status: 418 });
    const state = new FetchState(request);
    const res = await astro(state);
    const out = new Response(res.body, res);
    out.headers.set('X-Fetch-Hook', 'wrapped ' + res.status);
    return out;
  },
};
"""
BLOOD_FETCH = """namespace site.fetch

pub fn fetch(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {
    if ctx.path == "/hook-only" { return http.Response.text(418, "answered by fetch") }
    let res = next(mut ctx)
    let st = res.status
    res.with_header("X-Fetch-Hook", "wrapped $st")
}
"""
ASTRO_MW = """export const onRequest = async (ctx, next) => { const r = await next(); r.headers.set('X-Mw', 'yes'); return r; };
"""
BLOOD_MW = """namespace site.middleware

pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {
    ctx.add_header("X-Mw", "yes")
}
"""
ASTRO_PAGE = "---\nexport const prerender = false;\n---\n<p id=\"m\">page</p>\n"
BLOOD_PAGE = "---\nexport prerender = false\n---\n<p id=\"m\">page</p>\n"
ASTRO_EP = "export const prerender = false;\nexport const GET = () => new Response('endpoint');\n"
BLOOD_EP = "namespace site.api.e\n\npub const prerender: bool = false\n\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"endpoint\")\n}\n"

PATHS = ["/p", "/api/e", "/hook-only", "/missing"]


class AstroServer:
    def __init__(self, name):
        self.dir = os.path.join(TMP, "astro-" + name)
        self.port = ASTRO_PORT
        self.proc = None
        self.log = ""

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    req = Site.req

    def build(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(os.path.join(self.dir, "src", "pages", "api"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false } };\n")
        open(os.path.join(self.dir, "src", "fetch.ts"), "w").write(ASTRO_FETCH)
        open(os.path.join(self.dir, "src", "middleware.ts"), "w").write(ASTRO_MW)
        open(os.path.join(self.dir, "src", "pages", "p.astro"), "w").write(ASTRO_PAGE)
        open(os.path.join(self.dir, "src", "pages", "api", "e.ts"), "w").write(ASTRO_EP)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.dir, env=ENV, capture_output=True, text=True, timeout=600)
        self.log = r.stdout + r.stderr
        return r.returncode == 0

    def start(self):
        try:
            socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
            self.log = "port %d is already in use by %s (set another CONF_PORT_OFFSET)" % (self.port, port_owner(self.port))
            return False
        except OSError:
            pass
        self.proc = subprocess.Popen(["node", "dist/server/entry.mjs"], cwd=self.dir, env=dict(ENV, HOST="127.0.0.1", PORT=str(self.port)),
                                     stdout=open(os.path.join(self.dir, "server.log"), "w"), stderr=subprocess.STDOUT, start_new_session=True)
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


def outcome(r):
    m = re.search(r'<p id="m">([^<]*)</p>', r.text)
    body = m.group(1) if m else (r.text.strip()[:40] if r.status != 404 else "404 page")
    return "%d | %s | hook=%s | mw=%s" % (r.status, body, r.h("x-fetch-hook") or "-", r.h("x-mw") or "-")


class FetchSuite:
    def __init__(self):
        files = {"src/fetch.blood": BLOOD_FETCH, "src/middleware.blood": BLOOD_MW, "src/pages/p.bstro": BLOOD_PAGE, "src/pages/api/e.blood": BLOOD_EP}
        self.site = Site("rt-fetch", files, output="server")
        self.astro = AstroServer("rt-fetch")

    def run(self):
        s, a = self.site, self.astro
        a_ok = a.build() and a.start()
        built = s.build()
        started = built and s.start()
        try:
            for p in PATHS:
                name = "src/fetch handler wrapping astro(state): GET %s" % p
                if not (a_ok and started):
                    record("rt_fetch", name, DOC, "same as Astro", False, "astro up=%s %s | blood %s" % (a_ok, tail(a.log, 300), tail(s.build_log, 400)))
                    continue
                theirs, ours = outcome(a.req(p)), outcome(s.req(p))
                record("rt_fetch", name, DOC + " (live Astro server)", theirs, ours == theirs, ours, "fixture %s vs %s" % (s.dir, a.dir),
                       "cli/src/gen.blood, rt/src/fetch.blood")
        finally:
            s.stop()
            a.stop()


def suites():
    return [FetchSuite()]
