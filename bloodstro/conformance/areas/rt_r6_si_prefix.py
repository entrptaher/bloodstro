"""rt: U2 `serverIslands.routePrefix` mount — custom prefix on both the page's island URLs and the endpoint, the old
default prefix no longer serving islands, missing/bad requests under the custom prefix matching live Astro 7.5.3,
and i18n prefix-always routing leaving the custom island prefix alone."""
import atexit, os, re, shutil, signal, socket, subprocess, time
from lib import *

REF = ("astro/dist/core/config/schemas/base.js:57 (serverIslands.routePrefix); "
       "astro/dist/core/server-islands/endpoint.js getServerIslandRoute(prefix) = `${prefix}[name]`; "
       "astro/dist/i18n/router.js shouldSkipProcessing skips serverIslandRoutePrefix")

PREFIX = "/app1/_internal-islands/"

CARD_B = """---
struct Props { title: str, n: u64 }
let { title, n } = props
---
<div class="card">{title}-{n}</div>
"""
PAGE_B = """---
import Card from "../components/Card.bstro"
export prerender = false
---
<html><body><h1>en page</h1><Card server:defer title="Secret Island" n={5}><p slot="fallback">loading</p></Card></body></html>
"""
CARD_A = '<div class="card">{Astro.props.title}-{Astro.props.n}</div>\n'
PAGE_A = """---
import Card from '../components/Card.astro';
export const prerender = false;
---
<html><body><h1>en page</h1><Card server:defer title="Secret Island" n={5}><p slot="fallback">loading</p></Card></body></html>
"""


class AstroCustomPrefix:
    def __init__(self, port):
        self.dir = os.path.join(TMP, "astro-rt-r6-si-prefix")
        self.port = port
        self.proc = None
        self.log = ""

    req = Site.req

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    def ensure(self):
        if self.proc is not None:
            return self.proc.poll() is None
        shutil.rmtree(self.dir, ignore_errors=True)
        for d in ["src/pages", "src/components"]:
            os.makedirs(os.path.join(self.dir, d), exist_ok=True)
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\n"
            "export default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false },\n"
            "  i18n: { defaultLocale: 'en', locales: ['en', 'fr'], routing: { prefixDefaultLocale: true, redirectToDefaultLocale: true } },\n"
            "  serverIslands: { routePrefix: '%s' } };\n" % PREFIX)
        open(os.path.join(self.dir, "src/components/Card.astro"), "w").write(CARD_A)
        open(os.path.join(self.dir, "src/pages/en.astro"), "w").write(PAGE_A)
        open(os.path.join(self.dir, "src/pages/index.astro"), "w").write("<h1>home</h1>\n")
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


ASTRO = None


def get_astro():
    global ASTRO
    if ASTRO is None:
        ASTRO = AstroCustomPrefix(fixed_port(__name__, 0))
        atexit.register(ASTRO.stop)
    return ASTRO


def astro_island_urls(html):
    html = html.replace("\\u0026", "&").replace("&amp;", "&").replace("\\/", "/")
    return sorted(set(re.findall(r'["\'](/app1/_internal-islands/[^"\'<>\\?]+(?:\?[^"\'<>\\]+)?)["\']', html)))


def suites():
    extra = (
        '        server_islands_route_prefix: "app1/_internal-islands"\n'
        '        i18n: bloodstro.rt.i18n.I18n {\n'
        '            default_locale: "en"\n'
        '            locales: [bloodstro.rt.i18n.Locale { path: "en", codes: ["en"] }, bloodstro.rt.i18n.Locale { path: "fr", codes: ["fr"] }]\n'
        '            prefix_default_locale: true\n'
        '            redirect_to_default_locale: true\n'
        '        }'
    )
    s = Site("rt-r6-si-prefix", {"src/components/Card.bstro": CARD_B, "src/pages/en.bstro": PAGE_B, "src/pages/index.bstro": "<h1>home</h1>\n"}, output="server", config_extra=extra)
    su = Suite(s, "rt_r6_si_prefix", "rt/src/config.blood server_islands_route_prefix, rt/src/server_islands.blood, rt/src/gate.blood")
    A = get_astro()

    def ready(s):
        if not A.ensure():
            return False, "Astro server failed: " + A.log[-300:]
        return True, ""

    def page_url(s):
        ok, msg = ready(s)
        if not ok:
            return ok, msg
        ar = A.req("/en/")
        br = s.req("/en/")
        bh = br.text
        ah = ar.text
        b_urls = re.findall(r'__bsSI\(document\.currentScript,"([^"]+)"\)', bh)
        a_urls = astro_island_urls(ah)
        ok = (br.status == 200 and ar.status == 200 and len(b_urls) == 1 and len(a_urls) >= 1
              and b_urls[0].startswith(PREFIX + "Card?p=")
              and all(u.startswith(PREFIX) for u in a_urls)
              and "Secret Island" not in bh and "Secret Island" not in ah
              and "loading" in bh and "loading" in ah)
        return ok, "b_status=%d a_status=%d b_urls=%s a_urls_n=%d" % (br.status, ar.status, b_urls, len(a_urls))
    su.t("page emits island URLs under custom routePrefix (normalized from missing slashes) and hides props",
         REF, "both pages reference /app1/_internal-islands/ and render the fallback", page_url)

    def render(s):
        ok, msg = ready(s)
        if not ok:
            return ok, msg
        bu = re.findall(r'__bsSI\(document\.currentScript,"([^"]+)"\)', s.req("/en/").text)
        au = astro_island_urls(A.req("/en/").text)
        if not bu or not au:
            return False, "missing island urls b=%s a=%s" % (bu, au[:1])
        au_get = [u for u in au if "?" in u]
        br = s.req(bu[0])
        ar = A.req(au_get[0]) if au_get else A.req("/_server-islands-only-missing")
        want = "Secret Island-5"
        return (br.status == 200 and ar.status == 200 and want in br.text and want in ar.text), \
            "b=%d %r a=%d %r" % (br.status, br.text[:100], ar.status, ar.text[:100])
    su.t("island endpoint at the custom prefix renders the component with its sealed props on both",
         REF, "200 with 'Secret Island-5' from both custom-prefix island endpoints", render)

    def old_prefix(s):
        ok, msg = ready(s)
        if not ok:
            return ok, msg
        br = s.req("/_server-islands/Card?p=abc")
        ar = A.req("/_server-islands/Card?p=abc")
        return br.status == 404 and ar.status == 404, "b=%d a=%d" % (br.status, ar.status)
    su.t("old default /_server-islands path no longer serves islands when routePrefix is customized",
         REF, "404 on both Bloodstro and Astro", old_prefix)

    def missing_params(s):
        ok, msg = ready(s)
        if not ok:
            return ok, msg
        br = s.req(PREFIX + "Card")
        ar = A.req(PREFIX + "Card")
        return br.status == 400 and ar.status == 400, "b=%d a=%d" % (br.status, ar.status)
    su.t("custom prefix GET without params is 400 (i18n prefix-always does not turn it into 404)",
         REF, "400 on both Bloodstro and Astro", missing_params)
    return [su]
