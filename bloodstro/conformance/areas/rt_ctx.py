"""rt: Astro context values (routePattern, originPathname, url.pathname, params, cookies.has and typed cookie reads,
generator format), diffed against a live Astro 7.5.3 node server for a dynamic route, a rewrite and a static page."""
import os, re, shutil, socket, subprocess, signal, time
from lib import *

DOC = "docs.astro.build/en/reference/api-reference/"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))

ASTRO_SLUG = """---
export const prerender = false;
const c = Astro.cookies;
const j = c.get('j')?.json();
---
<p id="m">{Astro.routePattern}|{Astro.originPathname}|{Astro.url.pathname}|{Astro.params.slug}|{String(c.has('a'))}|{String(c.has('zz'))}|{j ? j.k + ':' + j.n : '-'}|{String(c.get('n')?.number())}|{String(c.get('b')?.boolean())}|{String(c.get('f')?.boolean())}|{c.get('a')?.value}</p><i id="g">{Astro.generator.replace(/ v[0-9.]+$/, ' v*')}</i>
"""
ASTRO_RW = """---
export const prerender = false;
return Astro.rewrite('/blog/target');
---
"""
ASTRO_ABOUT = """---
export const prerender = false;
---
<p id="m">{Astro.routePattern}|{Astro.originPathname}|{Astro.url.pathname}|-|-|-|-|-|-|-|-</p><i id="g">x</i>
"""

BLOOD_SLUG = """---
export prerender = false
@derive(std.Json)
struct J {
    k: str
    n: u64
}
let j = ctx.cookie_json<J>("j")
let jt: str = match j { .Some(v) => "${v.k}:${v.n}", .None => "-" }
let num: str = match ctx.cookie_number("n") { .Some(x) => if x == x.to_i64().to_f64() { "${x.to_i64()}" } else { "$x" }, .None => "undefined" }
let b: str = match ctx.cookie_bool("b") { .Some(x) => if x { "true" } else { "false" }, .None => "undefined" }
let f: str = match ctx.cookie_bool("f") { .Some(x) => if x { "true" } else { "false" }, .None => "undefined" }
let a: str = ctx.cookie("a") ?? ""
let gen: str = if ctx.generator().starts_with("Bloodstro v") { "Astro v*" } else { ctx.generator() }
---
<p id="m">{ctx.route_pattern}|{ctx.origin_pathname()}|{ctx.path}|{ctx.param("slug")}|{ctx.cookie_has("a")}|{ctx.cookie_has("zz")}|{jt}|{num}|{b}|{f}|{a}</p><i id="g">{gen}</i>
"""
BLOOD_RW = """---
export prerender = false
let _ = ctx.rewrite("/blog/target")
---
"""
BLOOD_ABOUT = """---
export prerender = false
---
<p id="m">{ctx.route_pattern}|{ctx.origin_pathname()}|{ctx.path}|-|-|-|-|-|-|-|-</p><i id="g">x</i>
"""

COOKIES = {"Cookie": 'a=hello%20there; j=%7B%22k%22%3A%22v%22%2C%22n%22%3A3%7D; n=42; b=0; f=yes'}
CASES = [
    ("dynamic route: routePattern, originPathname, url.pathname, params, cookies.has/json/number/boolean", "/blog/first", COOKIES),
    ("no cookies: has() is false, typed reads are undefined", "/blog/second", {}),
    ("rewrite: originPathname keeps the requested path, routePattern and url are the target's", "/rw", COOKIES),
    ("static route pattern", "/about", {}),
]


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
        os.makedirs(os.path.join(self.dir, "src", "pages", "blog"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false } };\n")
        open(os.path.join(self.dir, "src", "pages", "blog", "[slug].astro"), "w").write(ASTRO_SLUG)
        open(os.path.join(self.dir, "src", "pages", "rw.astro"), "w").write(ASTRO_RW)
        open(os.path.join(self.dir, "src", "pages", "about.astro"), "w").write(ASTRO_ABOUT)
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
    import html
    m = re.search(r'<p id="m">([^<]*)</p>', r.text)
    g = re.search(r'<i id="g">([^<]*)</i>', r.text)
    return "%d | %s | %s" % (r.status, html.unescape(m.group(1)) if m else r.text[:80], html.unescape(g.group(1)) if g else "-")


class CtxSuite:
    def __init__(self):
        files = {"src/pages/blog/[slug].bstro": BLOOD_SLUG, "src/pages/rw.bstro": BLOOD_RW, "src/pages/about.bstro": BLOOD_ABOUT}
        self.site = Site("rt-ctx", files, output="server")
        self.astro = AstroServer("rt-ctx")

    def run(self):
        s, a = self.site, self.astro
        a_ok = a.build() and a.start()
        built = s.build()
        started = built and s.start()
        try:
            for name, path, h in CASES:
                if not (a_ok and started):
                    record("rt_ctx", name, DOC, "same as Astro", False, "astro up=%s %s | blood %s" % (a_ok, tail(a.log, 200), tail(s.build_log, 400)))
                    continue
                theirs, ours = outcome(a.req(path, headers=h)), outcome(s.req(path, headers=h))
                record("rt_ctx", name, DOC + " (live Astro server)", theirs, ours == theirs, ours,
                       "fixture %s vs %s" % (s.dir, a.dir), "rt/src/ctx.blood, rt/src/server.blood make_ctx/apply_rewrite")
        finally:
            s.stop()
            a.stop()


def suites():
    return [CtxSuite()]
