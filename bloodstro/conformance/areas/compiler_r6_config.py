"""Compiler + jsbundle: `astro:config/client` and `astro:config/server` virtual modules (U15).
Compared against a live Astro 7.5.3 `@astrojs/node` server for frontmatter/template values and by executing the
bundled client `<script>` output of both sites in Node (Astro Vite build vs Bloodstro jsbundle). Also checks
Astro's ServerOnlyModule failure when a client script imports `astro:config/server`."""
import json, os, re, shutil, subprocess, tempfile
from pathlib import Path
from urllib.parse import urljoin
from lib import *
import rt_headers

AREA = "compiler_r6_config"
DOC = "docs.astro.build/en/reference/modules/astro-config/ + astro/dist/manifest/virtual-module.js"
SUSPECT = "cli/src/configvirtual.blood, assetimport.blood, jsbundle.blood"

ASTRO_CFG = """import node from '@astrojs/node';
export default {
  site: 'https://fixture.test', base: '/docs', trailingSlash: 'always', compressHTML: true,
  output: 'server', adapter: node({mode:'standalone'}), devToolbar: {enabled:false},
  publicDir: './public files', cacheDir: './cache/config', srcDir: './app',
  serverIslands: {routePrefix:'/api/islands/'},
  i18n: {defaultLocale:'en', locales:['en','fr',{path:'es',codes:['es','es-MX']}],
         fallback:{fr:'en'}, routing:{prefixDefaultLocale:false, fallbackType:'rewrite'}},
  image: {layout:'constrained', objectFit:'contain', objectPosition:'left top'}
};
"""

BLOOD_EXTRA = """        public_dir: "public files"
        cache_dir: "cache/config"
        src_dir: "app"
        server_islands_route_prefix: "/api/islands/"
        i18n: bloodstro.rt.i18n.I18n {
            default_locale: "en"
            locales: [bloodstro.rt.i18n.Locale { path: "en", codes: ["en"] },
                      bloodstro.rt.i18n.Locale { path: "fr", codes: ["fr"] },
                      bloodstro.rt.i18n.Locale { path: "es", codes: ["es", "es-MX"] }]
            fallback: [bloodstro.rt.i18n.Fallback { locale: "fr", to: "en" }]
            fallback_rewrite: true
        }"""

BLOOD_IMAGE = """
pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {
    bloodstro.extras.imgsvc.ImageConfig { layout: "constrained", object_fit: "contain", object_position: "left top" }
}
"""

# The same page reads both modules. Blood exposes locale paths and typed aliases separately.
DETAILS = """import { i18n, image } from "astro:config/client"
import { i18n as lang, image as img, build, root, srcDir, publicDir, outDir, cacheDir } from "astro:config/server"
---
<html><body>
<p id="dirs">{root}|{srcDir}|{publicDir}|{outDir}|{cacheDir}|{build.server}|{build.client}</p>
<p id="img">{image.layout}|{image.objectFit}|{image.objectPosition}|{img.layout}|{img.objectFit}|{img.objectPosition}</p>
<p id="lang">{i18n.defaultLocale}|{i18n.locales[1]}|{i18n.locales[2].codes[1]}|{lang.defaultLocale}|{lang.locales[2].path}|{lang.fallback.fr}|{lang.routing.fallbackType}|{String(lang.routing.prefixDefaultLocale)}|{String(lang.routing.redirectToDefaultLocale)}</p>
<script>
import { i18n, image } from "astro:config/client"
console.log(JSON.stringify([i18n, image]))
</script>
</body></html>
"""
ASTRO_DETAILS = "---\nexport const prerender = false;\n" + DETAILS
BLOOD_DETAILS = ("---\nexport prerender = false\n" + DETAILS
                 .replace("i18n.locales[2]", "i18n.localeDetails[2]").replace("lang.locales[2].path", "lang.locales[2]")
                 .replace("lang.fallback.fr", "lang.fallback[0].to")
                 .replace("String(lang.routing.prefixDefaultLocale)", "lang.routing.prefixDefaultLocale")
                 .replace("String(lang.routing.redirectToDefaultLocale)", "lang.routing.redirectToDefaultLocale"))

TPL_A = """---
export const prerender = false;
import { site, base, trailingSlash, compressHTML, serverIslandRoutePrefix, build } from 'astro:config/client';
import { site as ssite, base as sbase, trailingSlash as strail, build as sbuild } from 'astro:config/server';
---
<html><body><p id="c">{site}|{base}|{trailingSlash}|{String(compressHTML)}|{serverIslandRoutePrefix}|{build.format}</p><p id="s">{ssite}|{sbase}|{strail}|{sbuild.format}</p></body></html>
"""
TPL_B = """---
export prerender = false
import { site, base, trailingSlash, compressHTML, serverIslandRoutePrefix, build } from "astro:config/client"
import { site as ssite, base as sbase, trailingSlash as strail, build as sbuild } from "astro:config/server"
---
<html><body><p id="c">{site}|{base}|{trailingSlash}|{compressHTML}|{serverIslandRoutePrefix}|{build.format}</p><p id="s">{ssite}|{sbase}|{strail}|{sbuild.format}</p></body></html>
"""
SCRIPT_BODY = """import { base, trailingSlash, site, compressHTML, serverIslandRoutePrefix } from "astro:config/client"
import { format } from "../scripts/cfghelper.js"
console.log("cfg", base, trailingSlash, site, compressHTML, format, serverIslandRoutePrefix)
"""
ASTRO_SCRIPT = "---\nexport const prerender = false;\n---\n<html><body><script>\n" + SCRIPT_BODY.replace('import { format } from "../scripts/cfghelper.js"', 'import { format } from "../scripts/cfghelper.ts"') + "\n</script></body></html>\n"
BLOOD_SCRIPT = "---\nexport prerender = false\n---\n<html><body><script>\n" + SCRIPT_BODY + "\n</script></body></html>\n"
HELPER_TS = 'import { build } from "astro:config/client"\nexport const format = build.format\n'
BLOOD_HELPER = 'import { build } from "astro:config/client"\nexport const format = build.format\n'

ASTR_FILES = {
    "app/pages/details.astro": ASTRO_DETAILS,
    "app/pages/cfg.astro": TPL_A,
    "app/pages/script.astro": ASTRO_SCRIPT,
    "app/scripts/cfghelper.ts": HELPER_TS,
}
BLOOD_FILES = {
    "app/pages/details.bstro": BLOOD_DETAILS,
    "app/pages/cfg.bstro": TPL_B,
    "app/pages/script.bstro": BLOOD_SCRIPT,
    "app/scripts/cfghelper.js": BLOOD_HELPER,
}

EXPECT_C = "https://fixture.test|/docs/|always|true|/api/islands/|directory"
EXPECT_S = "https://fixture.test|/docs/|always|directory"
EXPECT_CONSOLE = "cfg /docs/ always https://fixture.test true directory /api/islands/"


class _AstroCfgServer(rt_headers.AstroServer):
    def __init__(self, port):
        super().__init__()
        self.dir = os.path.join(TMP, "astro-r6-config")
        self.port = port

    def get(self, path):
        return self.req(path)

    def build(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(self.dir)
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(ASTRO_CFG)
        for rel, text in ASTR_FILES.items():
            p = os.path.join(self.dir, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(text)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.dir, env=ENV, capture_output=True, text=True, timeout=600)
        self.log = r.stdout + r.stderr
        return r.returncode == 0


def module_script_urls(html):
    urls = []
    for tag in re.findall(r'<script\b[^>]*>', html):
        if 'type="module"' in tag or "type='module'" in tag:
            m = re.search(r'\bsrc="([^"]+)"', tag)
            if m:
                urls.append(m.group(1))
    return urls


def inline_module_bodies(html):
    out = []
    for tag, body in re.findall(r"(<script\b[^>]*type=\"module\"[^>]*>)(.*?)</script>", html, re.S):
        if "src=" not in tag and body.strip():
            out.append(body.strip())
    return out


def run_script_over_http(get, html, page_url="/"):
    """Fetch module script graph (external src and Astro-inlined module scripts) over HTTP, run entries with node."""
    entries_u = [urljoin("/", u).split("?", 1)[0] for u in module_script_urls(html)]
    todo = list(entries_u)
    seen = set()
    root = tempfile.mkdtemp(prefix="cfgscript")
    inline_files = []
    try:
        open(os.path.join(root, "package.json"), "w").write('{"type":"module"}')
        for i, code in enumerate(inline_module_bodies(html)):
            fn = "__inline_%d.mjs" % i
            inline_files.append(fn)
            open(os.path.join(root, fn), "w").write(code)
            for m in re.findall(r'(?:from|import)\s*["\'](\.[^"\']+|/[^/][^"\']*)["\']', code):
                nu = urljoin(page_url, m)
                if nu not in seen and nu not in todo:
                    todo.append(nu)
        while todo:
            u = todo.pop(0)
            if u in seen:
                continue
            seen.add(u)
            path = u.split("?", 1)[0]
            r = get(path)
            if r.status != 200:
                return False, "script %s -> %d" % (u, r.status)
            local = os.path.join(root, path.lstrip("/"))
            os.makedirs(os.path.dirname(local), exist_ok=True)
            open(local, "w").write(r.text)
            for m in re.findall(r'(?:from|import)\s*["\'](\.[^"\']+|/[^/][^"\']*)["\']', r.text):
                nu = urljoin(u, m)
                if nu not in seen and nu not in todo:
                    todo.append(nu)
        out = ""
        for lp in sorted(set(entries_u)) + inline_files:
            fp = os.path.join(root, lp.lstrip("/")) if not lp.startswith("__inline_") else os.path.join(root, lp)
            r = subprocess.run(["node", fp], capture_output=True, text=True, timeout=30)
            out += r.stdout + r.stderr
        return True, out.strip()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def suites():
    s = Site("r6-config", dict(BLOOD_FILES), output="server", base="/docs", trailing="Always", config_extra=BLOOD_EXTRA)
    s.files["bloodstro.config.blood"] = s.config_text() + BLOOD_IMAGE
    tw = _AstroCfgServer(fixed_port(__name__, 0))
    su = Suite(s, AREA, SUSPECT)
    state = {"a_ok": False, "a_log": ""}
    orig_run = su.run

    def run_all():
        state["a_ok"] = tw.build() and tw.start()
        state["a_log"] = tail(tw.log, 600)
        try:
            orig_run()
        finally:
            tw.stop()
    su.run = run_all

    def guard(fn):
        def wrapped(site):
            if not state["a_ok"]:
                return False, "Astro SSR twin did not build/start: " + state["a_log"]
            return fn(site)
        return wrapped

    def p_text(h, pid):
        m = re.search(r'<p id="%s">(.*?)</p>' % pid, h, re.S)
        return m.group(1).strip() if m else None

    def t_front(site):
        ra, rb = tw.get("/docs/cfg/"), site.get("/docs/cfg/")
        ca, cb = p_text(ra.text, "c"), p_text(rb.text, "c")
        sa, sb = p_text(ra.text, "s"), p_text(rb.text, "s")
        ok = (ra.status == 200 and rb.status == 200 and ca == cb == EXPECT_C and sa == sb == EXPECT_S)
        return ok, "c: %r vs %r; s: %r vs %r" % (ca, cb, sa, sb)
    su.t("templates reading astro:config/client and astro:config/server equal Astro",
         DOC, "client %r and server %r values equal on both" % (EXPECT_C, EXPECT_S), guard(t_front))

    def t_script(site):
        ra, rb = tw.get("/docs/script/"), site.get("/docs/script/")
        oka, oa = run_script_over_http(tw.get, ra.text, "/docs/script/")
        okb, ob = run_script_over_http(site.get, rb.text, "/docs/script/")
        ok = oka and okb and oa == ob == EXPECT_CONSOLE
        return ok, "astro=%r (%s) bloodstro=%r (%s)" % (oa, oka, ob, okb)
    su.t("hoisted script importing astro:config/client prints the same values as Astro's built script",
         DOC, "node output %r on both" % EXPECT_CONSOLE, guard(t_script))

    def compare_detail(site, key, expected):
        a, b = tw.get("/docs/details/"), site.get("/docs/details/")
        av, bv = p_text(a.text, key), p_text(b.text, key)
        return (a.status == b.status == 200 and av == bv == expected), "astro=%r bloodstro=%r" % (av, bv)

    su.t("templates read locale paths, aliases, fallback map and routing in both modules", DOC,
         "default en, es-MX alias, fallback rewrite, prefix off and redirect on",
         guard(lambda site: compare_detail(site, "lang", "en|fr|es-MX|en|es|en|rewrite|false|true")))
    su.t("image layout, fit and position in client and server modules equal Astro", DOC,
         "constrained, contain, left top on both modules",
         guard(lambda site: compare_detail(site, "img", "constrained|contain|left top|constrained|contain|left top")))

    def t_dirs(site):
        checks = []
        for app in (tw, site):
            r = app.get("/docs/details/")
            got = p_text(r.text, "dirs")
            # The projects have different absolute roots. Compare each URL to its own fixture path.
            base = Path(app.dir).resolve().as_uri() + "/"
            expected = "|".join(base + p for p in ("", "app/", "public%20files/", "dist/", "cache/config/",
                                                    "dist/server/", "dist/client/"))
            checks.append((r.status == 200 and got == expected, got))
        return all(ok for ok, _ in checks), repr(checks)
    su.t("server module directory exports are absolute file URLs with escaped spaces", DOC,
         "root, srcDir, publicDir, outDir, cacheDir, build.server and build.client match the two project roots",
         guard(t_dirs))

    def t_client_details(site):
        values = []
        for app in (tw, site):
            r = app.get("/docs/details/")
            ok, text = run_script_over_http(app.get, r.text, "/docs/details/")
            if r.status != 200 or not ok:
                return False, "status=%d script=%r" % (r.status, text)
            try:
                values.append(json.loads(text))
            except ValueError:
                return False, "invalid config JSON: %r" % text[:500]
        expected = [{"defaultLocale": "en", "locales": ["en", "fr", {"path": "es", "codes": ["es", "es-MX"]}],
                     "routing": {"prefixDefaultLocale": False, "redirectToDefaultLocale": True, "fallbackType": "rewrite"},
                     "fallback": {"fr": "en"}},
                    {"objectFit": "contain", "objectPosition": "left top", "layout": "constrained"}]
        return values[0] == values[1] == expected, repr(values)
    su.t("bundled client module serializes i18n and image exactly like Astro", DOC,
         "compare the parsed browser module output, including omitted domains", guard(t_client_details))

    def t_srv_client(_site):
        bad_files = {"src/pages/index.bstro": "<script>import { site } from \"astro:config/server\"\nconsole.log(site)</script><p>x</p>"}
        bs = Site("cconfig-srvclient", bad_files, output="static")
        bb = bs.build()
        bs_log = bs.build_log
        # Astro must refuse the same client script too (ServerOnlyModule)
        d = os.path.join(TMP, "astro-cconfig-srvbad")
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(os.path.join(d, "src", "pages"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
        open(os.path.join(d, "package.json"), "w").write('{"name":"bad","type":"module"}')
        open(os.path.join(d, "astro.config.mjs"), "w").write("export default { devToolbar: { enabled: false } };\n")
        open(os.path.join(d, "src/pages/index.astro"), "w").write("<script>import { site } from 'astro:config/server'; console.log(site);</script><p>x</p>\n")
        ar = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
        alog = ar.stdout + ar.stderr
        ok_b = (not bb) and 'The "astro:config/server" module is only available server-side.' in bs_log
        ok_a = (ar.returncode != 0) and ("only available server-side" in alog or "astro:config/server" in alog)
        return ok_b and ok_a, "bs failed=%s msg=%s; astro rc=%d" % (not bb, ok_b, ar.returncode)
    su.t("a client script importing astro:config/server fails both builds (ServerOnlyModule)",
         "astro:config/server is server-only (ServerOnlyModule)", "Bloodstro exact message; Astro build error", t_srv_client)

    def t_bad_export(_site):
        bad = {"src/pages/index.bstro": "---\nimport { notAConfigKey } from \"astro:config/client\"\n---\n<p>{notAConfigKey}</p>"}
        bs = Site("cconfig-badexp", bad, output="static")
        bb = bs.build()
        return (not bb) and "notAConfigKey" in bs.build_log, "built=%s log=%s" % (bb, tail(bs.build_log, 200))
    su.t("frontmatter import of a non-existent astro:config export fails the build naming the export",
         "ES module named export checking", "build fails and names notAConfigKey", t_bad_export)

    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
