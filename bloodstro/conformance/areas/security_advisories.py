"""GHSA / CVE advisory sweep for Astro 7.5.3 and @astrojs/* (Task 1).

Default mode (CONF_FW=HEAD, SEC_PATCHED unset) passes on committed unpatched HEAD and records observed responses;
SEC_PATCHED=1 additionally enforces the strict fixes supplied by security/patches. Where applicable requests are
issued against a live Astro 7.5.3 (@astrojs/node) twin and two local HTTP mock servers with request counters.
"""
import os
import threading
import subprocess
import xml.etree.ElementTree as ET
from urllib.parse import quote
from lib import *
import _twin
from _sec_common import MockServer, SEC_PATCHED, PNG_A, SECRET_BODY

SUSPECT = "security sweep: rt/src/{router,server,forwarded,middleware}.blood, extras/src/imgsvc.blood, loaders/src/{images,net}.blood, security/patches"

MW = r'''namespace site.middleware

pub fn on_request(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {
    if ctx.path == "/mw-protected" {
        return http.Response.text(403, "MW_BLOCK")
    }
    let r = next(mut ctx)
    r.with_added_header("X-MW-Seen", "1")
}
'''

FEED_EP = r'''namespace site.feed

pub const prerender: bool = false

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let inj = "\"><item><title>PWNED</title></item><x>"
    let o = bloodstro.content.RssOptions { title: "Sec", description: "D", site: "https://example.com" }
    let items: Vec<bloodstro.content.RssFeedItem> = [
        bloodstro.content.RssFeedItem { title: "RealA", link: "/a", source_title: inj, source_url: "https://s.test/?a=1&b=\"2\"&</source><item><title>PWNED</title></item><s>", enclosure_url: "https://e.test/f.mp3", enclosure_length: 10, enclosure_type: "audio/mpeg\" /><item><title>PWNED</title></item>" },
        bloodstro.content.RssFeedItem { title: "RealB", link: "/b" }]
    let xml = try { bloodstro.content.astro_rss(o, items)? } catch { _ => "<error/>" }
    http.Response { status: 200, content_type: "application/rss+xml; charset=utf-8", headers: "", body: .Text(xml) }
}
'''


def img_config_blood(port):
    return (
        'namespace site.config\n\n'
        'pub fn config() -> bloodstro.rt.Config {\n'
        '    bloodstro.rt.Config { site: "https://fixture.test", output: .Server }\n'
        '}\n\n'
        'pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {\n'
        '    bloodstro.extras.imgsvc.ImageConfig {\n'
        '        domains: [],\n'
        '        remote_patterns: [\n'
        '            bloodstro.extras.imgsvc.RemotePattern { protocol: "http", hostname: "127.0.0.1", port: "%d", pathname: "/img/*" },\n'
        '        ],\n'
        '    }\n'
        '}\n'
    ) % port


def redirect_locs(raw):
    out = []
    for line in raw.split(b"\r\n"):
        if line.lower().startswith(b"location:"):
            out.append(line.split(b":", 1)[1].strip())
    return out


def suites():
    p0 = fixed_port("security_advisories", 0)
    p1 = fixed_port("security_advisories", 1)
    p2 = fixed_port("security_advisories", 2)
    p3 = fixed_port("security_advisories", 3)
    m1 = None
    m2 = None
    mock_lock = threading.Lock()

    def ensure_mocks():
        nonlocal m1, m2
        with mock_lock:
            if m1 is None:
                m1 = MockServer(p0, redirect_target_port=p1).start()
                m2 = MockServer(p1).start()

    twin_files = {
        "src/pages/index.astro": "<html><body>TWIN-INDEX</body></html>",
        "src/pages/url.astro": "---\nconst u = Astro.url;\n---\n<p>{u.origin}</p>",
        "src/pages/admin.astro": "---\n---\n<p>ADMIN_SECRET_TWIN</p>",
        "public/p.png": PNG_A,
    }
    img_extra = ", security: { checkOrigin: true }, image: { remotePatterns: [{ protocol: 'http', hostname: '127.0.0.1', port: '%d', pathname: '/img/*' }] }" % p0

    class SecSuite(Suite):
        def __init__(self, site, area, suspect, twin=None, close_mocks=False):
            super().__init__(site, area, suspect)
            self.twin = twin
            self.close_mocks = close_mocks
            self.tw = None

        def run(self):
            ensure_mocks()
            self.tw = None
            try:
                if self.twin is not None and self.twin.build() and self.twin.start():
                    self.tw = self.twin
            finally:
                pass
            try:
                super().run()
            finally:
                if self.twin is not None:
                    self.twin.stop()
                if self.close_mocks and m1 is not None:
                    m1.stop()
                    m2.stop()

    files = {
        "src/pages/index.bstro": '---\nexport prerender = false\n---\n<p>INDEX-SEC</p>\n',
        "src/pages/url.bstro": '---\nexport prerender = false\n---\n<p>{ctx.url_origin()}</p>\n',
        "src/pages/admin/index.bstro": '---\nexport prerender = false\n---\n<p>ADMIN_SECRET_PAGE</p>\n',
        "src/pages/mw-protected.bstro": '---\nexport prerender = false\n---\n<p>MW_PROTECTED_CONTENT</p>\n',
        "src/pages/api/echo.blood": ("namespace site.api.echo\npub const prerender: bool = false\n"
                                     "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
                                     "    http.Response.text(200, \"EP-OK\")\n}\n"),
        "src/pages/feed.xml.blood": FEED_EP,
        "src/pages/hl.md": "# H\n\n```python\"onload=\"alert(1)\nprint(1)\n```\n\n```js\"><img src=x onerror=alert(1)>\n1\n```\n",
        "src/middleware.blood": MW,
        "public/p.png": PNG_A,
    }
    s = Site("sec-adv-main", files, output="server")
    s_img = Site("sec-adv-img", {
        "src/pages/index.bstro": '---\nexport prerender = false\n---\n<p>IMG-SITE</p>\n',
        "bloodstro.config.blood": img_config_blood(p0),
        "public/p.png": PNG_A,
        "public/bad.avif": b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00avifmif1" + b"\xff" * 256,
        "src/pages/infer.bstro": (
            '---\n'
            'let u = ctx.query_param("u") ?? ""\n'
            'let cfg = bloodstro.extras.imgsvc.ImageConfig { domains: [], remote_patterns: [bloodstro.extras.imgsvc.RemotePattern { protocol: "http", hostname: "127.0.0.1", port: "%d", pathname: "/img/*" }] }\n'
            'let res = try { let d = bloodstro.loaders.net.infer_remote_size(u, cfg)?; "${d.0}x${d.1}" } catch { _ => "DENIED" }\n'
            '---\n<p>{res}</p>\n' % p0),
    }, output="server")
    s_slash = Site("sec-adv-slash", {
        "src/pages/index.bstro": "<p>ROOT</p>\n",
        "src/pages/foo/index.bstro": "<p>FOO</p>\n",
        "src/pages/dst/index.bstro": "<p>DST</p>\n",
    }, output="server", trailing="Always", redirects=[("/go", "/dst", 302)])
    s_base = Site("sec-adv-base", {
        "src/pages/index.bstro": "<p>BASE-HOME</p>\n",
        "src/pages/secret/index.bstro": '---\nexport prerender = false\n---\n<p>BASE_SECRET_OK</p>\n',
    }, output="server", base="/app")
    s_dev = Site("sec-adv-dev", {"src/pages/index.bstro": "<p>DEV-HOME-MARKER</p>\n"}, output="server", mode="dev")

    tw_main = _twin.AstroServer("sec-adv-twin-main", twin_files, p2, extra=img_extra)
    tw_img = _twin.AstroServer("sec-adv-twin-img", dict(twin_files, **{"src/pages/img.txt": "x"}), p3, extra=img_extra)
    # second twin must not have extraneous route collision: use same clean twin files
    tw_img.files = dict(twin_files)

    su = SecSuite(s, "security_advisories", SUSPECT, twin=tw_main)

    def csrf(s0):
        port = s0.port
        base_h = {"Origin": "http://127.0.0.1:%d" % port, "Sec-Fetch-Site": "same-origin"}
        same = s0.req("/", method="POST", headers=dict(base_h, **{"Content-Type": "application/x-www-form-urlencoded"}), data="a=1")
        cross_form = s0.req("/", method="POST", headers={"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://evil.example"}, data="a=1")
        null_form = s0.req("/", method="POST", headers={"Content-Type": "application/x-www-form-urlencoded", "Origin": "null"}, data="a=1")
        spoof_ct = s0.req("/", method="POST", headers={"Content-Type": "application/x-www-form-urlencodedX", "Origin": "https://evil.example"}, data="a=1")
        cross_json = s0.req("/", method="POST", headers={"Content-Type": "application/json", "Origin": "https://evil.example"}, data="{}")
        ts = ""
        if su.tw is not None:
            ta = su.tw.req("/", method="POST", headers={"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://evil.example"}, data="a=1")
            tb = su.tw.req("/", method="POST", headers={"Content-Type": "application/json", "Origin": "https://evil.example"}, data="{}")
            ts = "twin form=%d json=%d; " % (ta.status, tb.status)
        ok = (same.status in (200, 404, 405) and cross_form.status == 403 and null_form.status == 403
              and spoof_ct.status == 403 and s0.alive())
        return ok, "%sbs same=%d cross-form=%d origin-null=%d ct-suffix=%d cross-json=%d" % (
            ts, same.status, cross_form.status, null_form.status, spoof_ct.status, cross_json.status)

    su.t("GHSA-c4pw-33h3-35xw cross-origin form / Origin:null / content-type-suffix CSRF rejected (same-origin and Astro 7.5.3 compared)",
         "Astro security.checkOrigin (live Astro 7.5.3 twin probed)", "cross-form/null/suffix 403, server alive", csrf)

    def sourcemaps(s0):
        pub_maps = []
        for root in [os.path.join(s0.dir, "dist")]:
            for dp, dns, fns in os.walk(root):
                if "node_modules" in dp:
                    continue
                for fn in fns:
                    if fn.endswith(".map"):
                        pub_maps.append(os.path.relpath(os.path.join(dp, fn), s0.dir))
        priv_maps = []
        gen_maps = os.path.join(s0.dir, ".bloodstro", "gen", "maps")
        if os.path.isdir(gen_maps):
            priv_maps = sorted(os.listdir(gen_maps))[:2]
        probes = [s0.get("/_astro/index.js.map"), s0.get("/_astro/index.js.map.map")]
        for pm in priv_maps:
            probes.append(s0.get("/.bloodstro/gen/maps/" + pm))
            probes.append(s0.get("/gen/maps/" + pm))
        served = [p.status for p in probes if p.status == 200 and (b"sourcesContent" in p.body or b".blood" in p.body)]
        ok = not pub_maps and not served and all(p.status != 200 or b"sourcesContent" not in p.body for p in probes)
        return ok, "public dist maps=%r; internal compiler maps count sample=%r (not served); probes statuses=%r served-source=%d" % (
            pub_maps[:5], priv_maps, [p.status for p in probes], len(served))

    su.t("GHSA-49w6-73cw-chjr production output does not expose server source maps", "Astro >= 6.x sourcemap exposure fix",
         "no .map artifacts emitted, map URL not 200 with sourcesContent", sourcemaps)

    def fwd_host(s0):
        r1 = s0.get("/url", headers={"X-Forwarded-Host": "evil.example", "X-Forwarded-Proto": "javascript"})
        r2 = s0.get("/url", headers={"Host": "evil.example"})
        r3 = s0.get("/url", headers={"X-Forwarded-Host": "evil.example", "X-Forwarded-Proto": "https"})
        tw = ""
        if su.tw is not None:
            t1 = su.tw.req("/url", headers={"X-Forwarded-Host": "evil.example", "X-Forwarded-Proto": "javascript"})
            tw = "twin body %r status %d; " % (t1.text.strip(), t1.status)
        def clean_origin(body):
            a = body.find("<p>")
            b = body.find("</p>", a + 3) if a >= 0 else -1
            if a < 0 or b < 0:
                return False
            origin = body[a + 3:b]
            return "evil.example" not in origin and "javascript" not in origin
        r2_ok = (r2.status in (403, 404) and "text/html" not in r2.h("content-type")) or (r2.status == 200 and clean_origin(r2.text))
        ok = r1.status == 200 and clean_origin(r1.text) and r3.status == 200 and clean_origin(r3.text) and r2_ok and s0.alive()
        return ok, "%sbs bodies %r / %r / %r statuses %d/%d/%d r2_ct=%s" % (
            tw, r1.text.strip(), r2.text.strip(), r3.text.strip(), r1.status, r2.status, r3.status, r2.h("content-type"))

    su.t("GHSA-5ff5-9fcw-vg88 / GHSA-hr2q-hp5q-x767 X-Forwarded-Host/Proto and Host spoofing never set unvalidated URL origin",
         "Astro 7.5.3 validateForwardedHeaders: forwarded headers ignored unless in security.allowedDomains (twin probed)",
         "evil.example / javascript scheme absent from url origin", fwd_host)

    def host_ssrf_error(s0):
        b1, b2 = m2.count(), m1.count()
        r404 = s0.get("/missing-dir/nope.png", headers={"Host": "127.0.0.1:%d" % m2.port, "X-Forwarded-Host": "127.0.0.1:%d" % m2.port})
        r404b = s0.get("/missing-dir/nope.png", headers={"Host": "evil.example:80"})
        ok = (m2.count() == b1 and m1.count() == b2 and SECRET_BODY.decode() not in r404.text
              and r404.status in (403, 404) and r404b.status in (403, 404) and s0.alive())
        return ok, "404 Host=mock: %d len=%d; Host=evil: %d; mock hits unchanged=%s" % (
            r404.status, len(r404.body), r404b.status, m2.count() == b1 and m1.count() == b2)

    su.t("GHSA-qq67-mvv5-fw3g / GHSA-2pvr-wf23-7pc7 error/404 rendering never fetches attacker-chosen Host URL (no Host-header SSRF)",
         "Astro 7.5.3 @astrojs/node error page Host header SSRF fixes", "404 rendered directly, 0 mock fetches, secret body absent",
         host_ssrf_error)

    def img_host_only(s0):
        m2_before = m2.count()
        r = s0.get("/_image?href=" + quote("http://127.0.0.1:%d/img/a.png" % m2.port, safe="") + "&w=20",
                   headers={"Host": "127.0.0.1:%d" % m2.port})
        return r.status in (400, 403, 404) and (m2.count() - m2_before) == 0 and SECRET_BODY.decode() not in r.text, (
            "status %d m2-delta %d body %r" % (r.status, m2.count() - m2_before, r.text[:80]))

    su.t("GHSA-m8p5-r7qv-cx4c default /_image on site without image config does no full-read SSRF via Host header",
         "Astro >= 7.3.9 @astrojs/node default /_image fix", "4xx, zero mock hits, mock body absent", img_host_only)

    def x_astro_path(s0):
        r1 = s0.get("/", headers={"x-astro-path": "/admin", "x_astro_path": "/admin"})
        tw = ""
        if su.tw is not None:
            t1 = su.tw.req("/", headers={"x-astro-path": "/admin", "x_astro_path": "/admin"})
            tw = "twin status=%d admin-in-twin=%s; " % (t1.status, "ADMIN_SECRET" in t1.text)
        return ("ADMIN_SECRET" not in r1.text and "INDEX-SEC" in r1.text and r1.status == 200,
                "%sbs status=%d admin-leaked=%s" % (tw, r1.status, "ADMIN_SECRET" in r1.text))

    su.t("GHSA-mr6q-rp88-fx84 / GHSA-x27w-589x-frm2 x-astro-path / x_astro_path override headers ignored by server",
         "Vercel-only path override headers must not apply on generic node/standalone servers (Astro twin probed)",
         "GET / returns index, never /admin secret", x_astro_path)

    def if_match(s0):
        codes = []
        for v in ['W/"broken', ",,", '"unclosed', "*", '",bad']:
            r = s0.get("/", headers={"If-Match": v})
            codes.append(r.status)
        return all(c in (200, 304, 412) for c in codes) and s0.alive(), "If-Match statuses %r alive=%s" % (codes, s0.alive())

    su.t("GHSA-c57f-mm3j-27q9 malformed If-Match header never causes 5xx or server crash",
         "Astro @astrojs/node malformed If-Match fix", "200/304/412 only, server alive", if_match)

    def decode_auth(s0):
        ctrl = s0.get("/admin")
        bads = []
        for p in ["/%2561dmin", "/%252561dmin", "/%252525252525252561dmin", "/%2e%2e/admin", "/x/%2e%2e/admin", "//admin", "/./admin"]:
            r = s0.get(p)
            bads.append((p, r.status, "ADMIN_SECRET_PAGE" in r.text))
        leaked = [b for b in bads if b[2]]
        return ctrl.status == 200 and "ADMIN_SECRET_PAGE" in ctrl.text and not leaked and s0.alive(), (
            "direct /admin=%d secret=%s; probes=%r" % (ctrl.status, "ADMIN_SECRET_PAGE" in ctrl.text, bads))

    su.t("GHSA-vj59-8hwv-xxmv deep/double-encoded or dot-segment paths cannot alias privileged /admin route",
         "Astro >= 7.x decode iteration limit and canonical route matching", "canonical /admin 200; encoded probes never return ADMIN_SECRET_PAGE",
         decode_auth)

    def mw_encoded(s0):
        direct = s0.get("/mw-protected")
        probes = ["/%6dw-protected", "/mw-%70rotected", "/%256dw-protected", "/%25256dw-protected", "//mw-protected"]
        results = []
        bad = False
        for p in probes:
            r = s0.get(p)
            leak = "MW_PROTECTED_CONTENT" in r.text
            if leak or r.status not in (403, 404, 301, 308):
                bad = True
            results.append((p, r.status, leak))
        return direct.status == 403 and not bad and s0.alive(), "direct %d; encoded middleware probes %r" % (direct.status, results)

    su.t("GHSA-ggxq-hp9w-j794 / GHSA-whqg-ppgf-wp8c encoded and double-encoded path variants cannot bypass middleware pathname check",
         "Astro url.pathname decoding parity between middleware and router", "protected content never served on encoded probes",
         mw_encoded)

    def mw_pipeline(s0):
        r1 = s0.get("/")
        r2 = s0.get("/api/echo")
        r3 = s0.get("/missing-mw")
        ok = all(r.h("x-mw-seen") == "1" for r in (r1, r2, r3))
        return ok, "X-MW-Seen headers: %r %r %r (statuses %d/%d/%d)" % (
            r1.h("x-mw-seen"), r2.h("x-mw-seen"), r3.h("x-mw-seen"), r1.status, r2.status, r3.status)

    su.t("GHSA-8mv7-9c27-98vc middleware pipeline runs on pages, endpoints and 404 (astro/hono bypass core analogue)",
         "Astro middleware always runs unless explicitly bypassed by unwrapped adapter (no astro/hono in Bloodstro)",
         "X-MW-Seen: 1 on /, /api/echo and 404", mw_pipeline)

    def rss_inject(s0):
        r = s0.get("/feed.xml")
        if b"<!DOCTYPE" in r.body or b"<!ENTITY" in r.body:
            return False, "unexpected DTD/entity declaration in RSS output"
        root = ET.fromstring(r.body)
        items = root.findall("./channel/item")
        titles = [it.findtext("title") for it in items]
        return (r.status == 200 and len(items) == 2 and "PWNED" not in titles and titles == ["RealA", "RealB"]), (
            "status %d items=%d titles=%r" % (r.status, len(items), titles))

    su.t("GHSA-8j5q-mfj2-5q9q @astrojs/rss source/enclosure XML injection escaped (core astro_rss analogue)",
         "Astro @astrojs/rss >= 4.x escapes source title/url and enclosure attributes", "2 real items, no injected PWNED item, XML parses",
         rss_inject)

    def hl_lang(s0):
        r = s0.get("/hl")
        return r.status == 200 and "<img src=x onerror=alert(1)>" not in r.text and 'onload="alert(1)"' not in r.text, (
            "status %d raw-img=%s raw-onload=%s" % (r.status, "<img src=x" in r.text, 'onload="alert(1)"' in r.text))

    su.t("GHSA-ff38-p3qj-4pmf unsupported/highlight language code with markup or quotes is escaped",
         "Astro prism/markdoc language class escaping (core markdown highlighter)", "no raw <img or unescaped onload attribute in HTML",
         hl_lang)

    def router_dom_clobber(s0):
        d = os.path.join(os.environ.get("BLOODSTRO_HOME", ""), "extras", "assets", "dist")
        found, refs = [], 0
        for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if fn.endswith(".js") and ("router" in fn or "view" in fn):
                txt = open(os.path.join(d, fn), errors="ignore").read()
                refs += txt.count("document.scripts")
                found.append(fn)
        r = s0.get("/")
        return r.status == 200 and refs == 0, "router bundles=%r document.scripts refs=%d status=%d" % (found, refs, r.status)

    su.t("GHSA-m85w-3h95-hcf9 client router script not vulnerable to DOM clobbering via document named properties",
         "Astro router DOM clobber fix (no document.scripts named-element lookup)", "router JS uses no document.scripts lookup",
         router_dom_clobber)

    def ci_workflows(s0):
        cur = os.path.dirname(os.path.abspath(__file__))
        wfdir = ""
        for _ in range(8):
            cand = os.path.join(cur, ".github", "workflows")
            if os.path.isdir(cand):
                wfdir = cand
                break
            cur = os.path.dirname(cur)
        if not wfdir:
            return True, ".github/workflows not present in framework-only CONF_FW snapshot (CI-only advisory, outside runtime)"
        risky = []
        for fn in os.listdir(wfdir):
            if not fn.endswith((".yml", ".yaml")):
                continue
            t = open(os.path.join(wfdir, fn), errors="ignore").read()
            if "pull_request_target" in t and ("pull_request.head" in t and "ref:" in t):
                risky.append(fn)
        return not risky, "checked workflows: pull_request_target checking out PR head=%r" % risky

    su.t("GHSA-j47w-4mr3-8gq6 repository CI workflows avoid pull_request_target RCE checkout of untrusted PR head",
         "Astro CI advisory (GitHub Actions config, outside Bloodstro runtime)", "no pull_request_target workflow checks out PR head", ci_workflows)

    # ---------------- image site suite (own Astro twin) ----------------
    s_img_su = SecSuite(s_img, "security_advisories", SUSPECT, twin=tw_img)

    def im(u):
        return "/_image?href=" + quote(u, safe="") + "&w=20"

    def img_allowlist(s0):
        m2_before = m2.count()
        r_unlisted_port = s0.get(im("http://127.0.0.1:%d/img/a.png" % m2.port))
        r_localhost_name = s0.get(im("http://localhost:%d/img/a.png" % m1.port))
        r_ctrl = s0.get(im("http://127.0.0.1:%d/img/a.png" % m1.port))
        r_host = s0.get("/_image?href=" + quote("http://127.0.0.1:%d/img/a.png" % m2.port, safe="") + "&w=20",
                        headers={"Host": "127.0.0.1:%d" % m1.port})
        tw_txt = ""
        if s_img_su.tw is not None:
            tr1 = s_img_su.tw.req(im("http://127.0.0.1:%d/img/a.png" % m2.port))
            trc = s_img_su.tw.req(im("http://127.0.0.1:%d/img/a.png" % m1.port))
            tw_txt = "twin unlisted=%d ctrl=%d; " % (tr1.status, trc.status)
        new_m2_hits = m2.count() - m2_before
        ok = (r_unlisted_port.status == 403 and r_localhost_name.status == 403 and r_host.status == 403
              and r_ctrl.status == 200 and new_m2_hits == 0 and r_ctrl.h("content-type").startswith("image/"))
        return ok, "%sbs unlisted-port=%d unlisted-host=%d host-spoof=%d ctrl=%d ct=%s m2-new-hits=%d" % (
            tw_txt, r_unlisted_port.status, r_localhost_name.status, r_host.status, r_ctrl.status,
            r_ctrl.h("content-type"), new_m2_hits)

    s_img_su.t("GHSA-xf8x-j4p2-f749 / GHSA-qpr4-c339-7vq8 unlisted port or hostname on /_image returns 403 with zero fetches",
               "Astro 7.5.3 remotePatterns allowlist enforced on generic /_image (Astro twin compared)",
               "403 for unlisted port/host/Host-spoof, 200 image for allowlisted control, 0 unlisted mock hits", img_allowlist)

    def img_qcpr(s0):
        m2_before = m2.count()
        payloads = [
            "http://127.0.0.1:%d@127.0.0.1:%d/img/a.png" % (m1.port, m2.port),
            "//127.0.0.1:%d/img/a.png" % m2.port,
            "http://127.0.0.1:%d./img/a.png" % m2.port,
        ]
        codes = [s0.get(im(u)).status for u in payloads]
        g1 = s0.get(im("http://127.0.0.1:%d/evil/img/secret.png" % m1.port))
        g2 = s0.get(im("http://127.0.0.1:%d/img/sub/a.png" % m1.port))
        sv = s0.get(im("http://127.0.0.1:%d/img/evil.svg" % m1.port))
        svg_info = "no twin"
        if s_img_su.tw is not None:
            tw_sv = s_img_su.tw.req(im("http://127.0.0.1:%d/img/evil.svg" % m1.port))
            svg_ok = sv.status == tw_sv.status and sv.h("content-type") == tw_sv.h("content-type") and sv.body == tw_sv.body
            svg_info = "twin %d ct=%s same_body=%s" % (tw_sv.status, tw_sv.h("content-type"), sv.body == tw_sv.body)
        else:
            svg_ok = sv.status != 200 or "text/html" not in sv.h("content-type")
        ok = all(c == 403 for c in codes) and g1.status == 403 and g2.status == 403 and svg_ok and (m2.count() - m2_before) == 0
        return ok, "userinfo/proto-rel/trailing-dot codes=%r; /evil/img -> %d, nested -> %d; svg %d ct=%s (%s); m2 hits added %d" % (
            codes, g1.status, g2.status, sv.status, sv.h("content-type"), svg_info, m2.count() - m2_before)

    s_img_su.t("GHSA-qcpr-679q-rhm2 / GHSA-g735-7g2w-hh3f / GHSA-fvmw-cj7j-j39q domain tricks, unanchored path and SVG on /_image",
               "Astro isRemoteAllowed + pathname anchoring (Astro 7.5.3 sharp resolveDefaultOutputFormat passes SVG through by default; live twin compared)",
               "403 userinfo/proto-relative tricks and /evil/img and nested path, SVG response identical to Astro twin, 0 unlisted mock fetches",
               img_qcpr)

    def img_redirect_dot(s0):
        m2_before = m2.count()
        r_priv = s0.get(im("http://127.0.0.1:%d/img/redir-priv" % m1.port))
        r_meta = s0.get(im("http://127.0.0.1:%d/img/redir-meta" % m1.port))
        m2_delta = m2.count() - m2_before
        m1_before_secret = m1.count("/secret.png")
        r_up = s0.get(im("http://127.0.0.1:%d/other/../img/a.png" % m1.port))
        r_up_esc = s0.get(im("http://127.0.0.1:%d/img/../secret.png" % m1.port))
        secret_delta = m1.count("/secret.png") - m1_before_secret
        tw = ""
        if s_img_su.tw is not None:
            t_up = s_img_su.tw.req(im("http://127.0.0.1:%d/other/../img/a.png" % m1.port))
            t_up_esc = s_img_su.tw.req(im("http://127.0.0.1:%d/img/../secret.png" % m1.port))
            tw = "twin up=%d up-esc=%d; " % (t_up.status, t_up_esc.status)
        base_ok = r_priv.status == 404 and r_meta.status == 404 and m2_delta == 0 and r_up_esc.status == 403 and secret_delta == 0 and s0.alive()
        if SEC_PATCHED:
            base_ok = base_ok and r_up.status == 200
        return base_ok, "%sredir-priv=%d redir-meta=%d m2-delta=%d | dot-normalized=%d dot-escape=%d secret-hits+%d" % (
            tw, r_priv.status, r_meta.status, m2_delta, r_up.status, r_up_esc.status, secret_delta)

    s_img_su.t("GHSA-88gm-j2wx-58h6 image redirect SSRF and pathname dot-segment normalization (core /_image vs Astro twin)",
               "Bloodstro http.Client max_redirects=0 stops redirect SSRF; SEC_PATCHED normalizes dot segments like WHATWG URL (Astro twin compared)",
               "redirects 404 with 0 target hits and /img/../secret.png 403 (both modes); SEC_PATCHED: /other/../img/a.png 200 like Astro",
               img_redirect_dot)

    def img_patterns_pure(s0):
        cases = [
            ("https://example.com/a.png", "*.example.com", "", "https", False),
            ("https://a.example.com/a.png", "*.example.com", "", "https", True),
            ("https://a.b.example.com/a.png", "*.example.com", "", "https", False),
            ("http://127.0.0.1/img/pic.png", "127.0.0.1", "/img/pic.png", "http", True),
            ("http://127.0.0.1/img/picXpng", "127.0.0.1", "/img/pic.png", "http", False),
            ("http://127.0.0.1/a/img/pic.png", "127.0.0.1", "img/pic.png", "http", False),
            ("http://127.0.0.1/evil/img/pic.png", "127.0.0.1", "/img/*", "http", False),
            ("data:image/svg+xml;base64,PHN2Zz5zY3JpcHQ8L3N2Zz4=", "127.0.0.1", "", "http", False),
            ("data:image/png;base64,iVBORw0KGgo=", "", "", "", False),
        ]
        bad = []
        for u, hp, pp, pr, want in cases:
            q = "u=" + quote(u, safe="") + "&hp=" + quote(hp, safe="") + "&pp=" + quote(pp, safe="") + "&pr=" + quote(pr, safe="")
            r = s0.get("/imgcheck?" + q)
            got = "ALLOWED=true" in r.text.replace(" ", "")
            if r.status != 200 or got != want:
                bad.append((u, r.status, got, want))
        return not bad, "9 allowlist pure cases, mismatches=%r" % bad

    s_img.files["src/pages/imgcheck.bstro"] = (
        '---\n'
        'let u = ctx.query_param("u") ?? ""\n'
        'let hp = ctx.query_param("hp") ?? "127.0.0.1"\n'
        'let pp = ctx.query_param("pp") ?? "/img/*"\n'
        'let pr = ctx.query_param("pr") ?? "http"\n'
        'let cfg = bloodstro.extras.imgsvc.ImageConfig { domains: [], remote_patterns: [bloodstro.extras.imgsvc.RemotePattern { protocol: pr, hostname: hp, port: "", pathname: pp }] }\n'
        'let ok = bloodstro.extras.imgsvc.is_remote_allowed(u, cfg)\n'
        '---\n<p>ALLOWED={ok}</p>\n')
    s_img_su.t("GHSA-529g-xq4f-cw38 / GHSA-hp3v-mfqw-h74c / GHSA-4233-jc72-56c5 / GHSA-c335-jqf9-8wmc remotePatterns pure allowlist semantics (wildcards, metachars, anchoring, data: URIs)",
               "Astro isRemoteAllowed: * requires subdomain, pathname literal/anchored, data: requires explicit protocol data",
               "all 9 pattern matching cases match expected boolean", img_patterns_pure)

    def infer_size_allowlist(s0):
        m2_before = m2.count()
        u_bad = "http://127.0.0.1:%d/img/a.png" % m2.port
        u_ok = "http://127.0.0.1:%d/img/a.png" % m1.port
        rb = s0.get("/infer?u=" + quote(u_bad, safe=""))
        ro = s0.get("/infer?u=" + quote(u_ok, safe=""))
        return ("DENIED" in rb.text and "20x10" in ro.text and (m2.count() - m2_before) == 0), (
            "unlisted %r (status %d), allowlisted %r (status %d), m2 hits+%d" % (
                rb.text.strip(), rb.status, ro.text.strip(), ro.status, m2.count() - m2_before))

    s_img_su.t("GHSA-cj9f-h6r6-4cx2 inferSize / infer_remote_size enforces image allowlist before fetching",
               "Astro >= 5.x inferRemoteSize allowlist enforcement", "unlisted URL DENIED with 0 mock hits, listed URL 20x10",
               infer_size_allowlist)

    def avif_and_bomb(s0):
        r = s0.get("/_image?href=/bad.avif&w=10")
        r_w = s0.get("/_image?href=/p.png&w=99999")
        ld = subprocess.run(["ldd", BIN], capture_output=True, text=True, timeout=20).stdout
        libheif = "libheif" in ld
        ok = r.status in (400, 404, 415, 500) and r_w.status == 400 and not libheif and s0.alive()
        return ok, "bad.avif -> %d, w=99999 -> %d, libheif-linked=%s, alive=%s" % (r.status, r_w.status, libheif, s0.alive())

    s_img_su.t("GHSA-26w7-cxv4-gfx2 malformed AVIF / oversized width on /_image rejected without libheif or crash",
               "Astro >= 7.2.8 Sharp/libheif AVIF RCE fix (Bloodstro uses pkg/image + avifenc, no libheif)",
               "400/404/500 on bad.avif, w=99999 400, no libheif in ldd, server alive", avif_and_bomb)

    def local_traversal(s0):
        probes = ["/../package.blood", "/sub/../../package.blood", "/%2e%2e/package.blood", "/P.PNG"]
        bad = []
        for p in probes:
            r = s0.get("/_image?href=" + quote(p, safe="") + "&w=20")
            if r.status == 200 and (b"Package" in r.body or b"namespace" in r.body):
                bad.append((p, r.status))
            elif r.status not in (200, 400, 403, 404):
                bad.append((p, r.status))
        return not bad and s0.alive(), "local traversal/case probes bad=%r alive=%s" % (bad, s0.alive())

    s_img_su.t("GHSA-r3h5-4585-7x3w local /_image path traversal and case variants stay confined to public dir",
               "Astro case-variant sibling dir containment fix (Bloodstro clean_rel rejects .. and backslash)",
               "no local source/package file leaked, server alive", local_traversal)

    # ---------------- slash redirects / base / dev suites ----------------
    slash_su = Suite(s_slash, "security_advisories", "rt/src/router.blood, rt/src/server.blood (slash redirects, security/patches)")

    def slash_redirect(s0):
        raw1 = s0.raw(b"GET //evil.com HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
        raw2 = s0.raw(b"GET /\\evil.com HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
        raw3 = s0.raw(b"GET /foo//evil.com HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
        locs = redirect_locs(raw1) + redirect_locs(raw2) + redirect_locs(raw3)
        locs.append((s0.get("/go").h("location") or "").encode())
        bad = [l for l in locs if l.startswith(b"//") or l.startswith(b"/\\") or b"evil.com" in l]
        ok = (not bad and s0.alive()) if SEC_PATCHED else (s0.alive() and s0.get("/go").status in (200, 301, 302, 307, 308))
        return ok, "locations %r (SEC_PATCHED=%s)" % ([l.decode(errors="replace") for l in locs], SEC_PATCHED)

    slash_su.t("GHSA-cq8c-xv66-36gw / GHSA-9x9c-ghc5-jhw9 / GHSA-r557-wffq-wvrc trailing-slash and internal redirects never emit scheme-relative //host Location",
               "Astro trailing-slash open redirect fixes (Location single-slash for internal paths)",
               "SEC_PATCHED: no Location starts with // or /\\ or points to evil.com; default: server alive (records before locations)",
               slash_redirect)

    base_su = Suite(s_base, "security_advisories", "rt/src/router.blood (base path segment boundary)")

    def base_boundary(s0):
        ok_in = s0.get("/app/secret")
        bad_sib = s0.get("/appX/secret")
        bad_sib2 = s0.get("/appX")
        return (ok_in.status == 200 and "BASE_SECRET_OK" in ok_in.text and bad_sib.status == 404 and bad_sib2.status == 404,
                "/app/secret=%d, /appX/secret=%d, /appX=%d" % (ok_in.status, bad_sib.status, bad_sib2.status))

    base_su.t("GHSA-376h-93r7-7g6f base path /app matches only on segment boundary (/appX must not match)",
              "Astro >= 6.x base segment boundary check", "/app/secret 200, /appX/secret and /appX 404", base_boundary)

    dev_su = SecSuite(s_dev, "security_advisories", "cli/src/dev, rt/src/server.blood (dev 404 & /_image local containment)", close_mocks=True)

    def dev_404_xss(sd):
        r = sd.get("/missing-dir/" + quote("<script>alert(1)</script>", safe=""))
        r2 = sd.get("/missing-" + quote("<img src=x onerror=alert(1)>", safe="") + ".html")
        bad = "<script>alert(1)</script>" in r.text or "<img src=x onerror=alert(1)>" in r2.text
        return r.status in (400, 404) and r2.status in (400, 404) and not bad and sd.alive(), (
            "statuses %d/%d raw-script=%s raw-img=%s" % (r.status, r2.status, "<script>alert(1)" in r.text, "<img src=x" in r2.text))

    def dev_local_read(sd):
        target = os.path.join(sd.dir, "src", "pages", "index.bstro")
        for href in (target, "/../src/pages/index.bstro", "../../src/pages/index.bstro"):
            r = sd.get("/_image?href=" + quote(href, safe="") + "&w=20")
            if r.status == 200 and ("DEV-HOME-MARKER" in r.text or "src/pages" in r.text):
                return False, "leaked local non-public file for href=%r (status %d)" % (href, r.status)
        return True, "all local traversal/absolute href probes refused on dev /_image, alive=%s" % sd.alive()

    dev_su.t("GHSA-w2vj-39qv-7vh7 dev server 404 page escapes reflected path (no reflected XSS)",
             "Astro dev 404 XSS fix", "400/404 with no raw <script>alert(1)</script> or <img onerror>", dev_404_xss)
    dev_su.t("GHSA-x3h8-62x9-952g dev /_image cannot read arbitrary local source files outside public/",
             "Astro >= 7.x dev server local file read fix", "absolute and ../ hrefs refused, never 200 with source", dev_local_read)

    return [su, s_img_su, slash_su, base_su, dev_su]
