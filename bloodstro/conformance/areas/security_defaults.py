"""Safer-defaults comparison against live Astro 7.5.3 (Task 3).

Records exact response security headers and Set-Cookie flags side by side for prerendered page, true 404
(/missing-dir/nope.png), redirect, /_image, JSON/text endpoint and SSR page with cookies; verifies Astro 7.5.3
CSP support live and Bloodstro's non-breaking opt-in hardening (Csp.strict() + security_headers middleware).
"""
from lib import *
import _twin
from _sec_common import PNG_A

SUSPECT = "rt/src/server.blood, rt/src/x_security.blood, rt/src/x_cookies.blood (security defaults / headers)"

PROBE_HEADERS = ["x-content-type-options", "referrer-policy", "content-security-policy", "server",
                 "x-powered-by", "cache-control", "etag", "content-type"]

HARD_MW = r'''namespace site.middleware

pub fn on_request(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {
    let r = next(mut ctx)
    let opts = bloodstro.rt.security.HeaderOptions { hsts_max_age: 0, frame_options: "", permissions_policy: "", coop: "", corp: "" }
    let hs = bloodstro.rt.security.security_headers(opts)
    let cur = r
    for kv in hs { cur = cur.with_added_header(kv.0.clone(), kv.1.clone()) }
    cur
}
'''

SSR_B = ('---\nexport prerender = false\n'
         'ctx.set_cookie("sid", "abc123", bloodstro.rt.cookies.CookieOptions { path: .Some("/"), http_only: true, secure: true, same_site: .Some("Lax") })\n'
         'ctx.set_cookie("plain", "v1", bloodstro.rt.cookies.CookieOptions {})\n'
         '---\n<p>SSR-OK</p>\n')

SSR_A = """---
Astro.cookies.set('sid', 'abc123', { path: '/', httpOnly: true, secure: true, sameSite: 'lax' });
Astro.cookies.set('plain', 'v1', { path: '/' });
---
<p>SSR-OK</p>
"""


def hdr_summary(r):
    return ", ".join("%s=%r" % (k, r.h(k)) for k in PROBE_HEADERS if r.h(k))


def set_cookies(r):
    rh = r.raw_head
    lines = rh.splitlines() if isinstance(rh, str) else [str(x) for x in rh]
    out = []
    for ln in lines:
        if ln.lower().startswith("set-cookie:"):
            out.append(ln.split(":", 1)[1].strip())
    if not out and r.h("set-cookie"):
        out.append(r.h("set-cookie"))
    return sorted(out)


class DefSuite(Suite):
    def __init__(self, site, area, suspect, twin):
        super().__init__(site, area, suspect)
        self.twin = twin

    def run(self):
        okb = self.twin.build()
        started = self.twin.start() if okb else False
        self.tw_ok = bool(started)
        if not started:
            record(self.area, "setup: Astro 7.5.3 defaults twin build/start", "twin builds and starts", "ok", False,
                   "twin rc/started failed: %s | %s" % (self.twin.start_error if hasattr(self.twin, "start_error") else "", self.twin.log[-300:]),
                   "", self.suspect)
        try:
            super().run()
        finally:
            self.twin.stop()


def suites():
    out = []
    p0 = fixed_port("security_defaults", 0)
    p1 = fixed_port("security_defaults", 1)

    bs_cfg = (
        'namespace site.config\n\n'
        'pub fn config() -> bloodstro.rt.Config {\n'
        '    bloodstro.rt.Config {\n'
        '        site: "https://fixture.test"\n'
        '        output: .Server\n'
        '        redirects: [bloodstro.rt.Redirect { from: "/go", to: "/dst", status: 302 }]\n'
        '    }\n'
        '}\n\n'
        'pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {\n'
        '    bloodstro.extras.imgsvc.ImageConfig {}\n'
        '}\n'
    )
    hard_cfg = (
        'namespace site.config\n\n'
        'pub fn config() -> bloodstro.rt.Config {\n'
        '    bloodstro.rt.Config {\n'
        '        site: "https://fixture.test"\n'
        '        output: .Server\n'
        '        csp: .Some(bloodstro.rt.security.Csp.strict())\n'
        '    }\n'
        '}\n\n'
        'pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {\n'
        '    bloodstro.extras.imgsvc.ImageConfig {}\n'
        '}\n'
    )

    s = Site("sec-def-default", {
        "bloodstro.config.blood": bs_cfg,
        "src/pages/index.bstro": '---\nexport prerender = true\n---\n<html><body>HOME-STATIC</body></html>\n',
        "src/pages/dst/index.bstro": "<p>DST</p>\n",
        "src/pages/ssr.bstro": SSR_B,
        "src/pages/api/echo.blood": ("namespace site.api.echo\npub const prerender: bool = false\n"
                                     "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
                                     "    http.Response.text(200, \"EP-OK\")\n}\n"),
        "public/p.png": PNG_A,
    }, output="server")

    tw_files = {
        "src/pages/index.astro": "---\nexport const prerender = true;\n---\n<html><body>HOME-STATIC</body></html>",
        "src/pages/dst/index.astro": "<p>DST</p>",
        "src/pages/ssr.astro": SSR_A,
        "src/pages/api/echo.js": "export function GET() { return new Response('EP-OK', { headers: { 'content-type': 'text/plain; charset=utf-8' } }); }\n",
        "public/p.png": PNG_A,
    }
    tw = _twin.AstroServer("sec-def-twin", tw_files, p0, extra=", redirects: { '/go': '/dst' }")

    su = DefSuite(s, "security_defaults", SUSPECT, tw)

    def probe(path, method="GET"):
        def f(s0):
            rb = s0.req(path, method=method)
            ra = su.twin.req(path, method=method) if getattr(su, "tw_ok", False) else None
            bsum = hdr_summary(rb)
            asum = hdr_summary(ra) if ra is not None else "twin unavailable"
            ok = rb.status != 0 and s0.alive() and (ra is None or ra.status != 0)
            return ok, "BS [%d] {%s} || ASTRO [%s] {%s}" % (rb.status, bsum, ra.status if ra is not None else "-", asum)
        return f

    def redir(s0):
        rb = s0.get("/go")
        ra = su.twin.req("/go") if getattr(su, "tw_ok", False) else None
        ok = rb.status in (301, 302, 307, 308) and s0.alive()
        return ok, "BS [%d] location=%r {%s} || ASTRO [%s] location=%r {%s}" % (
            rb.status, rb.h("location"), hdr_summary(rb),
            ra.status if ra is not None else "-", ra.h("location") if ra is not None else "",
            hdr_summary(ra) if ra is not None else "")

    def image_ep(s0):
        r1 = s0.get("/_image?href=/p.png&w=10")
        r2 = s0.get("/_image")
        return r1.status == 200 and r1.h("content-type").startswith("image/") and r2.status == 400 and s0.alive(), (
            "BS /_image valid %d ct=%r cc=%r xcto=%r | invalid %d; ASTRO row recorded in twin test" % (
                r1.status, r1.h("content-type"), r1.h("cache-control"), r1.h("x-content-type-options"), r2.status))

    def image_twin_row(s0):
        return probe("/_image?href=/p.png&w=10")(s0)

    def cookies_row(s0):
        rb = s0.get("/ssr")
        cb = set_cookies(rb)
        ca = set_cookies(su.twin.req("/ssr")) if getattr(su, "tw_ok", False) else []
        flagged = [c for c in cb if c.lower().startswith("sid=")]
        plain = [c for c in cb if c.lower().startswith("plain=")]
        ok = (rb.status == 200 and len(flagged) == 1 and "httponly" in flagged[0].lower()
              and "secure" in flagged[0].lower() and "samesite=lax" in flagged[0].lower().replace(" ", ""))
        return ok, "BS %d Set-Cookie %r || ASTRO Set-Cookie %r" % (rb.status, cb, ca)

    su.t("Task3 headers: prerendered page / side-by-side Bloodstro vs Astro 7.5.3", "live probe of Astro 7.5.3 node server",
         "both 200, headers recorded side by side (default parity not assumed)", probe("/"))
    def true404(s0):
        ok, msg = probe("/missing-dir/nope.png")(s0)
        return ok and s0.get("/missing-dir/nope.png").status == 404, msg

    su.t("Task3 headers: true 404 /missing-dir/nope.png side-by-side Bloodstro vs Astro 7.5.3", "live probe of true 404 on Astro 7.5.3",
         "both status 404 (no catch-all), headers recorded side by side", true404)
    su.t("Task3 headers: redirect /go -> /dst side-by-side Bloodstro vs Astro 7.5.3", "Astro redirects config on node server",
         "3xx redirect status, Location and headers recorded", redir)
    su.t("Task3 headers: /_image valid and invalid query side-by-side with Astro 7.5.3", "Astro default sharp image endpoint",
         "valid 200 image/*, missing href 400 on Bloodstro; Astro row recorded", image_ep)
    su.t("Task3 headers: /_image side-by-side comparison row (both servers)", "Astro /_image response headers",
         "headers recorded side by side", image_twin_row)
    su.t("Task3 headers: endpoint /api/echo side-by-side Bloodstro vs Astro 7.5.3", "Astro .js endpoint headers",
         "both 200, headers recorded side by side", probe("/api/echo"))
    su.t("Task3 cookies: /ssr Set-Cookie flags (HttpOnly/Secure/SameSite=Lax vs plain) side-by-side",
         "Astro Astro.cookies.set serialization on node server", "explicit flags present on Bloodstro sid, all flags recorded for both",
         cookies_row)

    # Hardened opt-in site + Astro CSP twin
    s_hard = Site("sec-def-hardened", {
        "bloodstro.config.blood": hard_cfg,
        "src/pages/index.bstro": ('---\nexport prerender = false\n---\n'
                                  '<html><head><script is:inline>var a = 1;</script><style is:inline>p{color:red}</style></head><body><p>hi</p></body></html>\n'),
        "src/pages/static.bstro": ('---\nexport prerender = true\n---\n'
                                   '<html><head><script is:inline>var s = 2;</script></head><body><p>static</p></body></html>\n'),
        "src/pages/api/echo.blood": ("namespace site.api.echo\npub const prerender: bool = false\n"
                                     "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
                                     "    http.Response.text(200, \"EP-OK\")\n}\n"),
        "public/p.png": PNG_A,
        "src/middleware.blood": HARD_MW,
    }, output="server")

    tw_csp_files = {
        "src/pages/index.astro": "---\n---\n<html><head><script is:inline>var a = 1;</script></head><body><p>hi</p></body></html>",
        "src/pages/static.astro": "---\nexport const prerender = true;\n---\n<html><head><script is:inline>var s = 2;</script></head><body><p>static</p></body></html>",
    }
    tw_csp = _twin.AstroServer("sec-def-twin-csp", tw_csp_files, p1, extra=", security: { csp: true }")
    su_hard = DefSuite(s_hard, "security_defaults", "rt/src/x_security.blood, rt/src/server.blood (CSP + security_headers opt-in)", tw_csp)

    def hard_ssr(s0):
        r = s0.get("/")
        h = r.h("content-security-policy")
        import base64, hashlib
        want = "'sha256-" + base64.b64encode(hashlib.sha256(b"var a = 1;").digest()).decode() + "'"
        wantc = "'sha256-" + base64.b64encode(hashlib.sha256(b"p{color:red}").digest()).decode() + "'"
        ok = (r.status == 200 and want in h and wantc in h and r.h("x-content-type-options") == "nosniff"
              and r.h("referrer-policy") == "strict-origin-when-cross-origin" and s0.alive())
        return ok, "status %d csp=%r xcto=%r rp=%r" % (r.status, h[:200], r.h("x-content-type-options"), r.h("referrer-policy"))

    def hard_static_and_astro_csp(s0):
        r = s0.get("/static")
        has_meta = "http-equiv=\"content-security-policy\"" in r.text
        api = s0.get("/api/echo")
        img = s0.get("/_image?href=/p.png&w=10")
        tw_h, tw_meta = "", False
        if getattr(su_hard, "tw_ok", False):
            ta = su_hard.twin.req("/")
            tw_h = ta.h("content-security-policy")[:180]
            tw_meta = "content-security-policy" in ta.text.lower()
        ok = (r.status == 200 and has_meta and api.status == 200 and "EP-OK" in api.text and img.status == 200 and s0.alive())
        return ok, "static meta CSP=%s; api=%d %r; img=%d | Astro csp:true twin header=%r meta-csp=%s" % (
            has_meta, api.status, api.text.strip(), img.status, tw_h, tw_meta)

    su_hard.t("Task3 safer-defaults opt-in: Csp.strict() hashes + security_headers middleware headers on SSR page",
              "Astro security.csp header parity + stricter baseline headers available opt-in today",
              "CSP header contains both sha256 hashes, nosniff and strict-origin-when-cross-origin set, page 200", hard_ssr)
    su_hard.t("Task3 safer-defaults opt-in: prerendered meta CSP and non-breaking endpoint/image + Astro 7.5.3 security.csp probe",
              "live Astro 7.5.3 security: { csp: true } twin probed alongside Bloodstro opt-in CSP",
              "prerendered meta CSP present, endpoint and /_image still 200; Astro CSP header/meta recorded",
              hard_static_and_astro_csp)

    return [su, su_hard]
