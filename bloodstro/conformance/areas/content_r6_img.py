"""Round 6 images (U3, U4, U12) and <Image>/<Picture> core parity vs Astro 7.5.3:
- U3: image.endpoint.route, custom endpoint entrypoint (config image_endpoint vs Astro endpoint.entrypoint),
  image.dangerouslyProcessSVG false (SVG passthrough, raster refusal 500) and true (SVG rasterization via sharp).
- U4: image.responsiveStyles CSS, image.objectFit / objectPosition defaults, image.layout default, image.breakpoints srcset widths.
- U12: astro:assets getConfiguredImageService (sharp and noop/passthrough) via service_transform, imageConfig fields,
  inferRemoteSize allowlisted dimensions/format and disallowed URL rejection, <Image inferSize> dimensions/format.
- <Image>/<Picture> core note: src is the requested-width variant, default format webp, <Picture layout="full-width">
  narrower than breakpoints emits empty <source srcset> and source-format <img> fallback, fallbackFormat, priority decoding,
  <Image> SVG passthrough, and get_image src/srcset/attributes."""
from lib import *
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import atexit, threading
from urllib.parse import quote
from _twin import AstroServer

AREA = "content_r6_img"
SUSPECT = "extras/src/img.blood, extras/src/imgsvc.blood, cli/src/builtins.blood, cli/src/gen.blood (image endpoint/layout)"
CITE_EP = "https://docs.astro.build/en/reference/configuration-reference/#imageendpoint"
CITE_SVG = "https://docs.astro.build/en/reference/configuration-reference/#imagedangerouslyprocesssvg"
CITE_RESP = "https://docs.astro.build/en/reference/configuration-reference/#imageresponsivestyles"
CITE_BP = "https://docs.astro.build/en/reference/configuration-reference/#imagebreakpoints"
CITE_SVC = "https://docs.astro.build/en/reference/modules/astro-assets/#getconfiguredimageservice"
CITE_REMOTE = "https://docs.astro.build/en/reference/modules/astro-assets/#inferremotesize"
CITE_INFERSIZE = "https://docs.astro.build/en/guides/images/#inferSize"
CITE_CORE = "https://docs.astro.build/en/guides/images/#image-1"

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10" viewBox="0 0 20 10"><rect width="20" height="10" fill="blue"/></svg>\n'
LAYOUT_ATTRS = ("sizes", "alt", "width", "height", "loading", "decoding", "data-astro-image", "data-astro-image-fit", "data-astro-image-pos")


def make_png(w, h):
    import struct, zlib
    rows = b""
    for y in range(h):
        rows += b"\x00" + b"".join(bytes([(x * 7 + y * 3) % 256, (x * 3) % 256, (y * 5) % 256]) for x in range(w))

    def ch(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b"")


def make_jpg(w, h):
    out = os.path.join(TMP, "r6-img-src-%dx%d.jpg" % (w, h))
    script = ("const s = require(process.env.SHARP_NM + '/sharp');"
              "s({create:{width:%d,height:%d,channels:3,background:{r:30,g:80,b:210}}}).jpeg().toFile(process.argv[1]).then(()=>{}, e=>{console.error(e);process.exit(1)})" % (w, h))
    subprocess.run(["node", "-e", script, out], env=dict(ENV, SHARP_NM=ASTRO_DIR + "/node_modules"), check=True, timeout=60)
    return open(out, "rb").read()


def img_dims(b):
    import struct
    if not b:
        return (0, 0)
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", b[16:24])
    if b[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            m = b[i + 1]
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                return (w, h)
            i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        kind = b[12:16]
        if kind == b"VP8X":
            w = 1 + b[24] + (b[25] << 8) + (b[26] << 16)
            h = 1 + b[27] + (b[28] << 8) + (b[29] << 16)
            return (w, h)
        if kind == b"VP8L":
            bits = struct.unpack("<I", b[21:25])[0]
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
        if kind == b"VP8 ":
            w, h = struct.unpack("<HH", b[26:30])
            return (w & 0x3FFF, h & 0x3FFF)
    return (0, 0)


class _TagParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []

    def handle_starttag(self, tag, attrs):
        self.items.append((tag, {k: ("" if v is None else v) for k, v in attrs}))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def tags_in(text, name=None):
    p = _TagParser()
    p.feed(text or "")
    return [a for t, a in p.items if name is None or t == name]


def block(text, bid):
    m = re.search(r'<div id="%s">(.*?)</div>' % bid, text or "", re.S)
    return m.group(1) if m else ""


def div_text(t, bid):
    m = re.search(r'<div id="%s">(.*?)</div>' % bid, t or "", re.S)
    return m.group(1).strip() if m else None


def src_ext(url):
    u = (url or "").split("?", 1)[0]
    return u.rsplit(".", 1)[-1] if "." in u.rsplit("/", 1)[-1] else ""


def srcset_ws(v):
    return sorted(int(x) for x in re.findall(r"(?:^|[\s,])(\d+)w(?:\s|,|$)", v or ""))


def norm_css(t):
    t = re.sub(r"\s+", "", (t or "").replace('"', ""))
    return t.replace(";}", "}")


def image_layer_css(text):
    for m in re.findall(r"<style[^>]*>(.*?)</style>", text or "", re.S):
        if "astro.images" in m:
            return m
    return ""


def build_astro(name, cfg_js, files, pages):
    d = os.path.join(TMP, "astro-" + name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "src", "pages"), exist_ok=True)
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
    open(os.path.join(d, "astro.config.mjs"), "w").write(cfg_js)
    for rel, data in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb" if isinstance(data, bytes) else "w").write(data)
    for pid, body in pages.items():
        p = os.path.join(d, "src", "pages", pid + ".astro")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(body)
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
    out = {}
    for pid in pages:
        fp = os.path.join(d, "dist", pid, "index.html")
        out[pid] = open(fp).read() if os.path.exists(fp) else None
    return {"dir": d, "rc": r.returncode, "log": (r.stdout or "") + (r.stderr or ""), "pages": out}


def blood_cfg(output, fns):
    mode = "Server" if output == "server" else "Static"
    return ("namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n"
            "    bloodstro.rt.Config { site: \"https://fixture.test\", output: .%s }\n}\n\n%s\n") % (mode, fns)


def local_dims(base_dir, src):
    fp = os.path.join(base_dir, "dist", (src or "").lstrip("/"))
    return img_dims(open(fp, "rb").read()) if os.path.exists(fp) else None


class _CleanSuite:
    def __init__(self, suite, cleanups, pre=None):
        self.suite = suite
        self.site = suite.site
        self.cleanups = cleanups
        self.pre = pre

    def run(self):
        if self.pre is not None:
            self.pre()
        try:
            self.suite.run()
        finally:
            for c in self.cleanups:
                try:
                    c()
                except Exception:
                    pass


def ensure_asrv(asrv):
    if asrv.proc is not None:
        return True, ""
    if not asrv.build():
        return False, "astro build failed: " + tail(asrv.log, 400)
    if not asrv.start():
        asrv.stop()
        return False, "astro start failed: " + tail(asrv.log, 400)
    return True, ""


class _FixtureHandler(BaseHTTPRequestHandler):
    body_bytes = b""

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/pic.png":
            b = self.body_bytes
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def log_message(self, *a):
        pass


_FIX_LOCK = threading.Lock()
_FIX_SERVERS = []


def ensure_fixture_servers(port_ok, port_bad, png):
    with _FIX_LOCK:
        if _FIX_SERVERS:
            return
        for port in (port_ok, port_bad):
            handler = type("H%d" % port, (_FixtureHandler,), {"body_bytes": png})
            srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
            _FIX_SERVERS.append(srv)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            atexit.register(srv.shutdown)
            atexit.register(srv.server_close)


def suites():
    out = []
    png300 = make_png(300, 200)
    png80 = make_png(80, 50)
    jpg300 = make_jpg(300, 200)
    port_ok = fixed_port(AREA, 0)
    port_bad = fixed_port(AREA, 3)
    remote_url = "http://127.0.0.1:%d/pic.png" % port_ok
    remote_bad_url = "http://127.0.0.1:%d/pic.png" % port_bad
    rp_blood = 'bloodstro.extras.imgsvc.RemotePattern { protocol: "http", hostname: "127.0.0.1", port: "%d" }' % port_ok
    rp_astro = "{ protocol: 'http', hostname: '127.0.0.1', port: '%d' }" % port_ok

    # ---- Suite A: U4 layout / responsiveStyles / objectFit / objectPosition / breakpoints / priority
    a_cfg_blood = ('pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {\n'
                   '    bloodstro.extras.imgsvc.ImageConfig { responsive_styles: true, object_fit: "contain", object_position: "top", layout: "constrained", breakpoints: [100, 200, 300, 500] }\n'
                   '}')
    a_cfg_astro = """export default { devToolbar: { enabled: false }, image: {
  responsiveStyles: true, objectFit: 'contain', objectPosition: 'top', layout: 'constrained', breakpoints: [100, 200, 300, 500],
} }
"""
    a_astro_body = """---
import { Image, Picture } from 'astro:assets';
import x from '../assets/x.png';
---
<div id="a"><Image src={x} width={120} alt="a" /></div>
<div id="b"><Image src={x} alt="b" layout="full-width" /></div>
<div id="p"><Picture src={x} layout="full-width" alt="p" /></div>
<div id="pr"><Image src={x} width={150} alt="e" priority /></div>
"""
    a_blood_body = """<html><head></head><body>
<div id="a"><Image src="src/assets/x.png" width={120} alt="a" /></div>
<div id="b"><Image src="src/assets/x.png" alt="b" layout="full-width" /></div>
<div id="p"><Picture src="src/assets/x.png" layout="full-width" alt="p" /></div>
<div id="pr"><Image src="src/assets/x.png" width={150} alt="e" priority /></div>
</body></html>
"""
    a_astro = build_astro("r6-img-a", a_cfg_astro, {"src/assets/x.png": png300}, {"s": a_astro_body})
    a_html = a_astro["pages"]["s"] or ""
    su_a = Suite(Site("content-r6-img-a", {
        "bloodstro.config.blood": blood_cfg("static", a_cfg_blood),
        "src/assets/x.png": png300,
        "src/pages/s.bstro": a_blood_body,
    }, output="static"), AREA, SUSPECT)

    def css_check(s):
        if a_astro["rc"] != 0:
            return False, tail(a_astro["log"], 300)
        t = s.get("/s").text
        oc, ac = image_layer_css(t), image_layer_css(a_html)
        same = bool(ac) and norm_css(oc) == norm_css(ac)
        return same, "css equal=%s ours=%d astro=%d" % (same, len(norm_css(oc)), len(norm_css(ac)))
    su_a.t("image.responsiveStyles: true emits Astro's generateImageStylesCSS including objectFit/objectPosition defaults",
           CITE_RESP, "same @layer astro.images CSS as Astro", css_check)

    def layout_img_check(bid):
        def f(s):
            r = s.get("/s")
            if r.status != 200:
                return False, "status %d: %s" % (r.status, r.text[:200])
            oi, ai = tags_in(block(r.text, bid), "img"), tags_in(block(a_html, bid), "img")
            if not oi or not ai:
                return False, "missing img ours=%r astro=%r" % (block(r.text, bid), block(a_html, bid))
            o, a = oi[0], ai[0]
            keys_ok = all(o.get(k) == a.get(k) for k in LAYOUT_ATTRS)
            ws_ok = srcset_ws(o.get("srcset")) == srcset_ws(a.get("srcset"))
            ext_ok = src_ext(o.get("src")) == src_ext(a.get("src")) == "webp"
            extra = True
            if bid == "a":
                extra = (srcset_ws(o.get("srcset")) == [100, 120, 200, 240]
                         and o.get("data-astro-image") == "constrained" and o.get("data-astro-image-fit") == "contain" and o.get("data-astro-image-pos") == "top")
            return keys_ok and ws_ok and ext_ok and extra, "ours=%s ws=%s | astro=%s ws=%s" % ({k: o.get(k) for k in LAYOUT_ATTRS}, srcset_ws(o.get("srcset")), {k: a.get(k) for k in LAYOUT_ATTRS}, srcset_ws(a.get("srcset")))
        return f
    su_a.t("image.layout/objectFit/objectPosition defaults and custom breakpoints set <Image> sizes, data attrs and srcset widths",
           CITE_BP, "same srcset widths and layout attributes as Astro", layout_img_check("a"))
    su_a.t("custom image.breakpoints drive layout=full-width srcset widths on <Image>",
           CITE_BP, "same full-width srcset widths as Astro", layout_img_check("b"))

    def picture_layout(s):
        r = s.get("/s")
        if r.status != 200:
            return False, "status %d" % r.status
        op, ap = tags_in(block(r.text, "p")), tags_in(block(a_html, "p"))
        osrc, asrc = [x for x in op if "type" in x], [x for x in ap if "type" in x]
        oimg, aimg = tags_in(block(r.text, "p"), "img"), tags_in(block(a_html, "p"), "img")
        if not osrc or not asrc or not oimg or not aimg:
            return False, "missing source/img"
        so, sa = osrc[0], asrc[0]
        io, ia = oimg[0], aimg[0]
        ok = (so.get("type") == sa.get("type") == "image/webp" and srcset_ws(so.get("srcset")) == srcset_ws(sa.get("srcset"))
              and all(io.get(k) == ia.get(k) for k in LAYOUT_ATTRS) and src_ext(io.get("src")) == src_ext(ia.get("src")) == "png"
              and srcset_ws(io.get("srcset")) == srcset_ws(ia.get("srcset")))
        fo = s.get(io["src"])
        ad = local_dims(a_astro["dir"], ia.get("src"))
        return ok and img_dims(fo.body) == ad == (300, 200), "ok=%s os=%s as=%s dims=%s/%s" % (ok, so.get("srcset"), sa.get("srcset"), img_dims(fo.body), ad)
    su_a.t("<Picture layout='full-width'> source srcset/type and PNG fallback img match Astro with custom breakpoints",
           CITE_RESP, "same <source>/<img> shape and sizes as Astro", picture_layout)

    def priority(s):
        o = tags_in(block(s.get("/s").text, "pr"), "img")
        a = tags_in(block(a_html, "pr"), "img")
        if not o or not a:
            return False, "missing img"
        keys = ("alt", "width", "height", "loading", "decoding", "fetchpriority")
        same = all(o[0].get(k) == a[0].get(k) for k in keys)
        return same and o[0].get("decoding") == "sync" and o[0].get("fetchpriority") == "high", "ours=%s astro=%s" % (o[0], a[0])
    su_a.t("<Image priority> writes loading=eager, decoding=sync, fetchpriority=high like Astro",
           CITE_CORE, "same priority attributes as Astro", priority)
    out.append(su_a)

    # ---- Suite B: <Image>/<Picture> core on default image config
    b_cfg_blood = "pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {\n    bloodstro.extras.imgsvc.ImageConfig {}\n}"
    b_astro_cfg = "export default { devToolbar: { enabled: false } }\n"
    b_astro_body = """---
import { Image, Picture } from 'astro:assets';
import x from '../assets/x.png';
import t from '../assets/tiny.png';
import j from '../assets/j.jpg';
import lg from '../assets/l.svg';
---
<div id="k1"><Image src={x} width={150} alt="k" /></div>
<div id="k2"><Picture src={j} formats={['webp']} fallbackFormat="png" width={150} alt="j" /></div>
<div id="k3"><Picture src={j} formats={['webp']} width={150} alt="jd" /></div>
<div id="fw"><Picture src={t} layout="full-width" alt="t" /></div>
<div id="k4"><Image src={lg} alt="svg" /></div>
"""
    b_blood_body = """<html><head></head><body>
<div id="k1"><Image src="src/assets/x.png" width={150} alt="k" /></div>
<div id="k2"><Picture src="src/assets/j.jpg" formats="webp" fallbackFormat="png" width={150} alt="j" /></div>
<div id="k3"><Picture src="src/assets/j.jpg" formats="webp" width={150} alt="jd" /></div>
<div id="fw"><Picture src="src/assets/tiny.png" layout="full-width" alt="t" /></div>
<div id="k4"><Image src="src/assets/l.svg" alt="svg" /></div>
</body></html>
"""
    b_assets = {"src/assets/x.png": png300, "src/assets/tiny.png": png80, "src/assets/j.jpg": jpg300, "src/assets/l.svg": SVG}
    b_astro = build_astro("r6-img-b", b_astro_cfg, b_assets, {"c": b_astro_body})
    b_html = b_astro["pages"]["c"] or ""
    su_b = Suite(Site("content-r6-img-b", dict(b_assets, **{
        "bloodstro.config.blood": blood_cfg("static", b_cfg_blood),
        "src/pages/c.bstro": b_blood_body,
    }), output="static"), AREA, SUSPECT)

    def k1(s):
        r = s.get("/c")
        if r.status != 200:
            return False, "status %d" % r.status
        o, a = tags_in(block(r.text, "k1"), "img"), tags_in(block(b_html, "k1"), "img")
        if not o or not a:
            return False, "missing img"
        o, a = o[0], a[0]
        keys = ("alt", "width", "height", "loading", "decoding")
        same = all(o.get(k) == a.get(k) for k in keys)
        osrc = s.get(o.get("src", ""))
        od = img_dims(osrc.body)
        ad = local_dims(b_astro["dir"], a.get("src"))
        no_ss = "srcset" not in o and "srcset" not in a
        return same and no_ss and src_ext(o["src"]) == src_ext(a["src"]) == "webp" and od == ad == (150, 100) and osrc.body[8:12] == b"WEBP", "o=%s dims=%s | a=%s dims=%s" % (o, od, a, ad)
    su_b.t("<Image> default format is webp and src is the requested-width variant (150x100 webp, no srcset)",
           CITE_CORE, "webp src at requested width and Astro's img attributes", k1)

    def pic_fb(bid, want_ext):
        def f(s):
            r = s.get("/c")
            ob, ab = block(r.text, bid), block(b_html, bid)
            os_, as_ = tags_in(ob, "source"), tags_in(ab, "source")
            oi, ai = tags_in(ob, "img"), tags_in(ab, "img")
            if not os_ or not as_ or not oi or not ai:
                return False, "missing source/img"
            keys = ("alt", "width", "height", "loading", "decoding")
            same = (os_[0].get("type") == as_[0].get("type") == "image/webp"
                    and srcset_ws(os_[0].get("srcset")) == srcset_ws(as_[0].get("srcset"))
                    and all(oi[0].get(k) == ai[0].get(k) for k in keys)
                    and src_ext(oi[0].get("src")) == src_ext(ai[0].get("src")) == want_ext)
            od = img_dims(s.get(oi[0]["src"]).body)
            ad = local_dims(b_astro["dir"], ai[0].get("src"))
            return same and od == ad == (150, 100), "os=%s as=%s oi=%s ai=%s dims=%s/%s" % (os_[0], as_[0], oi[0], ai[0], od, ad)
        return f
    su_b.t("<Picture fallbackFormat='png'> uses png <img> fallback and webp <source> like Astro",
           CITE_CORE, "same source type/srcset and png fallback", pic_fb("k2", "png"))
    su_b.t("<Picture> default fallbackFormat for a jpg source is the source format (jpg) like Astro",
           CITE_CORE, "same jpg fallback as Astro", pic_fb("k3", "jpg"))

    def fw_narrow(s):
        r = s.get("/c")
        ob, ab = block(r.text, "fw"), block(b_html, "fw")
        os_, as_ = tags_in(ob, "source"), tags_in(ab, "source")
        oi, ai = tags_in(ob, "img"), tags_in(ab, "img")
        if not os_ or not as_ or not oi or not ai:
            return False, "missing tags ob=%s ab=%s" % (ob, ab)
        so, sa, io, ia = os_[0], as_[0], oi[0], ai[0]
        empty_srcset = ("srcset" in so and so["srcset"] == "" and "srcset" in sa and sa["srcset"] == ""
                        and so.get("type") == sa.get("type") == "image/webp")
        no_img_ss = "srcset" not in io and "srcset" not in ia
        keys = ("alt", "width", "height", "loading", "decoding", "sizes", "data-astro-image")
        attrs_same = all(io.get(k) == ia.get(k) for k in keys)
        od = img_dims(s.get(io["src"]).body)
        ad = local_dims(b_astro["dir"], ia.get("src"))
        return empty_srcset and no_img_ss and attrs_same and src_ext(io["src"]) == src_ext(ia["src"]) == "png" and od == ad == (80, 50), "so=%s sa=%s io=%s dims=%s/%s" % (so, sa, io, od, ad)
    su_b.t("<Picture layout='full-width'> narrower than breakpoints writes empty <source srcset> and source-format <img> fallback",
           CITE_CORE, "srcset='' source and png fallback img without srcset", fw_narrow)

    def svg_passthrough_and_no_css(s):
        r = s.get("/c")
        oi, ai = tags_in(block(r.text, "k4"), "img"), tags_in(block(b_html, "k4"), "img")
        if not oi or not ai:
            return False, "missing svg img"
        o, a = oi[0], ai[0]
        keys = ("alt", "width", "height", "loading", "decoding")
        same = all(o.get(k) == a.get(k) for k in keys)
        fo = s.get(o["src"])
        svg_ok = (src_ext(o["src"]) == "svg" and src_ext(a["src"]) == "svg" and fo.status == 200
                  and fo.body == SVG.encode() and fo.h("content-type").startswith("image/svg+xml"))
        no_css = not image_layer_css(r.text) and not image_layer_css(b_html)
        return same and svg_ok and no_css, "o=%s a=%s body_eq=%s css_present=%s" % (o, a, fo.body == SVG.encode(), bool(image_layer_css(r.text)))
    su_b.t("<Image> SVG passthrough keeps svg src and dimensions like Astro, and responsiveStyles defaults to false",
           CITE_CORE, "svg passthrough and no astro.images CSS", svg_passthrough_and_no_css)
    out.append(su_b)

    # ---- Suite C: U3 custom endpoint.route + custom entrypoint (config image_endpoint) + dangerouslyProcessSVG false
    a1_port = fixed_port(AREA, 1)
    custom_ep_js = """
import { GET as genericGet } from 'astro/assets/endpoint/generic';
import { imageConfig } from 'astro:assets';
export const GET = (ctx) => {
  const u = new URL(ctx.request.url);
  if (u.searchParams.get('tag') === 'custom') return new Response('CUSTOM-ENDPOINT-OK', { status: 202, headers: { 'content-type': 'text/plain' } });
  if (u.searchParams.get('tag') === 'icfg') {
    const body = `route=${imageConfig.endpoint.route}|svg=${imageConfig.dangerouslyProcessSVG}|fit=${imageConfig.objectFit ?? ''}|pos=${imageConfig.objectPosition ?? ''}`;
    return new Response(body, { status: 200, headers: { 'content-type': 'text/plain' } });
  }
  return genericGet(ctx);
};
"""
    asrv1 = AstroServer("r6-img-c-astro", {
        "src/pages/index.astro": "<p>ok</p>\n",
        "src/custom-ep.mjs": custom_ep_js,
        "public/l.svg": SVG,
        "public/p.png": png300,
    }, a1_port,
        "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }, "
        "image: { endpoint: { route: '/custom-img', entrypoint: './src/custom-ep.mjs' }, dangerouslyProcessSVG: false, remotePatterns: [%s] } };\n" % rp_astro)

    c_cfg_fns = r"""pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {
    bloodstro.extras.imgsvc.ImageConfig { endpoint_route: "/custom-img", dangerously_process_svg: false, remote_patterns: [RP] }
}

pub fn image_endpoint(st: bloodstro.rt.State, req: http.Request) -> http.Response needs { std.sys.Fs, std.sys.Process, std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots, std.sys.Clock, std.sys.Random } {
    if req.method() != .Get && req.method() != .Head { return http.Response.status(405) }
    let q = bloodstro.rt.raw_query(req)
    if !q.contains("href=") && !q.contains("tag=") { return http.Response.text(400, "Invalid request") }
    if q.contains("tag=custom") {
        return http.Response { status: 202, content_type: "text/plain", headers: "", body: .Text("CUSTOM-ENDPOINT-OK") }
    }
    if q.contains("tag=icfg") {
        let ic = image()
        let svg = if ic.dangerously_process_svg { "true" } else { "false" }
        return http.Response.text(200, "route=${ic.endpoint_route}|svg=${svg}|fit=${ic.object_fit}|pos=${ic.object_position}")
    }
    let cfg = image()
    cfg.public_dir = st.opts.client.clone()
    let r = bloodstro.loaders.net.respond(q, cfg)
    if r.status != 200 { return http.Response.text(r.status.to_u16(), r.message) }
    http.Response { status: 200, content_type: r.mime.clone(), headers: "Cache-Control: public, max-age=31536000\r\nETag: ${r.etag}\r\n", body: .Bytes(r.body.clone()) }
}
""".replace("RP", rp_blood)
    su_c = Suite(Site("content-r6-img-c", {
        "bloodstro.config.blood": blood_cfg("server", c_cfg_fns),
        "src/pages/index.bstro": "<p>ok</p>\n",
        "public/l.svg": SVG,
        "public/p.png": png300,
    }, output="server"), AREA, SUSPECT)

    def c_wrap(fn):
        def g(s):
            ensure_fixture_servers(port_ok, port_bad, png300)
            ok, why = ensure_asrv(asrv1)
            if not ok:
                return False, why
            return fn(s)
        return g

    def ep_custom(s):
        o1, a1 = s.get("/custom-img?tag=custom"), asrv1.req("/custom-img?tag=custom")
        o2, a2 = s.get("/custom-img?tag=icfg"), asrv1.req("/custom-img?tag=icfg")
        ok = (o1.status == a1.status == 202 and o1.text == a1.text == "CUSTOM-ENDPOINT-OK"
              and o2.status == a2.status == 200 and o2.text == a2.text)
        return ok, "custom ours=%d %r astro=%d %r; icfg ours=%r astro=%r" % (o1.status, o1.text, a1.status, a1.text, o2.text, a2.text)
    su_c.t("image.endpoint.route and image.endpoint.entrypoint: custom GET entrypoint and imageConfig route/config fields run on the custom route",
           CITE_EP, "identical custom entrypoint status/body and imageConfig summary", c_wrap(ep_custom))

    def ep_svg_refuse(s):
        u1 = "/custom-img?href=/l.svg&w=10"
        u2 = "/custom-img?href=/l.svg&w=10&f=png"
        o1, a1 = s.get(u1), asrv1.req(u1)
        o2, a2 = s.get(u2), asrv1.req(u2)
        ok = (o1.status == a1.status == 200 and o1.h("content-type").startswith("image/svg+xml") and a1.h("content-type").startswith("image/svg+xml") and o1.body == a1.body
              and o2.status == a2.status == 500)
        return ok, "svg passthrough ours=%d/%s astro=%d/%s; png refusal ours=%d astro=%d" % (o1.status, o1.h("content-type"), a1.status, a1.h("content-type"), o2.status, a2.status)
    su_c.t("image.dangerouslyProcessSVG: false (default) passes SVG through and answers 500 for SVG raster format on the endpoint",
           CITE_SVG, "200 svg passthrough and 500 raster refusal like Astro", c_wrap(ep_svg_refuse))

    def ep_remote_and_default404(s):
        q = "href=%s&w=100&f=webp" % quote(remote_url, safe="")
        o1, a1 = s.get("/custom-img?" + q), asrv1.req("/custom-img?" + q)
        od1, ad1 = img_dims(o1.body), img_dims(a1.body)
        o2, a2 = s.get("/_image?href=/l.svg&w=10"), asrv1.req("/_image?href=/l.svg&w=10")
        ok = (o1.status == a1.status == 200 and o1.h("content-type").startswith("image/webp") and a1.h("content-type").startswith("image/webp")
              and od1 == ad1 and od1[0] == 100 and o2.status == a2.status == 404)
        return ok, "remote ours=%d/%s/%s astro=%d/%s/%s; /_image status ours=%d astro=%d" % (o1.status, o1.h("content-type"), od1, a1.status, a1.h("content-type"), ad1, o2.status, a2.status)
    su_c.t("custom endpoint route fetches allowlisted remote images like Astro and replaces the default /_image route (404)",
           CITE_EP, "200 webp at requested width and 404 on /_image", c_wrap(ep_remote_and_default404))

    def ep_local_png(s):
        u = "/custom-img?href=/p.png&w=50&f=png"
        o, a = s.get(u), asrv1.req(u)
        od, ad = img_dims(o.body), img_dims(a.body)
        ok = o.status == a.status == 200 and o.h("content-type").startswith("image/png") and a.h("content-type").startswith("image/png") and od == ad and od[0] == 50
        return ok, "ours=%d %s %s astro=%d %s %s" % (o.status, o.h("content-type"), od, a.status, a.h("content-type"), ad)
    su_c.t("custom endpoint route transforms local public images at the requested width like Astro",
           CITE_EP, "200 png at the same pixel size as Astro", c_wrap(ep_local_png))
    out.append(_CleanSuite(su_c, [asrv1.stop]))

    # ---- Suite D: U3 dangerouslyProcessSVG: true on default route
    a2_port = fixed_port(AREA, 2)
    asrv2 = AstroServer("r6-img-d-astro", {
        "src/pages/index.astro": "<p>ok</p>\n",
        "public/l.svg": SVG,
    }, a2_port,
        "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }, "
        "image: { dangerouslyProcessSVG: true, remotePatterns: [%s] } };\n" % rp_astro)
    d_cfg = ('pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {\n'
             '    bloodstro.extras.imgsvc.ImageConfig { dangerously_process_svg: true, remote_patterns: [%s] }\n}\n' % rp_blood)
    su_d = Suite(Site("content-r6-img-d", {
        "bloodstro.config.blood": blood_cfg("server", d_cfg),
        "src/pages/index.bstro": "<p>ok</p>\n",
        "public/l.svg": SVG,
    }, output="server"), AREA, SUSPECT)

    def d_wrap(fn):
        def g(s):
            ok, why = ensure_asrv(asrv2)
            if not ok:
                return False, why
            return fn(s)
        return g

    def svg_raster(q, want_mime):
        def f(s):
            o, a = s.get(q), asrv2.req(q)
            od, ad = img_dims(o.body), img_dims(a.body)
            if want_mime == "image/svg+xml":
                return o.status == a.status == 200 and o.h("content-type").startswith(want_mime) and o.body == a.body, "status %d/%d bytes %d/%d" % (o.status, a.status, len(o.body), len(a.body))
            return o.status == a.status == 200 and o.h("content-type").startswith(want_mime) and a.h("content-type").startswith(want_mime) and od == ad and od[0] > 0, "ours=%d/%s/%s astro=%d/%s/%s" % (o.status, o.h("content-type"), od, a.status, a.h("content-type"), ad)
        return f

    su_d.t("image.dangerouslyProcessSVG: true rasterizes SVG to PNG on /_image with Astro's output dimensions",
           CITE_SVG, "200 image/png at Astro's pixel dimensions", d_wrap(svg_raster("/_image?href=/l.svg&w=40&h=20&f=png", "image/png")))
    su_d.t("image.dangerouslyProcessSVG: true rasterizes SVG to WebP on /_image with Astro's output dimensions",
           CITE_SVG, "200 image/webp at Astro's pixel dimensions", d_wrap(svg_raster("/_image?href=/l.svg&w=40&f=webp", "image/webp")))
    su_d.t("image.dangerouslyProcessSVG: true still passes SVG through unchanged when no raster format is requested",
           CITE_SVG, "200 image/svg+xml original bytes", d_wrap(svg_raster("/_image?href=/l.svg&w=40", "image/svg+xml")))
    out.append(_CleanSuite(su_d, [asrv2.stop]))

    # ---- Suite E: U12 services / imageConfig / inferRemoteSize and L95 inferSize / get_image
    e_cfg_blood = ('pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {\n'
                   '    bloodstro.extras.imgsvc.ImageConfig { object_fit: "contain", object_position: "top", remote_patterns: [%s] }\n}\n' % rp_blood)
    e_cfg_astro = "export default { devToolbar: { enabled: false }, image: { objectFit: 'contain', objectPosition: 'top', remotePatterns: [%s] } }\n" % rp_astro
    e_astro_pages = {
        "svc": """---
import { getConfiguredImageService, imageConfig } from 'astro:assets';
import fs from 'node:fs';
const svc = await getConfiguredImageService();
const buf = new Uint8Array(fs.readFileSync('src/assets/x.png'));
const r = await svc.transform(buf, { width: 10, height: 10, format: 'png' }, imageConfig, { warn() {}, info() {}, error() {}, debug() {} });
const head = new DataView(r.data.buffer, r.data.byteOffset, r.data.byteLength);
const w = head.getUint32(16), h = head.getUint32(20);
---
<div id="s">{'fmt=' + r.format + '|dims=' + w + 'x' + h}</div>
""",
        "icfg": """---
import { imageConfig } from 'astro:assets';
---
<div id="i">{`route=${imageConfig.endpoint.route}|svg=${imageConfig.dangerouslyProcessSVG}|fit=${imageConfig.objectFit ?? ''}|pos=${imageConfig.objectPosition ?? ''}|layout=${imageConfig.layout ?? ''}`}</div>
""",
        "ri": """---
import { inferRemoteSize } from 'astro:assets';
let ok, bad;
try { const s = await inferRemoteSize('%s'); ok = `${s.width}x${s.height}|${s.format}`; } catch (e) { ok = 'ERR'; }
try { await inferRemoteSize('%s'); bad = 'ALLOWED'; } catch (e) { bad = 'ERR'; }
---
<div id="ok">{ok}</div><div id="bad">{bad}</div>
""" % (remote_url, remote_bad_url),
        "inf": """---
import { Image } from 'astro:assets';
---
<div id="inf"><Image src="%s" inferSize alt="r" /></div>
""" % remote_url,
        "gi": """---
import { getImage } from 'astro:assets';
import x from '../assets/x.png';
const r = await getImage({ src: x, width: 150, widths: [150, 300], format: 'webp', alt: 'g' });
const w = r.attributes.width, h = r.attributes.height;
---
<div id="gi">{`${r.src.split('?')[0]}|${r.srcSet.attribute}|${w}x${h}`}</div>
""",
    }
    e_noop_pages = {
        "noop": """---
import { getConfiguredImageService, imageConfig } from 'astro:assets';
import fs from 'node:fs';
const svc = await getConfiguredImageService();
const buf = new Uint8Array(fs.readFileSync('src/assets/x.png'));
const r = await svc.transform(buf, { width: 10, height: 10, format: 'png' }, imageConfig, { warn() {}, info() {}, error() {}, debug() {} });
const same = r.data.length === buf.length && r.data.every((v, i) => v === buf[i]);
---
<div id="n">noop_exact={same}|fmt={r.format}</div>
"""
    }
    e_state = {}
    def build_e_astro():
        e_state["e"] = build_astro("r6-img-e", e_cfg_astro, {"src/assets/x.png": png300}, e_astro_pages)
        e_state["noop"] = build_astro("r6-img-e-noop", "import { passthroughImageService } from 'astro/config';\nexport default { devToolbar: { enabled: false }, image: { service: passthroughImageService() } };\n",
                                      {"src/assets/x.png": png300}, e_noop_pages)

    E_FNS = e_cfg_blood + """
fn bytes_eq(a: [u8], b: [u8]) -> bool {
    if a.len() != b.len() { return false }
    for i in 0..a.len() { if a[i] != b[i] { return false } }
    true
}

pub fn svc_line(png: [u8]) -> str {
    let icfg = site.config.image()
    let ss = bloodstro.extras.imgsvc.get_configured_image_service(icfg)
    let sn = bloodstro.extras.imgsvc.get_configured_image_service(bloodstro.extras.imgsvc.ImageConfig { service: "noop" })
    let s_kind = bloodstro.extras.imgsvc.image_config_service(ss)
    let n_kind = bloodstro.extras.imgsvc.image_config_service(sn)
    let sharp = try { bloodstro.extras.imgsvc.service_transform(ss, png, 10, 10, bloodstro.extras.img.Options { width: .Some(10), height: .Some(10), format: .Png })? } catch { _ => (png.to_vec(), "err") }
    let noop = try { bloodstro.extras.imgsvc.service_transform(sn, png, 10, 10, bloodstro.extras.img.Options { width: .Some(10), height: .Some(10), format: .Png })? } catch { _ => (png.to_vec(), "err") }
    let noop_exact = bytes_eq(noop.0.view_of(), png) && noop.1 == "image/png"
    let info = bloodstro.content.image_info(sharp.0.view_of())
    let dims = if info is .Some(i) { "${i.width}x${i.height}" } else { "0x0" }
    return "sharp=${s_kind}|fmt=${sharp.1}|dims=${dims}|noop_kind=${n_kind}|noop_exact=${noop_exact}"
}
"""

    e_files = {
        "bloodstro.config.blood": blood_cfg("static", E_FNS),
        "src/assets/x.png": png300,
        "src/pages/svc.bstro": """---
export prerender = true
let b: Vec<u8> = try { std.sys.Fs.read("src/assets/x.png")? } catch { _ => [] }
let line = site.config.svc_line(b.view_of())
---
<div id="s">{line}</div>
""",
        "src/pages/icfg.bstro": """---
export prerender = true
let ic = site.config.image()
let svg = if ic.dangerously_process_svg { "true" } else { "false" }
---
<div id="i">route={ic.endpoint_route}|svg={svg}|fit={ic.object_fit}|pos={ic.object_position}|layout={ic.layout}</div>
""",
        "src/pages/ri.bstro": """---
export prerender = true
fn probe(url: str) -> str needs { std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots, std.sys.Clock, std.sys.Random } {
    let icfg = site.config.image()
    let r = try { bloodstro.loaders.net.infer_remote_size(url, icfg)? } catch { _ => (0u32, 0u32, "err") }
    if r.0 == 0 { return "ERR" }
    return "${r.0}x${r.1}|${r.2}"
}
let ok = probe("%s")
let bad = probe("%s")
---
<div id="ok">{ok}</div><div id="bad">{bad}</div>
""" % (remote_url, remote_bad_url),
        "src/pages/inf.bstro": """---
export prerender = true
fn inferred_line(out_dir: str, base: str, url: str) -> str needs { std.sys.Fs, std.sys.Process, std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots, std.sys.Clock, std.sys.Random } {
    let icfg = site.config.image()
    let sz = try { bloodstro.loaders.net.infer_remote_size(url, icfg)? } catch { _ => (0u32, 0u32, "err") }
    if sz.0 == 0 { return "ERR" }
    let bytes = try { bloodstro.loaders.net.fetch_remote(url, icfg, 33554432)? } catch { _ => [] }
    if bytes.is_empty() { return "ERR" }
    let op = bloodstro.extras.img.Optimizer { out_dir: "${out_dir}/_bs/img", url_prefix: "${base}/_bs/img/", cache_dir: ".bloodstro/cache/img" }
    let o = bloodstro.extras.img.Options { width: .Some(sz.0), height: .Some(sz.1), alt: "r", format: .Auto }
    let r = try { op.get_image(bytes.view_of(), "pic", o)? } catch { _ => return "ERR2" }
    return "${r.src}|${r.width}x${r.height}"
}
let line = inferred_line(ctx.out_dir, ctx.base, "%s")
---
<div id="inf">{line}</div>
""" % remote_url,
        "src/pages/gi.bstro": """---
export prerender = true
fn gi_line(bytes: [u8], out_dir: str, base: str) -> str needs { std.sys.Fs, std.sys.Process } {
    let op = bloodstro.extras.img.Optimizer { out_dir: out_dir.clone(), url_prefix: base.clone(), cache_dir: ".bloodstro/cache/img" }
    let r = try { op.get_image(bytes, "x", bloodstro.extras.img.Options { width: .Some(150), widths: [150, 300], format: .Webp, alt: "g" })? } catch { _ => return "ERR" }
    return "${r.src}|${r.srcset}|${r.width}x${r.height}"
}
let b: Vec<u8> = try { std.sys.Fs.read("src/assets/x.png")? } catch { _ => [] }
let line = gi_line(b.view_of(), "${ctx.out_dir}/_bs/img", "${ctx.base}/_bs/img/")
---
<div id="gi">{line}</div>
""",
    }

    su_e = Suite(Site("content-r6-img-e", e_files, output="static"), AREA, SUSPECT)

    def e_html():
        return e_state["e"]["pages"]

    def svc_sharp_check(s):
        r = s.get("/svc")
        ours = div_text(r.text, "s")
        at = div_text(e_html().get("svc"), "s")
        a_fmt, a_dims = None, None
        if at and at.startswith("fmt=") and "|dims=" in at:
            left, right = at.split("|dims=", 1)
            a_fmt, a_dims = left[4:], right
        want = "sharp=sharp|fmt=image/png|dims=10x10|noop_kind=noop|noop_exact=true"
        ok = ours == want and a_fmt == "png" and a_dims == "10x10"
        return ok, "ours=%r (status %d) astro_fmt=%s dims=%s" % (ours, r.status, a_fmt, a_dims)
    su_e.t("get_configured_image_service + service_transform: sharp config encodes at target size and ImageConfig.service selects sharp/noop",
           CITE_SVC, "sharp service produces 10x10 png and noop service selected for 'noop'", svc_sharp_check)

    def svc_noop_check(s):
        r = s.get("/svc")
        ours = div_text(r.text, "s") or ""
        an = div_text(e_state["noop"]["pages"].get("noop"), "n")
        ok = "noop_kind=noop" in ours and "noop_exact=true" in ours and an == "noop_exact=true|fmt=png"
        return ok, "ours_noop=%s astro=%s" % (ours.split("|")[-2:], an)
    su_e.t("get_configured_image_service + service_transform: noop (passthroughImageService) leaves source bytes unchanged like Astro",
           CITE_SVC, "byte-identical passthrough on both sides", svc_noop_check)

    def icfg_check(s):
        ours = div_text(s.get("/icfg").text, "i")
        theirs = div_text(e_html().get("icfg"), "i")
        want = "route=/_image|svg=false|fit=contain|pos=top|layout="
        return ours == theirs == want, "ours=%r astro=%r" % (ours, theirs)
    su_e.t("imageConfig fields (endpoint.route, dangerouslyProcessSVG, objectFit, objectPosition, layout) match the configured values",
           CITE_SVC, "identical imageConfig summary strings", icfg_check)

    def ri_check(s):
        r = s.get("/ri")
        ok, bad = div_text(r.text, "ok"), div_text(r.text, "bad")
        aok, abad = div_text(e_html().get("ri"), "ok"), div_text(e_html().get("ri"), "bad")
        return (ok == aok == "300x200|png") and (bad == abad == "ERR"), "ours ok=%s bad=%s | astro ok=%s bad=%s" % (ok, bad, aok, abad)
    su_e.t("inferRemoteSize returns allowlisted remote width/height/format and rejects a non-allowlisted URL like Astro",
           CITE_REMOTE, "300x200|png for listed and error for unlisted on both sides", ri_check)

    def inf_check(s):
        r = s.get("/inf")
        txt = div_text(r.text, "inf") or ""
        if "|" not in txt:
            return False, "blood output %r status %d" % (txt, r.status)
        url_path, wh = txt.rsplit("|", 1)
        f = s.get(url_path)
        od = img_dims(f.body)
        aimg = tags_in(block(e_html().get("inf"), "inf"), "img")
        if not aimg:
            return False, "astro img missing"
        a = aimg[0]
        ad = local_dims(e_state["e"]["dir"], a.get("src"))
        return (wh == "300x200" and (a.get("width"), a.get("height")) == ("300", "200")
                and od == ad == (300, 200) and src_ext(url_path) == src_ext(a.get("src")) == "webp"), "blood %s dims=%s | astro attrs w=%s h=%s dims=%s" % (txt, od, a.get("width"), a.get("height"), ad)
    su_e.t("<Image inferSize> (L95): remote dimensions inferred via infer_remote_size give width=300 height=200 and webp output like Astro",
           CITE_INFERSIZE, "300x200 width/height attributes and webp variant", inf_check)

    def gi_check(s):
        ours = div_text(s.get("/gi").text, "gi")
        theirs = div_text(e_html().get("gi"), "gi")
        if not ours or ours.count("|") < 2 or not theirs or theirs.count("|") < 2:
            return False, "ours=%r theirs=%r" % (ours, theirs)
        our_url, our_ss, our_wh = ours.rsplit("|", 2)
        a_url, a_ss, a_wh = theirs.rsplit("|", 2)
        o_ws, a_ws = srcset_ws(our_ss), srcset_ws(a_ss)
        od = img_dims(s.get(our_url).body)
        ad = local_dims(e_state["e"]["dir"], a_url)
        ok = (o_ws == a_ws == [150, 300] and our_wh == a_wh == "150x100" and src_ext(our_url) == src_ext(a_url) == "webp"
              and od == ad == (150, 100))
        return ok, "ours ws=%s wh=%s dims=%s | astro ws=%s wh=%s dims=%s" % (o_ws, our_wh, od, a_ws, a_wh, ad)
    su_e.t("get_image returns src at requested width, srcset variants and width/height like astro:assets getImage (L95)",
           CITE_SVC, "same srcset widths, 150x100 dims and webp src", gi_check)
    def pre_e():
        ensure_fixture_servers(port_ok, port_bad, png300)
        build_e_astro()
    out.append(_CleanSuite(su_e, [], pre=pre_e))
    return out
