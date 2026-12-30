"""compiler: template access to route pattern (ctx.route_pattern vs Astro.routePattern), origin pathname
(ctx.origin_pathname() vs Astro.originPathname), url pathname (ctx.path vs Astro.url.pathname), generator
(ctx.generator() -> "Bloodstro v0.1.1" vs Astro.generator -> "Astro v7.5.3", intentional brand difference) and public
env values, plus secret non-leakage in HTML / client bundles, diffed against a live Astro 7.5.3 node server."""
import html
import os
import re
import subprocess
from lib import *
import _twin

DOC = ("docs.astro.build/en/reference/api-reference/ (#astrourl-astroroutepattern-astrogenator-astrooriginpathname); "
       "astro/dist/assets/internal.js, astro/dist/env/")

CANARY = "sk-live-canary-7f3a9c1e5b2d8460"
PUB_LABEL = "aurora-ctx-pub-7"
PUB_REGION = "eu-test-2"

ASTRO_SCHEMA = """import { envField } from 'astro/config';
"""

ASTRO_EXTRA = (
    ", env: { schema: {\n"
    "  PUBLIC_LABEL: envField.string({ context: 'client', access: 'public' }),\n"
    "  PUBLIC_REGION: envField.string({ context: 'server', access: 'public' }),\n"
    "  PUBLIC_OPT: envField.string({ context: 'client', access: 'public', optional: true }),\n"
    "  SECRET_TOKEN: envField.string({ context: 'server', access: 'secret' }),\n"
    "} }"
)
# NODE_CFG puts %s inside the options object; prepend the envField import via a custom config string.
ASTRO_CFG = (
    "import node from '@astrojs/node';\n" + ASTRO_SCHEMA +
    "export default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }"
    + ASTRO_EXTRA + " };\n"
)

BLOOD_SCHEMA = (
    "        env_schema: [\n"
    '            bloodstro.rt.env.Field { name: "PUBLIC_LABEL", context: "client" },\n'
    '            bloodstro.rt.env.Field { name: "PUBLIC_REGION", context: "server" },\n'
    '            bloodstro.rt.env.Field { name: "PUBLIC_OPT", context: "client", optional: true },\n'
    '            bloodstro.rt.env.Field { name: "SECRET_TOKEN", access: "secret" },\n'
    "        ]"
)

ASTRO_SLUG = """---
export const prerender = false;
---
<p id="m">{Astro.routePattern}|{Astro.originPathname}|{Astro.url.pathname}</p><meta name="gen" content={Astro.generator}><p id="g">{Astro.generator}</p>
"""
BLOOD_SLUG = """---
export prerender = false
---
<p id="m">{ctx.route_pattern}|{ctx.origin_pathname()}|{ctx.path}</p><meta name="gen" content={ctx.generator()}><p id="g">{ctx.generator()}</p>
"""
ASTRO_REST = """---
export const prerender = false;
---
<p id="m">{Astro.routePattern}|{Astro.originPathname}|{Astro.url.pathname}</p><meta name="gen" content={Astro.generator}><p id="g">{Astro.generator}</p>
"""
BLOOD_REST = """---
export prerender = false
---
<p id="m">{ctx.route_pattern}|{ctx.origin_pathname()}|{ctx.path}</p><meta name="gen" content={ctx.generator()}><p id="g">{ctx.generator()}</p>
"""
ASTRO_ABOUT = ASTRO_SLUG
BLOOD_ABOUT = BLOOD_SLUG
ASTRO_RW = """---
export const prerender = false;
return Astro.rewrite('/blog/rewritten');
---
"""
BLOOD_RW = """---
export prerender = false
let _ = ctx.rewrite("/blog/rewritten")
---
"""
ASTRO_ENV_PAGE = """---
export const prerender = false;
import { PUBLIC_LABEL } from 'astro:env/client';
import { PUBLIC_REGION } from 'astro:env/server';
---
<p id="e">{import.meta.env.PUBLIC_LABEL}|{PUBLIC_LABEL}|{PUBLIC_REGION}|{import.meta.env.PUBLIC_OPT ?? 'undefined'}</p>
<script>import { PUBLIC_LABEL } from 'astro:env/client'; globalThis.__pubLabel = PUBLIC_LABEL;</script>
"""
BLOOD_ENV_PAGE = """---
export prerender = false
let lab = ctx.env_str("PUBLIC_LABEL") ?? "undefined"
let reg = ctx.env_str("PUBLIC_REGION") ?? "undefined"
let opt = ctx.env_str("PUBLIC_OPT") ?? "undefined"
---
<p id="e">{lab}|{lab}|{reg}|{opt}</p>
<script>import { PUBLIC_LABEL } from "astro:env/client"; globalThis.__pubLabel = PUBLIC_LABEL;</script>
"""
ASTRO_SEC_EP = """import { getSecret } from 'astro:env/server';
export const prerender = false;
export const GET = () => { const s = getSecret('SECRET_TOKEN') ?? ''; return new Response('sec-len:' + s.length); };
"""
BLOOD_SEC_EP = """namespace site.api.sec

pub const prerender: bool = false

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let n = match ctx.get_secret("SECRET_TOKEN") { .Some(v) => v.len(), .None => 0 }
    http.Response.text(200, "sec-len:${n}")
}
"""

DOTENV = "PUBLIC_LABEL=%s\nPUBLIC_REGION=%s\nSECRET_TOKEN=%s\n" % (PUB_LABEL, PUB_REGION, CANARY)


def field(text, tag_id):
    m = re.search(r'<p id="%s">([^<]*)</p>' % tag_id, text)
    return html.unescape(m.group(1)) if m else None


def gen_meta(text):
    m = re.search(r'<meta name="gen" content="([^"]*)"', text)
    return m.group(1) if m else None


def client_script_bodies(page_text, req):
    out = []
    for src in re.findall(r'<script[^>]*src="([^"]+)"', page_text):
        r = req(src)
        out.append((src, r.status, r.text))
    return out


class CtxFieldsSuite(Suite):
    def __init__(self, site, astro):
        super().__init__(site, "compiler_ctx_fields", "rt/src/ctx.blood, rt/src/server.blood, cli/src/gen.blood")
        self.astro = astro
        self.a_ok = False

    def run(self):
        ENV["SECRET_TOKEN"] = CANARY
        ENV["PUBLIC_LABEL"] = PUB_LABEL
        ENV["PUBLIC_REGION"] = PUB_REGION
        try:
            self.a_ok = self.astro.build() and self.astro.start()
            super().run()
        finally:
            self.site.stop()
            self.astro.stop()
            for k, v in (("SECRET_TOKEN", CANARY), ("PUBLIC_LABEL", PUB_LABEL), ("PUBLIC_REGION", PUB_REGION)):
                if ENV.get(k) == v:
                    ENV.pop(k, None)

    def ready(self):
        return self.a_ok


def suites():
    astro_files = {
        "src/pages/blog/[slug].astro": ASTRO_SLUG,
        "src/pages/docs/[...rest].astro": ASTRO_REST,
        "src/pages/about.astro": ASTRO_ABOUT,
        "src/pages/rw.astro": ASTRO_RW,
        "src/pages/envpage.astro": ASTRO_ENV_PAGE,
        "src/pages/api/sec.ts": ASTRO_SEC_EP,
        ".env": DOTENV,
    }
    blood_files = {
        "src/pages/blog/[slug].bstro": BLOOD_SLUG,
        "src/pages/docs/[...rest].bstro": BLOOD_REST,
        "src/pages/about.bstro": BLOOD_ABOUT,
        "src/pages/rw.bstro": BLOOD_RW,
        "src/pages/envpage.bstro": BLOOD_ENV_PAGE,
        "src/pages/api/sec.blood": BLOOD_SEC_EP,
        ".env": DOTENV,
    }
    aport = fixed_port("compiler_ctx_fields", 0)
    s = Site("compiler-ctx-fields", blood_files, output="server", config_extra=BLOOD_SCHEMA)
    astro = _twin.AstroServer("compiler-ctx-fields", astro_files, aport, config=ASTRO_CFG)
    su = CtxFieldsSuite(s, astro)

    def compare_triple(name, path, expected_pattern=None, expected_origin=None):
        def fn(site):
            if not su.a_ok:
                return False, "Astro twin did not build/start: " + tail(astro.log, 300)
            ar = astro.req(path)
            br = site.req(path)
            at, bt = field(ar.text, "m"), field(br.text, "m")
            ok = ar.status == 200 and br.status == 200 and at is not None and bt == at
            if ok and expected_pattern is not None:
                # Astro 7.5.3 originPathname carries a trailing slash (e.g. /blog/x/) while url.pathname does not;
                # ctx.origin_pathname() matches it byte-for-byte (bt == at above already proved that).
                parts = bt.split("|")
                ok = parts[0] == expected_pattern and parts[1] == (expected_origin or parts[2]) + "/"
            return ok, "astro=%r blood=%r statuses=%d/%d" % (at, bt, ar.status, br.status)
        return fn

    su.t("dynamic [slug]: ctx.route_pattern is /blog/[slug], origin_pathname and ctx.path the concrete pathname",
         DOC, "same <p id=m> triple as Astro.routePattern|Astro.originPathname|Astro.url.pathname",
         compare_triple("slug", "/blog/alpha-123", "/blog/[slug]"))
    su.t("dynamic [slug] with query string: ctx.path excludes query like Astro.url.pathname",
         DOC, "same triple for /blog/two-words?x=1&y=2",
         compare_triple("query", "/blog/two-words?x=1&y=2", "/blog/[slug]"))
    su.t("rest route [...rest]: ctx.route_pattern matches Astro.routePattern (/docs/[...rest])",
         DOC, "same triple with pattern /docs/[...rest]",
         compare_triple("rest", "/docs/guide/getting-started", "/docs/[...rest]"))
    su.t("static route: ctx.route_pattern is /about, matches Astro.routePattern",
         DOC, "same triple /about|/about|/about",
         compare_triple("about", "/about", "/about"))
    su.t("rewrite /rw -> /blog/rewritten: origin_pathname() keeps /rw, route_pattern and path are target's",
         DOC, "same triple /blog/[slug]|/rw/|/blog/rewritten",
         compare_triple("rewrite", "/rw", "/blog/[slug]", "/rw"))

    def generator(s0):
        if not su.a_ok:
            return False, "Astro twin down"
        ar, br = astro.req("/blog/gen-check"), s0.req("/blog/gen-check")
        ag, bg, am, bm = field(ar.text, "g"), field(br.text, "g"), gen_meta(ar.text), gen_meta(br.text)
        # Brand difference is intentional: rt/src/ctx.blood:327 `Bloodstro v0.1.1`, Astro: `Astro v7.5.3`.
        ok = (ag == "Astro v7.5.3" and bg == "Bloodstro v0.1.1"
              and re.match(r"^Bloodstro v[0-9]+\.[0-9]+\.[0-9]+$", bg) is not None
              and am == "Astro v7.5.3" and bm == bg)
        return ok, "astro=%r (meta %r), blood=%r (meta %r)" % (ag, am, bg, bm)
    su.t("ctx.generator() is 'Bloodstro v<version>' (exact v0.1.1, regex-checked) vs Astro 'Astro v7.5.3' brand",
         "rt/src/ctx.blood Ctx.generator; Astro generator 'Astro v' + package.json version (intentional brand difference)",
         "Bloodstro v0.1.1 matching ^Bloodstro v\\d+\\.\\d+\\.\\d+$, Astro 'Astro v7.5.3'", generator)

    def public_env(s0):
        if not su.a_ok:
            return False, "Astro twin down"
        ar, br = astro.req("/envpage"), s0.req("/envpage")
        ae, be = field(ar.text, "e"), field(br.text, "e")
        want = "%s|%s|%s|undefined" % (PUB_LABEL, PUB_LABEL, PUB_REGION)
        ok = ar.status == 200 and br.status == 200 and ae == want and be == want
        return ok, "astro=%r blood=%r (want %r)" % (ae, be, want)
    su.t("public env: ctx.env_str(PUBLIC_*) matches Astro import.meta.env.PUBLIC_* and astro:env/client values",
         DOC, "PUBLIC_LABEL|PUBLIC_LABEL|PUBLIC_REGION|undefined identical on both", public_env)

    def secret_safe(s0):
        if not su.a_ok:
            return False, "Astro twin down"
        leaks = []
        checked_assets = 0
        for path in ("/envpage", "/blog/x", "/about"):
            for label, txt in (("astro", astro.req(path).text), ("blood", s0.req(path).text)):
                if CANARY in txt:
                    leaks.append("%s HTML %s" % (label, path))
        for label, txt in (("astro", astro.req("/envpage").text), ("blood", s0.req("/envpage").text)):
            scripts = client_script_bodies(txt, s0.req if label == "blood" else astro.req)
            for src, st, body in scripts:
                checked_assets += 1
                if CANARY in body:
                    leaks.append("%s script %s" % (label, src))
            if label == "blood":
                envjs = s0.req("/_bs/env-client.js")
                checked_assets += 1
                if CANARY in envjs.text or "SECRET_TOKEN" in envjs.text:
                    leaks.append("blood /_bs/env-client.js")
        adist = os.path.join(astro.dir, "dist", "client")
        for root, _, fs in os.walk(adist):
            for f in fs:
                if f.endswith((".js", ".css", ".html", ".mjs")):
                    checked_assets += 1
                    if CANARY in open(os.path.join(root, f), errors="ignore").read():
                        leaks.append("astro dist file " + f)
        bclient = os.path.join(s0.dir, "dist", "client")
        if not os.path.isdir(bclient):
            bclient = os.path.join(s0.dir, "client")
        for root, _, fs in os.walk(bclient):
            for f in fs:
                if f.endswith((".js", ".css", ".html", ".mjs")):
                    checked_assets += 1
                    if CANARY in open(os.path.join(root, f), errors="ignore").read():
                        leaks.append("blood client file " + f)
        asec = astro.req("/api/sec")
        bsec = s0.req("/api/sec")
        want_sec = "sec-len:%d" % len(CANARY)
        ok = (not leaks and asec.status == 200 and bsec.status == 200
              and asec.text.strip() == want_sec and bsec.text.strip() == want_sec and checked_assets >= 2)
        return ok, "leaks=%s assets_checked=%d secret endpoint astro=%r blood=%r" % (leaks, checked_assets, asec.text, bsec.text)
    su.t("secret env: absent from HTML/client bundles on both sides, yet readable by the server (getSecret/get_secret)",
         DOC, "0 leaks and sec-len=%d on both runtime secret endpoints" % len(CANARY), secret_safe)

    def reject_read(method, key, reason, markup):
        def check(_):
            rel = "src/pages/rejected.bstro"
            bad = Site("compiler-ctx-reject-" + method, {rel: markup}, config_extra=BLOOD_SCHEMA)
            bad.generate()
            p = subprocess.run([BIN, "sync"], cwd=bad.dir, env=ENV, capture_output=True, text=True, timeout=60)
            log = p.stdout + p.stderr
            ok = p.returncode != 0 and rel + ":3:" in log and reason in log and key in log and CANARY not in log
            return ok, log[-500:]
        su.t("reject " + method + " read of " + key + " in a template", DOC,
             "sync reports the .bstro source line and field name", check)

    reject_read("env_str", "SECRET_TOKEN", "secret env field",
                '---\nlet n = 1\nlet v = ctx.env_str("SECRET_TOKEN")\n---\n<p>{n}</p>')
    reject_read("env_int", "UNKNOWN", "unknown env field",
                '<main>\n<h1>Test</h1>\n<p>{ctx.env_int("UNKNOWN") ?? 0}</p>\n</main>')
    reject_read("get_secret", "SECRET_TOKEN", "secret env field",
                '<main>\n<h1>Test</h1>\n<p title={ctx.get_secret("SECRET_TOKEN") ?? ""}>Demo</p>\n</main>')

    return [su]
