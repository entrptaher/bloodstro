"""content: remote image `inferSize` (PARITY_PLAN row 95) — loaders `infer_remote_size` / `remote_source` and the
`/_image` endpoint make real HTTP fetches against a local mock origin with hit counters, following allowlisted
redirects per hop and refusing disallowed initial URLs / disallowed redirect targets with ZERO requests to them.
Compared against live Astro 7.5.3 (static `<Image inferSize>` / `getImage` build and live server `/_image`).

The compiler `<Image inferSize>` template wiring lives in cli/src/builtins.blood + gen.blood (cross-owner files);
`INFERSIZE_TPL=1` adds the full `<Image>` template suites once the patch in ops/results/infer-ctx.md is applied.
"""
import html
import http.server
import os
import re
import shutil
import struct
import threading
import zlib
from urllib.parse import quote
from lib import *
from lib import _cleanup
import _twin

DOC = ("docs.astro.build/en/guides/images/#inferringsize-remotesize (astro/dist/assets/utils/remoteProbe.js, "
       "astro/dist/assets/utils/redirectValidation.js, astro/dist/assets/endpoint/generic.js, loadImage.js)")


def make_png(w, h):
    rows = b""
    for y in range(h):
        rows += b"\x00" + b"".join(bytes([(x * 5 + y * 3) % 256, (x * 7) % 256, (y * 11) % 256]) for x in range(w))

    def ch(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b"")


PNG_PIC = make_png(64, 37)
PNG_ALT = make_png(120, 80)
PNG_SECRET = make_png(13, 7)
SVG_DOC = b'<svg xmlns="http://www.w3.org/2000/svg" width="57" height="23" viewBox="0 0 57 23"></svg>'


def _httpsrv(port, handler_cls):
    class Srv(http.server.ThreadingHTTPServer):
        allow_reuse_address = True
        daemon_threads = True
    return Srv(("127.0.0.1", port), handler_cls)


class OriginMock:
    """HTTP origin recording every path; serves PNG/SVG on /img/* plus redirects and non-image bodies."""

    def __init__(self, port, evil_port):
        self.port = port
        self.evil_port = evil_port
        self.hits = []
        self.lock = threading.Lock()
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, code, body, ctype="text/plain", extra=None):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                for k, v in (extra or []):
                    self.send_header(k, v)
                self.end_headers()
                try:
                    self.wfile.write(body)
                except BrokenPipeError:
                    pass

            def do_GET(self):
                with outer.lock:
                    outer.hits.append(self.path)
                p = self.path.split("?", 1)[0]
                if p == "/img/pic.png":
                    return self.reply(200, PNG_PIC, "image/png")
                if p == "/img/alt.png":
                    return self.reply(200, PNG_ALT, "image/png")
                if p == "/img/s.svg":
                    return self.reply(200, SVG_DOC, "image/svg+xml")
                if p == "/img/r1":
                    return self.reply(302, b"", extra=[("Location", "r2")])
                if p == "/img/r2":
                    return self.reply(307, b"", extra=[("Location", "alt.png")])
                if p == "/img/evil-redir":
                    return self.reply(302, b"", extra=[("Location", "http://127.0.0.1:%d/secret.png" % outer.evil_port)])
                if p == "/img/meta-redir":
                    return self.reply(302, b"", extra=[("Location", "http://169.254.169.254/latest/meta-data/iam/security-credentials/")])
                if p == "/img/loop":
                    return self.reply(308, b"", extra=[("Location", "/img/loop")])
                if p == "/img/noloc":
                    return self.reply(302, b"", extra=[])
                if p == "/img/gone.png":
                    return self.reply(404, b"gone")
                if p == "/img/plain.txt":
                    return self.reply(200, b"this is plain text, not an image at all", "text/plain")
                if p == "/secret.png":
                    return self.reply(200, PNG_SECRET, "image/png")
                return self.reply(404, b"not found")

        self.handler_cls = H
        self.srv = None
        self.thread = None

    def start(self):
        self.srv = _httpsrv(self.port, self.handler_cls)
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()
        return self

    def count(self, prefix=None):
        with self.lock:
            if prefix is None:
                return len(self.hits)
            return sum(1 for h in self.hits if h.split("?", 1)[0] == prefix)

    def stop(self):
        if self.srv is not None:
            try:
                self.srv.shutdown()
                self.srv.server_close()
            except Exception:
                pass
            self.srv = None


class EvilMock:
    """Unlisted port on 127.0.0.1: any request here is an allowlist / SSRF breach, counted."""

    def __init__(self, port):
        self.port = port
        self.hits = []
        self.lock = threading.Lock()
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                with outer.lock:
                    outer.hits.append(self.path)
                body = PNG_SECRET
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except BrokenPipeError:
                    pass

        self.handler_cls = H
        self.srv = None
        self.thread = None

    def start(self):
        self.srv = _httpsrv(self.port, self.handler_cls)
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()
        return self

    def count(self):
        with self.lock:
            return len(self.hits)

    def stop(self):
        if self.srv is not None:
            try:
                self.srv.shutdown()
                self.srv.server_close()
            except Exception:
                pass
            self.srv = None


def cfg_blood(mport):
    return (
        "bloodstro.extras.imgsvc.ImageConfig { remote_patterns: [bloodstro.extras.imgsvc.RemotePattern "
        '{ protocol: "http", hostname: "127.0.0.1", port: "%d", pathname: "/img/*" }] }'
    ) % mport


def image_fn_config(mport):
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
    ) % mport


def prerender_page(mport, eport):
    cfg = cfg_blood(mport)
    base = "http://127.0.0.1:%d" % mport
    return """---
let cfg = @CFG@
let a = try { let d = bloodstro.loaders.net.infer_remote_size("@BASE@/img/pic.png", cfg.clone())?; let w = d.0; let h = d.1; "${w}x${h}" } catch { e => "ERR ${e.message}" }
let af = try { let d = bloodstro.loaders.net.infer_remote_size("@BASE@/img/pic.png", cfg.clone())?; d.2 } catch { _ => "err" }
let b = try { let d = bloodstro.loaders.net.infer_remote_size("@BASE@/img/r1", cfg.clone())?; let w = d.0; let h = d.1; "${w}x${h}" } catch { e => "ERR ${e.message}" }
let c = try { let d = bloodstro.loaders.net.infer_remote_size("@BASE@/img/s.svg", cfg.clone())?; let w = d.0; let h = d.1; "${w}x${h}" } catch { e => "ERR ${e.message}" }
let u1 = try { bloodstro.loaders.net.infer_remote_size("http://127.0.0.1:@EPORT@/secret.png", cfg.clone())?; "ALLOWED" } catch { e => if e.message.contains("is not allowed") { "DENIED" } else { "OTHER ${e.message}" } }
let u2 = try { bloodstro.loaders.net.infer_remote_size("@BASE@/img/evil-redir", cfg.clone())?; "ALLOWED" } catch { e => if e.message.contains("is not allowed") { "DENIED" } else { "OTHER ${e.message}" } }
let u3 = try { bloodstro.loaders.net.infer_remote_size("@BASE@/img/meta-redir", cfg.clone())?; "ALLOWED" } catch { e => if e.message.contains("is not allowed") { "DENIED-SSRF" } else { "OTHER ${e.message}" } }
let u4 = try { bloodstro.loaders.net.infer_remote_size("http://127.0.0.1:@MPORT@/secret.png", cfg.clone())?; "ALLOWED" } catch { e => if e.message.contains("is not allowed") { "DENIED-PATH" } else { "OTHER ${e.message}" } }
let cap = try { bloodstro.loaders.net.infer_remote_size("@BASE@/img/loop", cfg.clone())?; "LOOP-OK" } catch { e => if e.message.contains("maximum redirect depth") { "LOOP-REFUSED" } else { "LOOP-OTHER ${e.message}" } }
let noloc = try { bloodstro.loaders.net.infer_remote_size("@BASE@/img/noloc", cfg.clone())?; "NOLOC-OK" } catch { e => if e.message.contains("missing Location") { "NOLOC-REFUSED" } else { "NOLOC-OTHER ${e.message}" } }
let plain = try { bloodstro.loaders.net.infer_remote_size("@BASE@/img/plain.txt", cfg.clone())?; "PLAIN-OK" } catch { e => if e.message.contains("dimensions") { "PLAIN-NOMETA" } else { "PLAIN-OTHER ${e.message}" } }
let rs = try { let r = bloodstro.loaders.net.remote_source("@BASE@/img/r1", cfg)?; let w = r.1; let h = r.2; let f = r.3.clone(); let okb = r.0.len() > 24; "RS ${w}x${h}:${f}:${okb}" } catch { e => "RS-ERR ${e.message}" }
---
<p id="d">{a}|{b}|{c}</p>
<p id="f">{af}</p>
<p id="neg">{u1}|{u2}|{u3}|{u4}</p>
<p id="cap">{cap}|{noloc}|{plain}</p>
<p id="rs">{rs}</p>
""".replace("@CFG@", cfg).replace("@BASE@", base).replace("@EPORT@", str(eport)).replace("@MPORT@", str(mport))


ASTRO_STATIC_PAGE = """---
import { getImage, Image } from 'astro:assets';
const base = 'http://127.0.0.1:@MPORT@';
const a = await getImage({ src: base + '/img/pic.png', inferSize: true, alt: 'a' });
const b = await getImage({ src: base + '/img/r1', inferSize: true, alt: 'b' });
const c = await getImage({ src: base + '/img/s.svg', inferSize: true, alt: 'c' });
---
<p id="d">{a.options.width}x{a.options.height}|{b.options.width}x{b.options.height}|{c.options.width}x{c.options.height}</p>
<div id="im"><Image src={base + '/img/pic.png'} inferSize={true} alt="p" /></div>
"""


def pfield(text, pid):
    m = re.search(r'<p id="%s">([^<]*)</p>' % pid, text)
    return html.unescape(m.group(1)) if m else None


def img_attrs(tag):
    return dict(re.findall(r'([\w-]+)="([^"]*)"', tag))


def img_dims_bytes(b):
    if len(b) >= 24 and b[:4] == b"\x89PNG":
        return struct.unpack(">II", b[16:24])
    return None


class StaticInferSuite(Suite):
    def __init__(self, site, mport, eport):
        super().__init__(site, "content_infersize", "loaders/src/images.blood, loaders/src/net.blood (infer_remote_size, fetch_remote)")
        self.mport, self.eport = mport, eport
        self.m_ok = OriginMock(mport, eport)
        self.m_evil = EvilMock(eport)
        self.ast_dims = None
        self.ast_img_tag = ""
        self.ast_built = False
        self.ast_log = ""
        self.ast_neg_build_failed = False
        self.ast_neg_evil_hits = -1
        self.m_at_stop = -1
        self.evil_at_stop = -1

    def run(self):
        mdir = neg_dir = None
        self.m_ok.start()
        self.m_evil.start()
        try:
            mdir = _twin.astro_project("content-infersize-static", {
                "src/pages/astroinfer.astro": ASTRO_STATIC_PAGE.replace("@MPORT@", str(self.mport)),
            }, "export default { output: 'static', devToolbar: { enabled: false }, image: { remotePatterns: [{ protocol: 'http', hostname: '127.0.0.1', port: '%d', pathname: '/img/*' }] } };\n" % self.mport)
            rc, log = _twin.astro_build(mdir)
            self.ast_built = rc == 0
            self.ast_log = log
            if self.ast_built:
                idx = os.path.join(mdir, "dist", "astroinfer", "index.html")
                if os.path.exists(idx):
                    txt = open(idx).read()
                    self.ast_dims = pfield(txt, "d")
                    m = re.search(r'<div id="im">(.*?)</div>', txt, re.S)
                    self.ast_img_tag = m.group(1) if m else ""

            neg_dir = _twin.astro_project("content-infersize-neg", {
                "src/pages/n.astro": "---\nimport { Image } from 'astro:assets';\n---\n<Image src={'http://127.0.0.1:%d/secret.png'} inferSize={true} alt=\"x\" />\n" % self.eport,
            }, "export default { output: 'static', devToolbar: { enabled: false }, image: { remotePatterns: [{ protocol: 'http', hostname: '127.0.0.1', port: '%d', pathname: '/img/*' }] } };\n" % self.mport)
            ebefore = self.m_evil.count()
            nrc, _ = _twin.astro_build(neg_dir)
            self.ast_neg_build_failed = nrc != 0
            self.ast_neg_evil_hits = self.m_evil.count() - ebefore

            built = self.site.build()
            self.site.build_ok = built
            self.m_at_stop = self.m_ok.count()
            self.evil_at_stop = self.m_evil.count()
            self.m_ok.stop()
            self.m_evil.stop()
            started = built and self.site.start()
            for name, a_ref, expected, fn, suspect, repro in self.tests:
                if not built or not started:
                    record(self.area, name, a_ref, expected, False,
                           "fixture build=%s start=%s: %s" % (built, started, tail(self.site.build_log, 400)), "", suspect)
                else:
                    try:
                        ok, actual = fn(self.site)
                    except Exception as e:  # noqa
                        ok, actual = False, "exception: %r" % (e,)
                    record(self.area, name, a_ref, expected, ok, actual,
                           "fixture %s (%s)" % (self.site.name, self.site.dir), suspect)
        finally:
            self.site.stop()
            self.m_ok.stop()
            self.m_evil.stop()
            for d in (mdir, neg_dir):
                if d:
                    shutil.rmtree(d, ignore_errors=True)
            _cleanup(self.site, self.area, [t[0] for t in self.tests])


class SrvSuite(Suite):
    def __init__(self, site, astro, mport, eport):
        super().__init__(site, "content_infersize", "loaders/src/images.blood, loaders/src/net.blood (respond_with_fetch, redirect loop)")
        self.astro = astro
        self.mport, self.eport = mport, eport
        self.m_ok = OriginMock(mport, eport)
        self.m_evil = EvilMock(eport)
        self.a_ok = False

    def run(self):
        self.m_ok.start()
        self.m_evil.start()
        self.a_ok = self.astro.build() and self.astro.start()
        try:
            super().run()
        finally:
            self.site.stop()
            self.astro.stop()
            self.m_ok.stop()
            self.m_evil.stop()


def suites():
    mport = fixed_port("content_infersize", 0)
    eport = fixed_port("content_infersize", 1)
    aport = fixed_port("content_infersize", 2)
    base = "http://127.0.0.1:%d" % mport

    st = Site("content-infersize-prerender", {"src/pages/infer.bstro": prerender_page(mport, eport)}, output="static")
    ss = StaticInferSuite(st, mport, eport)

    def pr_dims(s):
        d = pfield(s.get("/infer").text, "d")
        return d == ss.ast_dims and d == "64x37|120x80|57x23", "blood=%r astro(getImage inferSize)=%r" % (d, ss.ast_dims)
    ss.t("prerender loader infer_remote_size real HTTP fetch at build matches Astro getImage({inferSize:true}) dims (direct, redirect chain, SVG)",
         DOC, "64x37|120x80|57x23 equal to Astro build", pr_dims)

    def pr_fmt(s):
        f = pfield(s.get("/infer").text, "f")
        tag = re.search(r"<img\b[^>]*>", ss.ast_img_tag)
        a = img_attrs(tag.group(0)) if tag else {}
        return f == "png" and (a.get("width"), a.get("height")) == ("64", "37"), "format=%r astro <Image> tag=%r" % (f, ss.ast_img_tag)
    ss.t("infer_remote_size format string is png for PNG; Astro <Image inferSize> renders width=64 height=37",
         DOC, "png and Astro <Image> width=64 height=37", pr_fmt)

    def pr_prerendered(s):
        t1 = s.get("/infer").text
        t2 = s.get("/infer").text
        same = ss.m_ok.count() == ss.m_at_stop
        ok = pfield(t1, "d") == "64x37|120x80|57x23" and pfield(t2, "d") == "64x37|120x80|57x23" and same
        return ok, "served dims=%r origin_hits_unchanged_after_stop=%s (%d vs %d)" % (pfield(t1, "d"), same, ss.m_ok.count(), ss.m_at_stop)
    ss.t("remote size is baked at prerender: origin mocks are stopped before serving and page still serves exact dims",
         DOC + " (Astro prerenders inferSize at build time)", "exact dims served with mock origins offline", pr_prerendered)

    def pr_neg(s):
        neg = pfield(s.get("/infer").text, "neg")
        return neg == "DENIED|DENIED|DENIED-SSRF|DENIED-PATH" and ss.evil_at_stop == 0 and ss.m_ok.count("/secret.png") == 0, \
            "neg=%r evil_hits_during_build=%s secret_path_hits=%d" % (neg, ss.evil_at_stop, ss.m_ok.count("/secret.png"))
    ss.t("prerender negative: unlisted host/port/path, unlisted redirect target and metadata-IP redirect refused at allowlist (0 disallowed fetches)",
         "astro/dist/assets/utils/remoteProbe.js isRemoteAllowed + redirectValidation.js per-hop isRemoteAllowed",
         "DENIED|DENIED|DENIED-SSRF|DENIED-PATH with 0 evil-origin and 0 /secret.png fetches", pr_neg)

    def pr_cap(s):
        cap = pfield(s.get("/infer").text, "cap")
        loop_hits = ss.m_ok.count("/img/loop")
        return cap == "LOOP-REFUSED|NOLOC-REFUSED|PLAIN-NOMETA" and loop_hits == 11, "cap=%r loop_requests=%d (Astro redirectLimit=10 => 11 requests)" % (cap, loop_hits)
    ss.t("prerender redirect limits: max 10 redirects (11 requests then refuse), missing Location refused, non-image body fails metadata probe",
         "astro/dist/assets/utils/redirectValidation.js redirectLimit=10, onMissingLocationHeader; remoteProbe.js NoImageMetadata",
         "LOOP-REFUSED|NOLOC-REFUSED|PLAIN-NOMETA and exactly 11 /img/loop requests", pr_cap)

    def pr_rs(s):
        rs = pfield(s.get("/infer").text, "rs")
        return rs == "RS 120x80:png:true", "rs=%r" % rs
    ss.t("net.remote_source returns fetched bytes + probed width/height/format of redirect target in one helper",
         "loaders/src/images.blood remote_source", "RS 120x80:png:true", pr_rs)

    def astro_neg(s):
        return ss.ast_neg_build_failed and ss.ast_neg_evil_hits == 0, "astro_negative_build_failed=%s evil_hits=%d" % (ss.ast_neg_build_failed, ss.ast_neg_evil_hits)
    ss.t("Astro 7.5.3 reference check: <Image inferSize> on unlisted host fails build with 0 requests to unlisted host",
         "astro/dist/assets/internal.js RemoteImageNotAllowed + remoteProbe.js", "build fails and 0 evil fetches", astro_neg)

    suites_out = [ss]

    infer_srv = """---
let u = ctx.query_param("u") ?? ""
let cfg = @CFG@
let res = try { let d = bloodstro.loaders.net.infer_remote_size(u, cfg)?; let w = d.0; let h = d.1; let f = d.2.clone(); "OK ${w}x${h} ${f}" } catch { e => if e.message.contains("is not allowed") { "DENIED" } else { "FAIL ${e.message}" } }
---
<p>{res}</p>
""".replace("@CFG@", cfg_blood(mport))

    srv_site = Site("content-infersize-server", {
        "bloodstro.config.blood": image_fn_config(mport),
        "src/pages/infer.bstro": infer_srv,
        "src/pages/index.bstro": "<p>S</p>\n",
    }, output="server")
    astro_srv = _twin.AstroServer("content-infersize-srv-twin", {"src/pages/index.astro": "---\n---\n<p>T</p>\n"}, aport,
                                  extra=", image: { remotePatterns: [{ protocol: 'http', hostname: '127.0.0.1', port: '%d', pathname: '/img/*' }] }" % mport)
    srv_su = SrvSuite(srv_site, astro_srv, mport, eport)

    def server_infer_ok(s):
        before = srv_su.m_ok.count("/img/pic.png")
        r = s.get("/infer?u=" + quote(base + "/img/pic.png", safe=""))
        after = srv_su.m_ok.count("/img/pic.png")
        m = re.search(r"<p>([^<]*)</p>", r.text)
        body = m.group(1) if m else r.text
        return r.status == 200 and body == "OK 64x37 png" and after - before >= 1, "status=%d body=%r mock_pic_hits+%d" % (r.status, body, after - before)
    srv_su.t("server route infer_remote_size makes a live HTTP request to an allowed origin and returns probed dims",
             DOC, "OK 64x37 png and origin hit counter increases", server_infer_ok)

    def server_infer_redirect(s):
        r1_b, r2_b, alt_b = srv_su.m_ok.count("/img/r1"), srv_su.m_ok.count("/img/r2"), srv_su.m_ok.count("/img/alt.png")
        r = s.get("/infer?u=" + quote(base + "/img/r1", safe=""))
        m = re.search(r"<p>([^<]*)</p>", r.text)
        body = m.group(1) if m else r.text
        deltas = (srv_su.m_ok.count("/img/r1") - r1_b, srv_su.m_ok.count("/img/r2") - r2_b, srv_su.m_ok.count("/img/alt.png") - alt_b)
        return body == "OK 120x80 png" and all(d >= 1 for d in deltas), "body=%r hop hits deltas=%r" % (body, deltas)
    srv_su.t("server route infer_remote_size follows allowlisted relative 302->307 redirect chain fetching every hop over HTTP",
             "astro/dist/assets/utils/redirectValidation.js fetchWithRedirects", "OK 120x80 png and each hop requested",
             server_infer_redirect)

    def server_infer_denied(s):
        eb = srv_su.m_evil.count()
        r1 = s.get("/infer?u=" + quote("http://127.0.0.1:%d/secret.png" % eport, safe=""))
        e1 = srv_su.m_evil.count() - eb
        rb = srv_su.m_ok.count("/img/evil-redir")
        eb = srv_su.m_evil.count()
        r2 = s.get("/infer?u=" + quote(base + "/img/evil-redir", safe=""))
        e2 = srv_su.m_evil.count() - eb
        rb_delta = srv_su.m_ok.count("/img/evil-redir") - rb
        b1 = re.search(r"<p>([^<]*)</p>", r1.text)
        b2 = re.search(r"<p>([^<]*)</p>", r2.text)
        t1, t2 = b1.group(1) if b1 else r1.text, b2.group(1) if b2 else r2.text
        return t1 == "DENIED" and t2 == "DENIED" and e1 == 0 and e2 == 0 and rb_delta == 1, \
            "initial=%r (evil+%d) redir=%r (evil+%d, hop1+%d)" % (t1, e1, t2, e2, rb_delta)
    srv_su.t("server negative: unlisted URL and allowed->unlisted redirect refused at runtime with 0 requests to unlisted target",
             DOC, "DENIED twice, 0 evil hits, exactly 1 first-hop request", server_infer_denied)

    def im(u, w=32):
        return "/_image?href=%s&w=%d&f=png" % (quote(u, safe=""), w)

    def img_ok_redirect(s):
        rb = srv_su.m_ok.count("/img/r1")
        br = s.get(im(base + "/img/r1", 40))
        rblood = srv_su.m_ok.count("/img/r1") - rb
        bh = img_dims_bytes(br.body)
        ab = srv_su.m_ok.count("/img/r1")
        ar = astro_srv.req(im(base + "/img/r1", 40)) if srv_su.a_ok else None
        ah = img_dims_bytes(ar.body) if ar is not None else None
        a_redir_hits = srv_su.m_ok.count("/img/r1") - ab
        ok = (br.status == 200 and br.h("content-type").startswith("image/png") and bh is not None and bh[0] == 40
              and rblood >= 1 and ar is not None and ar.status == 200 and ar.h("content-type").startswith("image/") and ah is not None and ah[0] == 40 and a_redir_hits >= 1)
        return ok, "blood=%d %s dims=%s (r1+%d) astro=%s dims=%s (r1+%d)" % (
            br.status, br.h("content-type"), bh, rblood, ar.status if ar else None, ah, a_redir_hits)
    srv_su.t("/_image follows allowlisted redirects like Astro's live /_image (both 200 resized image/png)",
             "astro/dist/assets/endpoint/loadImage.js loadImage + redirectValidation.js", "both 200 image/png width 40", img_ok_redirect)

    def img_allowlisted_source(s):
        br = s.get(im(base + "/img/pic.png", 32))
        ar = astro_srv.req(im(base + "/img/pic.png", 32)) if srv_su.a_ok else None
        bh, ah = img_dims_bytes(br.body), img_dims_bytes(ar.body) if ar is not None else None
        return br.status == 200 and ar is not None and ar.status == 200 and bh is not None and ah is not None and bh[0] == 32 and ah[0] == 32, \
            "blood=%d %s dims=%s astro=%s dims=%s" % (br.status, br.h("content-type"), bh, ar.status if ar else None, ah)
    srv_su.t("/_image fetches allowed remote PNG over HTTP and transforms it (width 32, PNG, like Astro twin)",
             "astro/dist/assets/endpoint/generic.js", "both 200 image/png 32px wide", img_allowlisted_source)

    def img_unlisted(s):
        eb = srv_su.m_evil.count()
        br = s.get(im("http://127.0.0.1:%d/secret.png" % eport))
        e_blood = srv_su.m_evil.count() - eb
        eb = srv_su.m_evil.count()
        ar = astro_srv.req(im("http://127.0.0.1:%d/secret.png" % eport)) if srv_su.a_ok else None
        e_astro = srv_su.m_evil.count() - eb
        sb = srv_su.m_ok.count("/secret.png")
        br2 = s.get(im(base + "/secret.png"))
        sb_delta = srv_su.m_ok.count("/secret.png") - sb
        ar2 = astro_srv.req(im(base + "/secret.png")) if srv_su.a_ok else None
        return (br.status == 403 and ar is not None and ar.status == 403 and e_blood == 0 and e_astro == 0
                and br2.status == 403 and ar2 is not None and ar2.status == 403 and sb_delta == 0), \
            "unlisted: blood=%d astro=%s evil_deltas=%d/%d; path-disallowed: blood=%d astro=%s secret_hits+%d" % (
                br.status, ar.status if ar else None, e_blood, e_astro, br2.status, ar2.status if ar2 else None, sb_delta)
    srv_su.t("/_image refuses unlisted host/port and disallowed pathname with 403 and zero fetches (matches live Astro /_image)",
             "astro/dist/assets/endpoint/generic.js isRemoteAllowed 403 Forbidden", "403/403 and 0 fetches to disallowed targets", img_unlisted)

    def img_redir_ssrf(s):
        eb = srv_su.m_evil.count()
        hb = srv_su.m_ok.count("/img/evil-redir")
        br = s.get(im(base + "/img/evil-redir"))
        e_blood = srv_su.m_evil.count() - eb
        h_blood = srv_su.m_ok.count("/img/evil-redir") - hb
        eb = srv_su.m_evil.count()
        hb = srv_su.m_ok.count("/img/evil-redir")
        ar = astro_srv.req(im(base + "/img/evil-redir")) if srv_su.a_ok else None
        e_astro = srv_su.m_evil.count() - eb
        h_astro = srv_su.m_ok.count("/img/evil-redir") - hb
        mb = s.get(im(base + "/img/meta-redir"))
        ma = astro_srv.req(im(base + "/img/meta-redir")) if srv_su.a_ok else None
        # Status note: Astro 7.5.3 shared.js answers 403 on a disallowed redirect; Blood answers 404 (pinned by
        # security_advisories.py GHSA-88gm-j2wx-58h6). Both refuse before any request to the redirect target.
        return (br.status == 404 and ar is not None and ar.status == 403 and e_blood == 0 and e_astro == 0 and h_blood == 1 and h_astro == 1
                and mb.status == 404 and ma is not None and ma.status == 403), \
            "redir-evil: blood=%d astro=%s evil_deltas=%d/%d hop1_deltas=%d/%d; redir-meta: blood=%d astro=%s" % (
                br.status, ar.status if ar else None, e_blood, e_astro, h_blood, h_astro, mb.status, ma.status if ma else None)
    srv_su.t("/_image blocks redirect SSRF: redirect to unlisted port / metadata IP makes 0 target fetches (Blood 404 per GHSA test, Astro 7.5.3 403)",
         "astro/dist/assets/utils/redirectValidation.js onDisallowedRedirect + endpoint/shared.js (403); security_advisories.py GHSA-88gm-j2wx-58h6 (Blood 404)",
         "Blood 404, Astro 403, 0 fetches to targets, exactly 1 fetch to hop 1 on each side", img_redir_ssrf)

    def img_upstream_404(s):
        bs = s.get(im(base + "/img/gone.png")).status
        at = astro_srv.req(im(base + "/img/gone.png")).status if srv_su.a_ok else None
        return bs == 404 and at == 404, "gone.png: blood=%d astro=%s" % (bs, at)
    srv_su.t("/_image upstream 404 returns 404 Not Found on both Blood and Astro",
         "astro/dist/assets/endpoint/shared.js loadRemoteImage http-error status 404 -> 404 Not Found", "404/404", img_upstream_404)

    suites_out.append(srv_su)

    if os.environ.get("INFERSIZE_TPL") == "1":
        suites_out.extend(tpl_suites(mport, eport))

    return suites_out


def tpl_suites(mport, eport):
    base = "http://127.0.0.1:%d" % mport
    astro_page = (
        "---\nimport { Image } from 'astro:assets';\n---\n"
        '<div id="a"><Image src="' + base + '/img/pic.png" inferSize={true} alt="pic" /></div>\n'
        '<div id="b"><Image src="' + base + '/img/r1" inferSize={true} alt="redir" /></div>\n'
        '<div id="c"><Image src="' + base + '/img/pic.png" width={40} inferSize={true} alt="w" /></div>\n'
    )
    blood_page = (
        "---\nexport prerender = true\n---\n"
        '<div id="a"><Image src="' + base + '/img/pic.png" inferSize={true} alt="pic" /></div>\n'
        '<div id="b"><Image src="' + base + '/img/r1" inferSize={true} alt="redir" /></div>\n'
        '<div id="c"><Image src="' + base + '/img/pic.png" width={40} inferSize={true} alt="w" /></div>\n'
    )
    cfg_str = "export default { output: 'static', devToolbar: { enabled: false }, image: { remotePatterns: [{ protocol: 'http', hostname: '127.0.0.1', port: '%d', pathname: '/img/*' }] } };\n" % mport

    class TplSuite(Suite):
        def __init__(self, site):
            super().__init__(site, "content_infersize", "cli/src/builtins.blood image_body + gen.blood uses_loaders (lead patch)")
            self.a_ok = False
            self.alog = ""
            self.ahtml = ""

        def run(self):
            m2 = OriginMock(mport, eport).start()
            ev2 = EvilMock(eport).start()
            mdir = None
            try:
                mdir = _twin.astro_project("content-infersize-tpl-twin", {"src/pages/t.astro": astro_page}, cfg_str)
                arc, alog = _twin.astro_build(mdir)
                self.a_ok = arc == 0
                self.alog = alog
                fp = os.path.join(mdir, "dist", "t", "index.html")
                if self.a_ok and os.path.exists(fp):
                    self.ahtml = open(fp).read()

                built = self.site.build()
                self.site.build_ok = built
                m2.stop()
                ev2.stop()
                started = built and self.site.start()
                for name, a_ref, expected, fn, suspect, repro in self.tests:
                    if not built or not started or not self.a_ok:
                        record(self.area, name, a_ref, expected, False,
                               "build=%s start=%s astro=%s blood_log=%s astro_log=%s" % (built, started, self.a_ok, tail(self.site.build_log, 250), tail(self.alog, 250)), "", suspect)
                    else:
                        try:
                            ok, actual = fn(self.site)
                        except Exception as e:  # noqa
                            ok, actual = False, "exception: %r" % (e,)
                        record(self.area, name, a_ref, expected, ok, actual, self.site.dir, suspect)
            finally:
                self.site.stop()
                m2.stop()
                ev2.stop()
                if mdir:
                    shutil.rmtree(mdir, ignore_errors=True)
                _cleanup(self.site, self.area, [t[0] for t in self.tests])

    s = Site("content-infersize-tpl", {
        "bloodstro.config.blood": image_fn_config(mport),
        "src/pages/t.bstro": blood_page,
    }, output="static")
    ts = TplSuite(s)

    def tags(t):
        out = {}
        for div in ("a", "b", "c"):
            mm = re.search(r'<div id="%s">(.*?)</div>' % div, t, re.S)
            tag = re.search(r"<img\b[^>]*>", mm.group(1)) if mm else None
            out[div] = img_attrs(tag.group(0)) if tag else {}
        return out

    def cmp_tpl(s0):
        at = tags(ts.ahtml)
        bt = tags(s0.get("/t").text)
        for k in ("a", "b", "c"):
            if not at[k] or not bt[k]:
                return False, "missing img %s: astro=%r blood=%r" % (k, at.get(k), bt.get(k))
            for attr in ("width", "height", "alt"):
                if at[k].get(attr) != bt[k].get(attr):
                    return False, "div %s %s: astro=%r blood=%r (all blood=%r astro=%r)" % (k, attr, at[k].get(attr), bt[k].get(attr), bt, at)
        r = s0.get(bt["a"].get("src", "/missing"))
        return r.status == 200 and r.h("content-type").startswith("image/"), "all dims/alts match; variant fetch %d %s" % (r.status, r.h("content-type"))
    ts.t("<Image inferSize> in templates matches Astro <Image inferSize> width/height/alt (incl. redirect + explicit width)",
         DOC + " (requires lead patch in ops/results/infer-ctx.md)", "identical width/height/alt for a, b, c and 200 local variant", cmp_tpl)

    def neg_build(s0):
        ev = EvilMock(eport).start()
        neg_site = Site("content-infersize-tpl-neg", {
            "bloodstro.config.blood": image_fn_config(mport),
            "src/pages/n.bstro": '---\nexport prerender = true\n---\n<Image src="http://127.0.0.1:%d/secret.png" inferSize={true} alt="x" />\n' % eport,
        }, output="static")
        try:
            ok_b = neg_site.build()
            ev_hits = ev.count()
        finally:
            shutil.rmtree(neg_site.dir, ignore_errors=True)
            ev.stop()
        return not ok_b and ev_hits == 0, "blood_negative_build_failed=%s evil_hits=%d" % (not ok_b, ev_hits)
    ts.t("<Image inferSize> on disallowed host fails Blood build like Astro with 0 fetches to the host",
         DOC + " (requires lead patch)", "build fails, 0 requests to unlisted origin", neg_build)
    return [ts]
