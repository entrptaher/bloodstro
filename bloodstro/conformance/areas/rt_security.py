"""rt: security.allowedDomains (forwarded headers) and the Astro.csp insert API, diffed against live Astro 7.5.3 node
servers: Astro.url.origin with spoofed and trusted X-Forwarded-* headers, the origin check through a trusted proxy,
and directives/resources/hashes inserted from a page showing up in the page's policy."""
import os, re, shutil, socket, subprocess, signal, time
from lib import *

DOC = "docs.astro.build/en/reference/configuration-reference/#securityalloweddomains"
CSPDOC = "docs.astro.build/en/reference/api-reference/#csp"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))

ASTRO_ORIGIN = "---\nexport const prerender = false;\n---\n<p id=\"m\">{Astro.url.origin}</p>\n"
BLOOD_ORIGIN = "---\nexport prerender = false\n---\n<p id=\"m\">{ctx.url_origin()}</p>\n"
ASTRO_POST = "export const prerender = false;\nexport const POST = () => new Response('ok');\n"
BLOOD_POST = "namespace site.api.post\n\npub const prerender: bool = false\n\npub fn post(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"ok\")\n}\n"
ASTRO_CSP = """---
export const prerender = false;
Astro.csp.insertDirective("img-src https://img.example");
Astro.csp.insertScriptResource("https://cdn.example");
Astro.csp.insertStyleResource("https://fonts.example");
Astro.csp.insertScriptHash("sha256-AAAA");
---
<html><head><title>c</title></head><body><p>csp</p></body></html>
"""
BLOOD_CSP = """---
export prerender = false
ctx.csp_insert_directive("img-src https://img.example")
ctx.csp_insert_script_resource("https://cdn.example")
ctx.csp_insert_style_resource("https://fonts.example")
ctx.csp_insert_script_hash("sha256-AAAA")
---
<html><head><title>c</title></head><body><p>csp</p></body></html>
"""

ALLOWED_ASTRO = "[{ hostname: 'example.com', protocol: 'https' }, { hostname: '*.trusted.test' }]"
ALLOWED_BLOOD = ("        allowed_domains: [bloodstro.rt.AllowedDomain { hostname: \"example.com\", protocol: \"https\" }, "
                 "bloodstro.rt.AllowedDomain { hostname: \"*.trusted.test\" }]")

ORIGIN_CASES = [
    ("no forwarded headers", {}),
    ("spoofed X-Forwarded-Host/Proto", {"X-Forwarded-Host": "evil.test", "X-Forwarded-Proto": "https"}),
    ("allowed host and protocol", {"X-Forwarded-Host": "example.com", "X-Forwarded-Proto": "https"}),
    ("allowed host, protocol not allowed for it", {"X-Forwarded-Host": "example.com", "X-Forwarded-Proto": "http"}),
    ("wildcard host, any http(s) protocol", {"X-Forwarded-Host": "a.trusted.test", "X-Forwarded-Proto": "https"}),
    ("wildcard is one level only", {"X-Forwarded-Host": "a.b.trusted.test", "X-Forwarded-Proto": "https"}),
    ("forwarded port not listed is dropped", {"X-Forwarded-Host": "a.trusted.test", "X-Forwarded-Port": "8443"}),
    ("first of several values", {"X-Forwarded-Host": "example.com, evil.test", "X-Forwarded-Proto": "https, http"}),
]


class AstroServer:
    def __init__(self, name, config_extra, port_slot=0):
        self.dir = os.path.join(TMP, "astro-" + name)
        self.port = ASTRO_PORT + port_slot
        self.proc = None
        self.log = ""
        self.extra = config_extra

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    req = Site.req

    def build(self, pages):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(os.path.join(self.dir, "src", "pages", "api"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }, %s };\n" % self.extra)
        for rel, text in pages.items():
            open(os.path.join(self.dir, "src", "pages", rel), "w").write(text)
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
            if self.proc.poll() is not None:
                return False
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


def origin_of(r, port):
    m = re.search(r'<p id="m">([^<]*)</p>', r.text)
    # the Host header carries each server's own port: compare it as <port>
    return "%d %s" % (r.status, (m.group(1) if m else r.text[:60]).replace(":%d" % port, ":<port>"))


def policy(r):
    """directive -> set of sources, from the header or the <meta http-equiv> of the page."""
    v = r.h("content-security-policy")
    if not v:
        m = re.search(r'http-equiv="content-security-policy" content="([^"]*)"', r.text, re.I)
        v = m.group(1) if m else ""
    import html
    out = {}
    for part in html.unescape(v).split(";"):
        bits = part.split()
        if bits:
            out.setdefault(bits[0].lower(), set()).update(bits[1:])
    return out


# The three suites run concurrently under JOBS>1, so each Astro twin needs its own fixed port of the area's 4 fixed
# slots (fixed_port(__name__, 0..2)); sharing one port made twins answer each other's requests (or fail EADDRINUSE).
PORT_SLOTS = {"none": 0, "allowed": 1, "csp": 2}


class SecSuite:
    def __init__(self, key, astro_extra, blood_extra, pages_astro, pages_blood):
        self.key = key
        self.site = Site("rt-sec-" + key, pages_blood, output="server", config_extra=blood_extra)
        self.astro = AstroServer("rt-sec-" + key, astro_extra, PORT_SLOTS.get(key, 0))
        self.pages_astro = pages_astro

    def run(self):
        s, a = self.site, self.astro
        a_ok = a.build(self.pages_astro) and a.start()
        built = s.build()
        started = built and s.start()
        try:
            self.checks(s, a, a_ok and started, "astro up=%s %s | blood %s" % (a_ok, tail(a.log, 200), tail(s.build_log, 400)))
        finally:
            s.stop()
            a.stop()


class OriginSuite(SecSuite):
    def checks(self, s, a, up, why):
        tag = "[%s] " % self.key
        for name, h in ORIGIN_CASES:
            if not up:
                record("rt_security", tag + name, DOC, "same as Astro", False, why)
                continue
            theirs, ours = origin_of(a.req("/o", headers=h), a.port), origin_of(s.req("/o", headers=h), s.port)
            record("rt_security", tag + "Astro.url.origin: " + name, DOC + " (live Astro server)", theirs, ours == theirs, ours,
                   s.dir, "rt/src/forwarded.blood")
        if self.key == "allowed" and up:
            # a form post whose Origin is the trusted forwarded origin passes the origin check; a foreign one does not
            for name, h, want in [("Origin equals the trusted forwarded origin", {"X-Forwarded-Host": "example.com", "X-Forwarded-Proto": "https", "Origin": "https://example.com"}, None),
                                  ("Origin of another site", {"X-Forwarded-Host": "example.com", "X-Forwarded-Proto": "https", "Origin": "https://evil.test"}, None)]:
                hh = dict(h, **{"Content-Type": "application/x-www-form-urlencoded"})
                theirs = a.req("/api/post", method="POST", headers=hh, data="a=1").status
                ours = s.req("/api/post", method="POST", headers=hh, data="a=1").status
                record("rt_security", tag + "checkOrigin through a trusted proxy: " + name, "docs.astro.build/en/reference/configuration-reference/#securitycheckorigin",
                       str(theirs), ours == theirs, str(ours), s.dir, "rt/src/gate.blood forbidden_cross_origin")


class CspSuite(SecSuite):
    def checks(self, s, a, up, why):
        wanted = [("img-src", "https://img.example"), ("script-src", "https://cdn.example"), ("style-src", "https://fonts.example"), ("script-src", "'sha256-AAAA'")]
        if not up:
            record("rt_security", "Astro.csp inserts", CSPDOC, "same as Astro", False, why)
            return
        pa, pb = policy(a.req("/c")), policy(s.req("/c"))
        for d, src in wanted:
            theirs = src in pa.get(d, set())
            ours = src in pb.get(d, set())
            record("rt_security", "Astro.csp insert: %s %s is in the page's policy" % (d, src), CSPDOC + " (live Astro server)",
                   "present" if theirs else "absent", theirs and ours, "present" if ours else "absent: %r" % {k: sorted(v) for k, v in pb.items()},
                   s.dir, "rt/src/ctx.blood csp_insert_*")


def suites():
    pa = {"o.astro": ASTRO_ORIGIN, "api/post.ts": ASTRO_POST}
    pb = {"src/pages/o.bstro": BLOOD_ORIGIN, "src/pages/api/post.blood": BLOOD_POST}
    return [
        OriginSuite("none", "security: { checkOrigin: true }", "", pa, pb),
        OriginSuite("allowed", "security: { allowedDomains: %s }" % ALLOWED_ASTRO, ALLOWED_BLOOD, pa, pb),
        CspSuite("csp", "security: { csp: true }", "        csp: .Some(bloodstro.rt.security.Csp.strict())",
                 {"c.astro": ASTRO_CSP}, {"src/pages/c.bstro": BLOOD_CSP}),
    ]
