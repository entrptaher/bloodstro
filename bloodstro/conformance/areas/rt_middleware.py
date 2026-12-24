"""rt: middleware onRequest(context, next) and sequence(), diffed against a live Astro 7.5.3 node server with the same
three handlers: order of locals, header order after next(), short-circuit without next, response replacement,
rewrite before next, and a handler-only answer for a path with no page."""
import os, re, shutil, socket, subprocess, signal, time
from lib import *

DOC = "docs.astro.build/en/guides/middleware/#chaining-middleware"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))

ASTRO_MW = """import { sequence, defineMiddleware } from 'astro:middleware';
const a = defineMiddleware(async (ctx, next) => {
  ctx.locals.order = (ctx.locals.order ?? '') + 'a';
  if (ctx.url.pathname === '/mw-only') return new Response('answered by a', { status: 202, headers: { 'X-From': 'a' } });
  const r = await next();
  r.headers.append('X-Order', 'a');
  return r;
});
const b = defineMiddleware(async (ctx, next) => {
  ctx.locals.order += 'b';
  if (ctx.url.pathname === '/stop') return new Response('stopped by b', { status: 401 });
  const r = await next();
  r.headers.append('X-Order', 'b');
  return r;
});
const c = defineMiddleware(async (ctx, next) => {
  ctx.locals.order += 'c';
  if (ctx.url.pathname === '/rw') return next('/target');
  const r = await next();
  if (ctx.url.pathname === '/replace') {
    const t = await r.text();
    return new Response('REPLACED:' + t, { status: 203, headers: r.headers });
  }
  r.headers.append('X-Order', 'c');
  return r;
});
export const onRequest = sequence(a, b, c);
"""

BLOOD_MW = """namespace site.middleware

fn a(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {
    ctx.set_local("order", "${ctx.local("order")}a")
    if ctx.path == "/mw-only" { return http.Response.text(202, "answered by a").with_added_header("X-From", "a") }
    let r = next(mut ctx)
    r.with_added_header("X-Order", "a")
}

fn b(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {
    ctx.set_local("order", "${ctx.local("order")}b")
    if ctx.path == "/stop" { return http.Response.text(401, "stopped by b") }
    let r = next(mut ctx)
    r.with_added_header("X-Order", "b")
}

fn c(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {
    ctx.set_local("order", "${ctx.local("order")}c")
    if ctx.path == "/rw" {
        let _ = ctx.rewrite("/target")
        return next(mut ctx)
    }
    let r = next(mut ctx)
    if ctx.path == "/replace" {
        let t = bloodstro.rt.response_text(r)
        let out = bloodstro.rt.with_body(r, "REPLACED:$t")
        out.status = 203
        return out
    }
    r.with_added_header("X-Order", "c")
}

pub fn on_request(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {
    bloodstro.rt.sequence3(mut ctx, next, a, b, c)
}
"""

PAGES = ["index", "replace", "target", "rw", "stop"]


def astro_page(pid):
    return "---\nexport const prerender = false;\n---\n<p id=\"m\">%s|{Astro.locals.order}</p>\n" % pid


def blood_page(pid):
    return "---\nexport prerender = false\n---\n<p id=\"m\">%s|{ctx.local(\"order\")}</p>\n" % pid


PATHS = ["/", "/replace", "/rw", "/stop", "/mw-only"]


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
        os.makedirs(os.path.join(self.dir, "src", "pages"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false } };\n")
        open(os.path.join(self.dir, "src", "middleware.ts"), "w").write(ASTRO_MW)
        for pid in PAGES:
            open(os.path.join(self.dir, "src", "pages", pid + ".astro"), "w").write(astro_page(pid))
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
    """status, body text (page marker or plain text), X-Order values in order, X-From."""
    xs = []
    for l in r.raw_head.split("\r\n"):
        if l.lower().startswith("x-order:"):
            xs += [v.strip() for v in l.split(":", 1)[1].split(",")]
    m = re.search(r'<p id="m">([^<]*)</p>', r.text)
    body = m.group(1) if m else r.text.strip()
    body = body.replace("REPLACED:<!DOCTYPE html>", "REPLACED:")
    m2 = re.search(r'REPLACED:.*<p id="m">([^<]*)</p>', r.text)
    if m2:
        body = "REPLACED:" + m2.group(1)
    return "%d | %s | order=%s | from=%s" % (r.status, body, ",".join(xs) or "-", r.h("x-from") or "-")


class MwSuite:
    def __init__(self):
        files = {"src/pages/%s.bstro" % p: blood_page(p) for p in PAGES}
        files["src/middleware.blood"] = BLOOD_MW
        self.site = Site("rt-mw", files, output="server")
        self.astro = AstroServer("rt-mw")

    def run(self):
        s, a = self.site, self.astro
        a_ok = a.build() and a.start()
        built = s.build()
        started = built and s.start()
        try:
            for p in PATHS:
                name = "sequence(a, b, c): GET %s" % p
                if not (a_ok and started):
                    record("rt_middleware", name, DOC, "same as Astro", False,
                           "astro up=%s %s | blood %s" % (a_ok, tail(a.log, 200), tail(s.build_log, 400)))
                    continue
                theirs, ours = outcome(a.req(p)), outcome(s.req(p))
                record("rt_middleware", name, DOC + " (live Astro server)", theirs, ours == theirs, ours,
                       "fixture %s vs %s" % (s.dir, a.dir), "rt/src/middleware.blood, cli/src/gen.blood (on_request; rt/patches/02-gen-on-request.py)")
        finally:
            s.stop()
            a.stop()


def suites():
    return [MwSuite()]
