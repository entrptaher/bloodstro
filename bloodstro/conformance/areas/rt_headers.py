"""rt: response header parity with a live Astro 7.5.3 @astrojs/node server for the same routes: Content-Type (charset
rules) and Cache-Control for prerendered pages, on-demand pages, endpoints (on demand and prerendered, html/xml/json),
public files, the fingerprinted stylesheet and the 404. Compression is a Bloodstro addition: requests send no
Accept-Encoding, and Content-Encoding is not compared."""
import os, re, shutil, socket, subprocess, signal, time
from lib import *

DOC = "@astrojs/node standalone (send + mime-db for files, the Response for on-demand routes)"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))

ASTRO = {
    "src/pages/static.astro": "---\nexport const prerender = true;\nimport '../styles/a.css';\n---\n<p>static</p>\n",
    "src/pages/dyn.astro": "---\nexport const prerender = false;\n---\n<p>dyn</p>\n",
    "src/styles/a.css": "p{color:red}\n",
    "src/pages/api/x.xml.ts": "export const prerender = false; export const GET = () => new Response('<a/>', { headers: { 'Content-Type': 'application/xml' } });\n",
    "src/pages/api/j.json.ts": "export const prerender = false; export const GET = () => Response.json({a:1});\n",
    "src/pages/feed.xml.ts": "export const prerender = true; export const GET = () => new Response('<rss/>');\n",
    "src/pages/data.json.ts": "export const prerender = true; export const GET = () => new Response(JSON.stringify({b:2}));\n",
    "public/p.css": "body{}\n", "public/t.txt": "hello\n", "public/x.json": '{"c":3}\n', "public/s.svg": "<svg xmlns='http://www.w3.org/2000/svg'/>\n",
}
BLOOD = {
    "src/pages/static.bstro": "---\nexport prerender = true\n---\n<html><head><title>s</title></head><body><p class=\"x\">static</p></body></html>\n<style>p.x{color:red}</style>\n",
    "src/pages/dyn.bstro": "---\nexport prerender = false\n---\n<p>dyn</p>\n",
    "src/pages/api/x.xml.blood": "namespace site.api.x\n\npub const prerender: bool = false\n\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"<a/>\").with_content_type(\"application/xml\")\n}\n",
    "src/pages/api/j.json.blood": "namespace site.api.j\n\npub const prerender: bool = false\n\n@derive(std.Json)\nstruct A {\n    a: u64\n}\n\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.json(200, A { a: 1 })\n}\n",
    "src/pages/feed.xml.blood": "namespace site.feed\n\npub const prerender: bool = true\n\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"<rss/>\")\n}\n",
    "src/pages/data.json.blood": "namespace site.data\n\npub const prerender: bool = true\n\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"{\\\"b\\\":2}\")\n}\n",
    "public/p.css": "body{}\n", "public/t.txt": "hello\n", "public/x.json": '{"c":3}\n', "public/s.svg": "<svg xmlns='http://www.w3.org/2000/svg'/>\n",
}
PATHS = [("prerendered page", "/static/"), ("on-demand page", "/dyn"), ("on-demand xml endpoint", "/api/x.xml"),
         ("on-demand json endpoint", "/api/j.json"), ("prerendered xml endpoint", "/feed.xml"), ("prerendered json endpoint", "/data.json"),
         ("public css", "/p.css"), ("public txt", "/t.txt"), ("public json", "/x.json"), ("public svg", "/s.svg"),
         ("fingerprinted stylesheet", "@css"), ("404", "/nope")]


class AstroServer:
    def __init__(self):
        self.dir = os.path.join(TMP, "astro-rt-headers")
        self.port = ASTRO_PORT
        self.proc = None
        self.log = ""

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    req = Site.req

    def build(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(self.dir)
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }, build: { inlineStylesheets: 'never' } };\n")
        for rel, text in ASTRO.items():
            p = os.path.join(self.dir, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(text)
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


def css_href(server):
    t = server.req("/static/").text
    m = re.search(r'<link[^>]+href="([^"]+\.css)"', t)
    return m.group(1) if m else "/missing.css"


def hdrs(server, path):
    r = server.req(path)
    return "%d | %s | %s" % (r.status, r.h("content-type") or "-", r.h("cache-control") or "-")


class HeaderSuite:
    def __init__(self):
        self.site = Site("rt-headers", BLOOD, output="server", config_extra='        inline_stylesheets: "never"')  # the Astro twin builds with inlineStylesheets: never
        self.astro = AstroServer()

    def run(self):
        s, a = self.site, self.astro
        a_ok = a.build() and a.start()
        built = s.build()
        started = built and s.start()
        try:
            for name, path in PATHS:
                if not (a_ok and started):
                    record("rt_headers", name, DOC, "same as Astro", False, "astro up=%s %s | blood %s" % (a_ok, tail(a.log, 200), tail(s.build_log, 400)))
                    continue
                pa = css_href(a) if path == "@css" else path
                pb = css_href(s) if path == "@css" else path
                theirs, ours = hdrs(a, pa), hdrs(s, pb)
                record("rt_headers", "Content-Type and Cache-Control: %s (%s)" % (name, path), DOC + " (live server)", theirs, ours == theirs, ours,
                       "fixture %s vs %s" % (s.dir, a.dir), "rt/src/util.blood mime_for_ext, rt/src/assets.blood cache_control_in, rt/src/server.blood finish_html")
        finally:
            s.stop()
            a.stop()


def suites():
    return [HeaderSuite()]
