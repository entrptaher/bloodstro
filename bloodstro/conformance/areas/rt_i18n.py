"""rt: i18n routing and astro:i18n helpers, diffed against a live Astro 7.5.3 server (@astrojs/node) with the same config."""
import os, re, shutil, subprocess, time, socket, signal
from lib import *

DOC = "docs.astro.build/en/guides/internationalization/"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))

# ---------------------------------------------------------------- the two configurations

CONFIGS = {
    "a": dict(
        astro="{ defaultLocale: 'en', locales: ['en', 'fr', { path: 'spanish', codes: ['es', 'es-AR'] }], "
              "fallback: { fr: 'en' }, routing: { prefixDefaultLocale: false } }",
        blood=("        i18n: bloodstro.rt.i18n.I18n {\n"
               "            default_locale: \"en\"\n"
               "            locales: [bloodstro.rt.i18n.Locale { path: \"en\", codes: [\"en\"] }, bloodstro.rt.i18n.Locale { path: \"fr\", codes: [\"fr\"] }, bloodstro.rt.i18n.Locale { path: \"spanish\", codes: [\"es\", \"es-AR\"] }]\n"
               "            fallback: [bloodstro.rt.i18n.Fallback { locale: \"fr\", to: \"en\" }]\n"
               "        }"),
        pages=["index", "about", "fr/index", "spanish/index", "spanish/about"],
        paths=["/", "/about", "/fr", "/fr/", "/fr/about", "/fr/about?q=1", "/fr/missing", "/spanish", "/spanish/about", "/en", "/en/about",
               "/es", "/de/about", "/spanish/nope"],
    ),
    "b": dict(
        astro="{ defaultLocale: 'en', locales: ['en', 'fr', { path: 'spanish', codes: ['es', 'es-AR'] }], "
              "fallback: { fr: 'en' }, routing: { prefixDefaultLocale: true, redirectToDefaultLocale: true, fallbackType: 'rewrite' } }",
        blood=("        i18n: bloodstro.rt.i18n.I18n {\n"
               "            default_locale: \"en\"\n"
               "            locales: [bloodstro.rt.i18n.Locale { path: \"en\", codes: [\"en\"] }, bloodstro.rt.i18n.Locale { path: \"fr\", codes: [\"fr\"] }, bloodstro.rt.i18n.Locale { path: \"spanish\", codes: [\"es\", \"es-AR\"] }]\n"
               "            fallback: [bloodstro.rt.i18n.Fallback { locale: \"fr\", to: \"en\" }]\n"
               "            prefix_default_locale: true\n"
               "            redirect_to_default_locale: true\n"
               "            fallback_rewrite: true\n"
               "        }"),
        pages=["index", "en/index", "en/about", "fr/index", "spanish/index"],
        # "/fr" is left out: Astro 7.5.3 serves en/index there although src/pages/fr/index exists (its fallback route
        # for en/index wins over fr/index when fallbackType is "rewrite"); the docs say a fallback applies only to
        # missing pages, which is what Bloodstro does ("/fr" check below)
        paths=["/", "/about", "/en", "/en/", "/en/about", "/fr/about", "/fr/about?x=1", "/spanish", "/spanish/about", "/de"],
    ),
}

# helper calls: (label, astro expression, blood expression)
HELPERS = [
    ("rel fr about", "getRelativeLocaleUrl('fr', 'about')", 'ctx.locale_url("fr", "about")'),
    ("rel en root", "getRelativeLocaleUrl('en')", 'ctx.locale_url("en", "")'),
    ("rel es x/", "getRelativeLocaleUrl('es', '/x/')", 'ctx.locale_url("es", "/x/")'),
    ("rel es-AR", "getRelativeLocaleUrl('es-AR', 'y')", 'ctx.locale_url("es-AR", "y")'),
    ("abs fr about", "getAbsoluteLocaleUrl('fr', '/about')", 'ctx.locale_absolute_url("fr", "/about")'),
    ("abs en", "getAbsoluteLocaleUrl('en', '')", 'ctx.locale_absolute_url("en", "")'),
    ("path es-AR", "getPathByLocale('es-AR')", 'ctx.path_by_locale("es-AR")'),
    ("path fr", "getPathByLocale('fr')", 'ctx.path_by_locale("fr")'),
    ("locale spanish", "getLocaleByPath('spanish')", 'ctx.locale_by_path("spanish")'),
    ("locale fr", "getLocaleByPath('fr')", 'ctx.locale_by_path("fr")'),
    ("list a", "getRelativeLocaleUrlList('/a').join(',')", 'std.text.join(ctx.locale_urls("/a"), ",")'),
    ("abslist a", "getAbsoluteLocaleUrlList('a').join(',')", 'std.text.join(ctx.locale_absolute_urls("a"), ",")'),
    ("current", "ctx.currentLocale ?? '-'", "ctx.current_locale()"),
    ("preferred", "ctx.preferredLocale ?? '-'", 'ctx.preferred_locale() ?? "-"'),
    ("preferred list", "ctx.preferredLocaleList.join(',')", 'std.text.join(ctx.preferred_locales(), ",")'),
]
ACCEPTS = ["es-AR,fr;q=0.8", "fr-CH, de;q=0.9, en;q=0.5", "*", "de", "en-US,en;q=0.9,es;q=0.1"]


def astro_page(pid):
    return ("---\nexport const prerender = false;\n---\n<p id=\"m\">%s|{Astro.currentLocale}</p>\n" % pid)


def blood_page(pid):
    return ("---\nexport prerender = false\n---\n<p id=\"m\">%s|{ctx.current_locale()}</p>\n" % pid)


def astro_helpers():
    imp = ("import { getRelativeLocaleUrl, getAbsoluteLocaleUrl, getPathByLocale, getLocaleByPath, "
           "getRelativeLocaleUrlList, getAbsoluteLocaleUrlList } from 'astro:i18n';\n")
    lines = " + '\\n' + ".join("'%s=' + (%s)" % (l, a) for l, a, _ in HELPERS)
    return imp + "export const prerender = false;\nexport const GET = (ctx) => new Response(%s);\n" % lines


def blood_helpers(ns):
    body = "\\n".join("%s=${%s}" % (l, b.replace('"', '\\"') if False else b) for l, _, b in HELPERS)
    return ("namespace site.%s\n\npub const prerender: bool = false\n\n"
            "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
            "    http.Response.text(200, \"%s\")\n}\n" % (ns, body))


# ---------------------------------------------------------------- the Astro side

class AstroServer:
    def __init__(self, name, cfg):
        self.dir = os.path.join(TMP, "astro-" + name)
        self.cfg = cfg
        self.port = ASTRO_PORT
        self.proc = None
        self.log = ""

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    def build(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(os.path.join(self.dir, "src", "pages", "api"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nexport default { site: 'https://fixture.test', output: 'server', "
            "adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }, i18n: %s };\n" % self.cfg["astro"])
        for pid in self.cfg["pages"]:
            p = os.path.join(self.dir, "src", "pages", pid + ".astro")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(astro_page(pid))
        open(os.path.join(self.dir, "src", "pages", "api", "h.ts"), "w").write(astro_helpers())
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
        env = dict(ENV, HOST="127.0.0.1", PORT=str(self.port))
        self.logf = open(os.path.join(self.dir, "server.log"), "w")
        self.proc = subprocess.Popen(["node", "dist/server/entry.mjs"], cwd=self.dir, env=env, stdout=self.logf,
                                     stderr=subprocess.STDOUT, start_new_session=True)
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

    req = Site.req


def outcome(r):
    """What a visitor sees: status, redirect target, page marker (or 404)."""
    m = re.search(r'<p id="m">([^<]*)</p>', r.text)
    loc = r.h("location")
    return "%d %s %s" % (r.status, loc or "-", m.group(1) if m else ("body" if r.status == 200 else "-"))


class I18nSuite:
    """Runs one config on both servers and records one result per path / helper."""

    def __init__(self, key):
        self.key = key
        cfg = CONFIGS[key]
        files = {"src/pages/%s.bstro" % p: blood_page(p) for p in cfg["pages"]}
        files["src/pages/api/h.blood"] = blood_helpers("api.h")
        self.site = Site("rt-i18n-" + key, files, output="server", config_extra=cfg["blood"])
        self.astro = AstroServer("rt-i18n-" + key, cfg)

    def run(self):
        area = "rt_i18n"
        tag = "[%s] " % self.key
        cfg = CONFIGS[self.key]
        s, a = self.site, self.astro
        a_ok = a.build() and a.start()
        built = s.build()
        started = built and s.start()
        try:
            names = []
            for p in cfg["paths"]:
                name = tag + "GET " + p
                names.append(name)
                if not (a_ok and started):
                    record(area, name, DOC, "same as Astro", False,
                           "astro up=%s (%s) blood built=%s started=%s %s" % (a_ok, tail(a.log, 200), built, started, tail(s.build_log, 300)))
                    continue
                ours, theirs = outcome(s.req(p)), outcome(a.req(p))
                record(area, name, DOC + " (live Astro server, same config)", theirs, ours == theirs, ours,
                       "fixture %s port %d vs astro %s" % (s.dir, s.port, a.dir), "rt/src/gate.blood State.gate, rt/src/x_i18n.blood")
            if self.key == "b" and started:
                r = s.req("/fr")
                record(area, tag + "GET /fr serves the existing fr page (docs: fallback is for missing pages)", DOC + "#fallback",
                       "200 - fr/index|fr", outcome(r) == "200 - fr/index|fr", outcome(r))
            for acc in ACCEPTS:
                for path in ["/api/h"]:
                    name = tag + "helpers with Accept-Language: %s" % acc
                    if not (a_ok and started):
                        record(area, name, DOC, "same as Astro", False, "servers not up")
                        continue
                    h = {"Accept-Language": acc}
                    ours = s.req(path, headers=h).text.strip().split("\n")
                    theirs = a.req(path, headers=h).text.strip().split("\n")
                    diff = [(o, t) for o, t in zip(ours, theirs) if o != t]
                    if len(ours) != len(theirs):
                        diff.append(("%d lines" % len(ours), "%d lines" % len(theirs)))
                    record(area, name, "docs.astro.build/en/reference/modules/astro-i18n/ (live Astro server)",
                           "every helper equal", not diff, "diffs (ours, astro): %r" % diff[:6] if diff else "equal: %r" % ours[:3],
                           "", "rt/src/x_i18n.blood, rt/src/ctx.blood")
        finally:
            s.stop()
            a.stop()


def suites():
    return [I18nSuite("a"), I18nSuite("b")]
