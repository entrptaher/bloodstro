"""rt: ZERO-GAPS #51 host check before router answers (configured redirects), server islands and `/_image`.
Diffs foreign-Host 403s against live Astro 7.5.3 preview (server.allowedHosts -> Vite preview hostValidationMiddleware,
which Vite mounts before configurePreviewServer/SSR, so every path answers the same 403)."""
import atexit, os, shutil, signal, socket, subprocess, time
from lib import *

VITE_REF = ("astro/dist/core/preview/static-preview-server.js (server.allowedHosts) + vite hostValidationMiddleware "
            "(mounted before configurePreviewServer and SSR handlers)")

ISL = "---\nstruct Props { n: u64 }\nlet { n } = props\n---\n<b>{n}</b>\n"
FILES = {
    "src/components/Card.bstro": ISL,
    "src/pages/isl.bstro": ("---\nimport Card from \"../components/Card.bstro\"\nexport prerender = false\n---\n"
                            "<html><body><Card server:defer n={1}><p slot=\"fallback\">fb</p></Card></body></html>\n"),
    "src/pages/index.bstro": "---\nexport prerender = false\n---\n<html><body><p>home</p></body></html>\n",
    "src/pages/static.bstro": "---\nexport prerender = true\n---\n<html><body><p>static</p></body></html>\n",
    "src/pages/api/who.blood": ("namespace site.api.who\n\npub const prerender: bool = false\n\n"
                                "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
                                "    http.Response.text(200, \"who\")\n}\n"),
}


class HostSite(Site):
    def __init__(self, *a, preview_extra=(), **kw):
        self.preview_extra = list(preview_extra)
        super().__init__(*a, **kw)

    def start(self):
        if not self.build_ok:
            return False
        args = [BIN, self.mode, "--port", str(self.port)] + self.preview_extra
        try:
            check_port_free(self.port)
        except PortInUse as e:
            self.start_error = str(e)
            return False
        self.logf = open(os.path.join(self.dir, "server.log"), "w")
        self.proc = subprocess.Popen(args, cwd=self.dir, env=ENV, stdout=self.logf, stderr=subprocess.STDOUT,
                                     start_new_session=True)
        for _ in range(200):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        return False


class AstroPreview:
    def __init__(self):
        self.dir = os.path.join(TMP, "astro-rt-sec-host")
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
        os.makedirs(os.path.join(self.dir, "src", "pages"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "export default { server: { allowedHosts: ['good.test'] }, redirects: { '/old': '/static/' }, devToolbar: { enabled: false } };\n")
        open(os.path.join(self.dir, "src", "pages", "index.astro"), "w").write("<html><body><p>home</p></body></html>\n")
        open(os.path.join(self.dir, "src", "pages", "static.astro"), "w").write("<html><body><p>static</p></body></html>\n")
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.dir, env=ENV, capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            self.log = r.stdout + r.stderr
            return False
        self.logf = open(os.path.join(self.dir, "preview.log"), "w")
        self.proc = subprocess.Popen(["node_modules/.bin/astro", "preview", "--host", "127.0.0.1", "--port", str(self.port)],
                                     cwd=self.dir, env=ENV, stdout=self.logf, stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(300):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        self.log = open(os.path.join(self.dir, "preview.log")).read()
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


ASTRO = AstroPreview()
atexit.register(ASTRO.stop)


def first_line(r):
    return r.text.split("\r\n", 1)[0].split("\n", 1)[0]


def suites():
    s = HostSite("rt-sec-host", FILES, output="server",
                 redirects=[("/old", "/static/", 0)],
                 preview_extra=["--allowed-hosts", "good.test"])
    su = Suite(s, "rt_sec_host", "rt/src/server.blood State.host_gate; cli/src/gen.blood quick/handle")

    paths = [
        ("configured redirect /old", "/old"),
        ("server island endpoint /_server-islands/Card", "/_server-islands/Card?p=x"),
        ("image endpoint /_image", "/_image?href=/favicon.svg&w=32"),
        ("on-demand page /", "/"),
        ("prerendered page /static/", "/static/"),
        ("on-demand endpoint /api/who", "/api/who"),
    ]
    for label, path in paths:
        def check(s, path=path):
            if not ASTRO.ensure():
                return False, "Astro preview failed: " + ASTRO.log[-300:]
            ev = ASTRO.req(path, headers={"Host": "evil.test"})
            bv = s.req(path, headers={"Host": "evil.test"})
            want_first = 'Blocked request. This host ("evil.test") is not allowed.'
            ok = (ev.status == 403 and bv.status == 403
                  and first_line(ev) == want_first and first_line(bv) == want_first)
            return ok, "Bloodstro %d %r, Astro %d %r" % (bv.status, bv.text[:90], ev.status, ev.text[:90])
        su.t("allowedHosts host check refuses Host: evil.test with 403 on %s (same as live Astro preview)" % label,
             VITE_REF, '403 Blocked request. This host ("evil.test") is not allowed.', check)

    def redirect_unchanged(s):
        r = s.req("/old", headers={"Host": "good.test"})
        rloc = s.req("/old", headers={"Host": "localhost:%d" % s.port})
        ok = (r.status in (301, 302, 307, 308) and r.h("location").endswith("/static/")
              and r.status == rloc.status)
        return ok, "good.test: %d location %r (localhost: %d)" % (r.status, r.h("location"), rloc.status)
    su.t("allowedHosts: an allowed Host (good.test) still gets the configured redirect like localhost",
         VITE_REF, "same redirect status as localhost, Location ends /static/", redirect_unchanged)

    def island_unchanged(s):
        a = s.req("/_server-islands/Card?p=x", headers={"Host": "good.test"})
        b = s.req("/_server-islands/Card?p=x", headers={"Host": "localhost:%d" % s.port})
        return (a.status == 400 and b.status == 400 and a.status == b.status), "good.test %d, localhost %d" % (a.status, b.status)
    su.t("allowedHosts: an allowed Host reaches the server island endpoint (bad token 400, not 403)",
         VITE_REF, "400 for both good.test and localhost", island_unchanged)

    def image_unchanged(s):
        a = s.req("/_image", headers={"Host": "good.test"})
        b = s.req("/_image", headers={"Host": "localhost:%d" % s.port})
        return (a.status in (400, 404) and a.status == b.status), "good.test %d, localhost %d" % (a.status, b.status)
    su.t("allowedHosts: an allowed Host reaches /_image (400 without href, not 403)",
         VITE_REF, "400 for both good.test and localhost", image_unchanged)

    def page_astro_match(s):
        if not ASTRO.ensure():
            return False, "Astro preview failed: " + ASTRO.log[-300:]
        out = []
        ok = True
        for path in ["/", "/old"]:
            bv = s.req(path, headers={"Host": "good.test"})
            av = ASTRO.req(path, headers={"Host": "good.test"})
            if bv.status != av.status:
                ok = False
            out.append("%s b=%d a=%d" % (path, bv.status, av.status))
        return ok, ", ".join(out)
    su.t("allowedHosts: allowed-Host page and redirect statuses match live Astro preview with server.allowedHosts",
         VITE_REF, "same status as Astro preview for / and /old with Host: good.test", page_astro_match)

    return [su]
