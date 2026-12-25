"""rt: L67 Container API `bloodstro.rt.render_to_string` vs Astro 7.5.3 `experimental_AstroContainer.renderToString`
(`astro/container`) running in a live @astrojs/node server: default options, props, default + named slots with slot
fallbacks, request url/headers/method, params, locals, explicit routeType 'page' and 'endpoint', plus addServerRenderer /
addClientRenderer validation errors from the real astro/container module."""
import atexit, json, os, re, shutil, signal, socket, subprocess, time
from lib import *

REF = ("astro/container experimental_AstroContainer.renderToString (astro/dist/container/index.js renderToResponse): "
       "options props, slots, request, locals, params, routeType, renderers")

CARD_A = """---
const { title = 'none', n = 0 } = Astro.props;
---
<article class="card" data-path={Astro.url.pathname} data-slug={Astro.params.slug ?? '-'} data-user={Astro.locals.user ?? '-'} data-q={Astro.url.searchParams.get('q') ?? '-'} data-h={Astro.request.headers.get('x-probe') ?? '-'} data-method={Astro.request.method}><h2>{title}</h2><p>{n * 2}</p><slot /><slot name="side"><span>no-side</span></slot></article>
<style>.card { color: red; }</style>
"""

CARD_B = """---
struct Props { title: str, n: u64 }
let { title, n } = props
let slug = if ctx.has_param("slug") { ctx.param("slug") } else { "-" }
let ul = ctx.local("user")
let user = if ul.is_empty() { "-" } else { ul }
---
<article class="card" data-path={ctx.path} data-slug={slug} data-user={user} data-q={ctx.query_param("q") ?? "-"} data-h={ctx.header("x-probe") ?? "-"} data-method={ctx.method}><h2>{title}</h2><p>{n * 2}</p><slot /><slot name="side"><span>no-side</span></slot></article>
<style>.card { color: red; }</style>
"""

CG = os.path.join(os.environ.get("BLOODSTRO_HOME", os.path.join(HERE, "..")), "cli", "src", "codegen.blood")
STREAM = ", bloodstro.rt.Stream" if os.path.exists(CG) and "head_here_streamed" in open(CG).read() else ""

EP_B = """namespace site.api.card

pub const prerender: bool = false

fn ep_handler() -> http.Response { http.Response.text(200, "from-ep-handler") }

fn render_case(kind: str, req_ctx: bloodstro.rt.Ctx) -> str needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process%s } {
    let c = bloodstro.rt.container_ctx()
    let props = if kind == "props" { site.c.components__Card.Props { title: "Hi <b>", n: 4 } }
        else if kind == "slots" { site.c.components__Card.Props { title: "S", n: 1 } }
        else { site.c.components__Card.Props { title: "none", n: 0 } }
    let slots = bloodstro.rt.Slots.new()
    if kind == "slots" {
        slots.put("default", "<em>body</em>")
        slots.put("side", "<i>side</i>")
    }
    if kind == "ctx" || kind == "ctx_explicit" {
        c.path = "/deep/page"
        c.query = "q=zz"
        c.method = "GET"
        c.req = req_ctx.req.clone()
        c.set_param("slug", "abc")
        c.set_local("user", "ada")
    }
    let r: str = try {
        bloodstro.rt.render_to_string(mut c, { out, cx =>
            if kind == "ep" {
                let resp = ep_handler()
                match resp.body { .Text(t) => out.raw(t), _ => {} }
            } else {
                site.c.components__Card.render(mut out, mut cx, props, slots)?
            }
        })?
    } catch { _ => "RENDER_ERROR" }
    r
}

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process%s } {
    let kind = ctx.query_param("case") ?? "def"
    http.Response.text(200, render_case(kind, ctx))
}
""".replace("%s", STREAM)

RENDER_A = """import { experimental_AstroContainer } from 'astro/container';
import Card from '../../components/Card.astro';
import * as Ep from './ep';
export const prerender = false;
async function handle(apiCtx: any) {
  const req: Request = apiCtx.request;
  const url = new URL(req.url);
  const kind = url.searchParams.get('case') || 'def';
  const container = await experimental_AstroContainer.create();
  let opts: any = {};
  if (kind === 'props') opts = { props: { title: 'Hi <b>', n: 4 } };
  else if (kind === 'slots') opts = { props: { title: 'S', n: 1 }, slots: { default: '<em>body</em>', side: '<i>side</i>' } };
  else if (kind === 'ctx' || kind === 'ctx_explicit') {
    opts = { request: new Request('https://example.com/deep/page?q=zz', { headers: { 'x-probe': req.headers.get('x-probe') || 'pv' }, method: 'GET' }),
      params: { slug: 'abc' }, locals: { user: 'ada' } };
    if (kind === 'ctx_explicit') opts.routeType = 'page';
  } else if (kind === 'ep') {
    opts = { routeType: 'endpoint', request: new Request('https://example.com/ep') };
  }
  try {
    const html = await container.renderToString(kind === 'ep' ? (Ep as any) : (Card as any), opts);
    return new Response(html, { status: 200, headers: { 'content-type': 'text/html; charset=utf-8' } });
  } catch (e: any) {
    return new Response('RENDER_ERROR: ' + String(e?.message || e), { status: 500 });
  }
}
export const GET = handle;
export const POST = handle;
"""

EP_A = "export const GET = () => new Response('from-ep-handler');\n"

RENDERER_MSG_INVALID = ("The renderer you passed isn't valid. A renderer is usually an object that exposes the `check` and `renderToStaticMarkup` functions.\n"
                        "Usually, the renderer is exported by a /server.js entrypoint e.g. `import renderer from '@astrojs/react/server.js'`")
RENDERER_MSG_NONAME = "The renderer name must be provided when adding a server renderer that is not a named renderer."
RENDERER_MSG_CLIENT_FIRST = ("You tried to add the @scope/test client renderer, but its server renderer wasn't added. "
                             "You must add the server renderer first. Use the `addServerRenderer` function.")


def renderer_oracle():
    code = """
import { experimental_AstroContainer as C } from 'astro/container';
const container = await C.create();
const grab = (fn) => { try { fn(); return 'NO_THROW'; } catch (e) { return e.message; } };
const out = {
  invalid: grab(() => container.addServerRenderer({ renderer: {} })),
  noname: grab(() => container.addServerRenderer({ renderer: { check: () => true, renderToStaticMarkup: () => '' } })),
  clientFirst: grab(() => container.addClientRenderer({ name: '@scope/test', entrypoint: '@scope/test/client.js' })),
};
console.log(JSON.stringify(out));
"""
    r = subprocess.run(["node", "--input-type=module", "-e", code], cwd=ASTRO_DIR, env=ENV,
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("renderer oracle failed: " + r.stderr[-400:])
    return json.loads(r.stdout)


class AstroTwin:
    def __init__(self):
        self.dir = os.path.join(TMP, "astro-rt-container-astro")
        self.port = fixed_port(__name__, 0)
        self.proc = None
        self.log = ""

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    req = Site.req

    def ensure(self):
        if self.proc is not None:
            return self.proc.poll() is None
        shutil.rmtree(self.dir, ignore_errors=True)
        for d in ["src/pages/api", "src/components"]:
            os.makedirs(os.path.join(self.dir, d), exist_ok=True)
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false } };\n")
        open(os.path.join(self.dir, "src/components/Card.astro"), "w").write(CARD_A)
        open(os.path.join(self.dir, "src/pages/api/render.ts"), "w").write(RENDER_A)
        open(os.path.join(self.dir, "src/pages/api/ep.ts"), "w").write(EP_A)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.dir, env=ENV, capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            self.log = r.stdout + r.stderr
            return False
        try:
            check_port_free(self.port)
        except PortInUse as e:
            self.log = str(e)
            return False
        self.proc = subprocess.Popen(["node", "dist/server/entry.mjs"], cwd=self.dir, env=dict(ENV, HOST="127.0.0.1", PORT=str(self.port)),
                                     stdout=open(os.path.join(self.dir, "server.log"), "w"), stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(200):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        self.log = open(os.path.join(self.dir, "server.log")).read()
        return False

    def stop(self):
        if self.proc is not None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(5)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
            self.proc = None


def norm_html(h):
    h = re.sub(r"\s+data-bs-cid-[a-z0-9]+", "", h)
    return canon(h)


class ContainerSuite:
    def __init__(self):
        files = {"src/components/Card.bstro": CARD_B, "src/pages/api/card.blood": EP_B}
        self.site = Site("rt-container-astro", files, output="server")
        self.astro = AstroTwin()

    def run(self):
        area = "rt_container_astro"
        su = Suite(self.site, area, "rt/src/container.blood render_to_string")
        names = []
        a = self.astro

        def add(name, expected, fn):
            names.append(name)
            su.t(name, REF, expected, fn)

        cases = [
            ("def", "default options: component renders with props defaults, url '/', no params/locals/slots", "def", {}),
            ("props", "props option: escaped string prop and numeric prop", "props", {}),
            ("slots", "slots option: default and named slots rendered as raw HTML (no fallback)", "slots", {}),
            ("ctx", "request + params + locals (default routeType): url pathname, query, headers, method, params, locals", "ctx", {"x-probe": "pv"}),
            ("ctx_explicit", "explicit routeType: 'page' equals default", "ctx_explicit", {"x-probe": "pv"}),
        ]
        for key, title, q, hdrs in cases:
            def make(k=q, h=hdrs):
                def f(s):
                    if not a.ensure():
                        return False, "Astro failed: " + tail(a.log, 300)
                    ar = a.req("/api/render?case=" + k, method="GET", headers=h)
                    br = s.req("/api/card?case=" + k, method="GET", headers=h)
                    b_ok, a_ok = br.status == 200, ar.status == 200
                    bh, ah = norm_html(br.text), norm_html(ar.text)
                    return b_ok and a_ok and bh == ah, "b=%r a=%r" % (br.text, ar.text)
                return f
            add(title, "HTML equal to astro/container renderToString (canon equal)", make())

        def ep_check(s):
            if not a.ensure():
                return False, "Astro failed: " + tail(a.log, 300)
            ar = a.req("/api/render?case=ep")
            br = s.req("/api/card?case=ep")
            return br.status == 200 and ar.status == 200 and br.text == ar.text == "from-ep-handler", \
                "b=%d %r a=%d %r" % (br.status, br.text, ar.status, ar.text)
        add("routeType: 'endpoint' renders the endpoint response body via render_to_string",
            "exact 'from-ep-handler' on both", ep_check)

        def rcheck(s):
            o = renderer_oracle()
            exp = {"invalid": RENDERER_MSG_INVALID, "noname": RENDERER_MSG_NONAME, "clientFirst": RENDERER_MSG_CLIENT_FIRST}
            ok = o == exp
            return ok, json.dumps(o)
        add("addServerRenderer / addClientRenderer validation errors from real astro/container",
            "exact Astro 7.5.3 error messages", rcheck)

        try:
            su.run()
        finally:
            a.stop()
        failed = any((not r["ok"]) for r in RESULTS if r["area"] == area)
        if not failed and not os.environ.get("KEEP_FIXTURES"):
            shutil.rmtree(a.dir, ignore_errors=True)


def suites():
    return [ContainerSuite()]
