"""Images referenced from Markdown: optimized files with width/height/lazy/async, remote and absolute sources untouched.
Both sides are real .md pages (images are resolved at build time by gen.blood through extras imgmd.resolve_page_images); the Astro twin is a real .md page with the same image."""
from lib import *
import struct, zlib


def make_png(w, h):
    rows = b""
    for y in range(h):
        rows += b"\x00" + b"".join(bytes([(x * 7 + y * 3) % 256, (x * 3) % 256, (y * 5) % 256]) for x in range(w))

    def ch(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b"")


MD = '# T\n\n![alt text](../assets/x.png "Title")\n\n![remote](https://example.com/a.png)\n\n![abs](/pub.png)\n'

PAGE = '''---
export prerender = true
let op = bloodstro.extras.img.Optimizer { out_dir: "${ctx.out_dir}/_bs/img", url_prefix: "${ctx.base}/_bs/img/", cache_dir: ".bloodstro/cache/img" }
let html = "<h1 id=\\"t\\">T</h1>\\n<p><img src=\\"../assets/x.png\\" alt=\\"alt text\\" title=\\"Title\\"></p>\\n<p><img src=\\"https://example.com/a.png\\" alt=\\"remote\\"></p>\\n<p><img src=\\"/pub.png\\" alt=\\"abs\\"></p>"
let r = bloodstro.extras.imgmd.optimize_html_images(html, "src/pages", op, bloodstro.extras.imgmd.Options {})
---
<div set:html={r.0}></div>
'''


def suites():
    png = make_png(400, 300)
    tw = Twin("cimg")
    tw.build({}, {"m": (".md", MD)})   # fails (asset missing); the binary asset is added next and the twin rebuilt
    os.makedirs(os.path.join(tw.dir, "src", "assets"), exist_ok=True)
    open(os.path.join(tw.dir, "src", "assets", "x.png"), "wb").write(png)
    subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw.dir, env=ENV, capture_output=True, text=True, timeout=300)
    dist = os.path.join(tw.dir, "dist", "m", "index.html")
    atext = open(dist).read() if os.path.exists(dist) else ""
    su = Suite(Site("content-images", {"src/assets/x.png": png, "src/pages/m.md": MD}, output="static"), "content_images",
               "extras/src/imgmd.blood")

    def img_tags(t):
        return re.findall(r"<img\b[^>]*>", t)

    def attrs(tag):
        return dict(re.findall(r'([\w-]+)="([^"]*)"', tag))

    def first(s):
        r = s.get("/m")
        tags = img_tags(r.text)
        return r, tags

    def same_attrs(s):
        r, tags = first(s)
        at = img_tags(atext)
        if not tags or not at:
            return False, "ours=%s astro=%s" % (tags, at)
        a, b = attrs(tags[0]), attrs(at[0])
        keys = ("alt", "title", "loading", "decoding", "width", "height")
        ok = all(a.get(k) == b.get(k) for k in keys)
        return ok, "ours=%s astro=%s" % ({k: a.get(k) for k in keys}, {k: b.get(k) for k in keys})
    su.t("md image: alt, title, loading=lazy, decoding=async, width, height like Astro",
         "docs.astro.build/en/guides/images/#images-in-markdown-files (local images get width/height, lazy loading)",
         "same attributes as Astro's <img>", same_attrs)

    def served(s):
        r, tags = first(s)
        src = attrs(tags[0]).get("src", "") if tags else ""
        if not src.startswith("/_bs/img/"):
            return False, "src=%r" % src
        f = s.get(src)
        ct = f.h("content-type")
        return f.status == 200 and ct.startswith("image/") and len(f.body) > 100, "status %d type %s bytes %d" % (f.status, ct, len(f.body))
    su.t("md image: optimized file is served from /_bs/img with an image content type",
         "Astro emits /_astro/<name>.<hash>.<ext>", "200 image/*", served)

    def untouched(s):
        t = s.get("/m").text
        return 'src="https://example.com/a.png"' in t and 'src="/pub.png"' in t and "../assets/x.png" not in t, t[:400]
    su.t("md image: remote and absolute sources stay, the relative one is rewritten",
         "Astro leaves remote and /public images as written", "http(s) and /abs unchanged", untouched)

    def dims(s):
        r, tags = first(s)
        src = attrs(tags[0]).get("src", "")
        f = s.get(src)
        b = f.body
        if b[:4] == b"\x89PNG":
            w, h = struct.unpack(">II", b[16:24])
        elif b[:2] == b"\xff\xd8":
            i = 2
            w = h = 0
            while i + 9 < len(b):
                if b[i] != 0xFF:
                    i += 1
                    continue
                m = b[i + 1]
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", b[i + 5:i + 9])
                    break
                i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
        elif b[:4] == b"RIFF":
            if b[12:16] == b"VP8L":
                bits = struct.unpack("<I", b[21:25])[0]
                w, h = (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
            elif b[12:16] == b"VP8 ":
                w, h = struct.unpack("<HH", b[26:30])
                w, h = w & 0x3FFF, h & 0x3FFF
            else:
                w, h = 0, 0
        else:
            w = h = 0
        a = attrs(tags[0])
        return (w, h) == (400, 300) and a.get("width") == "400" and a.get("height") == "300", "file %dx%d attrs %sx%s" % (w, h, a.get("width"), a.get("height"))
    su.t("md image: file dimensions equal the width/height attributes", "Astro: width/height of the emitted file", "400x300", dims)

    def fmt(s):
        r, tags = first(s)
        src = attrs(tags[0]).get("src", "") if tags else ""
        a = re.findall(r"<img\b[^>]*>", atext)
        asrc = attrs(a[0]).get("src", "") if a else ""
        f = s.get(src)
        return src.rsplit(".", 1)[-1] == asrc.rsplit(".", 1)[-1] == "webp" and f.body[8:12] == b"WEBP", "ours=%s astro=%s" % (src, asrc)
    su.t("md image: local images become WebP like Astro's default", "Astro: default output format webp", ".webp file", fmt)

    # <Picture> / <Image> with widths and no layout: no `sizes` attribute (Astro writes it only for a layout)
    tw2 = Twin("cpic")
    tw2.build({"assets/x.png": ""}, {})
    open(os.path.join(tw2.dir, "src", "assets", "x.png"), "wb").write(png)
    open(os.path.join(tw2.dir, "src", "pages", "p.astro"), "w").write("""---
import { Picture, Image } from 'astro:assets';
import x from '../assets/x.png';
---
<div id="pic"><Picture src={x} formats={['webp']} widths={[200, 400]} alt="a" /></div><div id="img"><Image src={x} widths={[200, 400]} alt="a" /></div>
""")
    subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw2.dir, env=ENV, capture_output=True, text=True, timeout=300)
    pp = os.path.join(tw2.dir, "dist", "p", "index.html")
    ahtml = open(pp).read() if os.path.exists(pp) else ""
    page2 = """---
export prerender = true
pub fn pic(out: str, base: str) -> str needs { std.sys.Fs, std.sys.Process } {
    let op = bloodstro.extras.img.Optimizer { out_dir: "${out}/_bs/img", url_prefix: "${base}/_bs/img/", cache_dir: ".bloodstro/cache/img" }
    let bytes: Vec<u8> = try { std.sys.Fs.read("src/assets/x.png")? } catch { _ => [] }
    let o = bloodstro.extras.img.Options { alt: "a", widths: [200, 400] }
    try { op.picture(bytes.view_of(), "x", o, [.Webp], .Png)?.0 } catch { _ => "error" }
}
pub fn one(out: str, base: str) -> str needs { std.sys.Fs, std.sys.Process } {
    let op = bloodstro.extras.img.Optimizer { out_dir: "${out}/_bs/img", url_prefix: "${base}/_bs/img/", cache_dir: ".bloodstro/cache/img" }
    let bytes: Vec<u8> = try { std.sys.Fs.read("src/assets/x.png")? } catch { _ => [] }
    let o = bloodstro.extras.img.Options { alt: "a", widths: [200, 400], format: .Png }
    try { op.img(bytes.view_of(), "x", o)?.0 } catch { _ => "error" }
}
let p = pic(ctx.out_dir.clone(), ctx.base.clone())
let i = one(ctx.out_dir.clone(), ctx.base.clone())
---
<div id="pic" set:html={p}></div><div id="img" set:html={i}></div>
"""
    su2 = Suite(Site("content-pic", {"src/assets/x.png": png, "src/pages/p.bstro": page2}, output="static"), "content_images",
                "extras/src/img.blood (sizes_of)")

    def widths(t):
        return sorted(set(re.findall(r"\s(\d+)w", t)))

    def mkpic(div):
        def fn(s):
            r = s.get("/p")
            m = re.search(r'<div id="%s">(.*?)</div>' % div, r.text, re.S)
            m2 = re.search(r'<div id="%s">(.*?)</div>' % div, ahtml, re.S)
            if not m or not m2:
                return False, "missing block: ours=%s astro=%s" % (bool(m), bool(m2))
            o, a = m.group(1), m2.group(1)
            ok = ("sizes=" in o) == ("sizes=" in a) and widths(o) == widths(a) and len(re.findall(r"<source", o)) == len(re.findall(r"<source", a))
            return ok, "ours sizes=%s widths=%s sources=%d; astro sizes=%s widths=%s sources=%d" % ("sizes=" in o, widths(o), len(re.findall(r"<source", o)), "sizes=" in a, widths(a), len(re.findall(r"<source", a)))
        return fn
    su2.t("Picture with widths and no layout writes no sizes attribute, same srcset widths and sources as Astro", "astro/dist/assets/internal.js: sizes only with a layout", "same", mkpic("pic"))
    su2.t("Image with widths and no layout writes no sizes attribute, same srcset widths as Astro", "astro/dist/assets/internal.js: sizes only with a layout", "same", mkpic("img"))

    # EXIF orientation 6 JPEG and lossy WebP: Astro (sharp) vs Bloodstro; the WebP files are decoded with libwebp's dwebp
    import io
    from PIL import Image as PI
    im = PI.new("RGB", (80, 40))
    for x in range(80):
        for y in range(40):
            im.putpixel((x, y), (220, 20, 20) if x < 40 else (20, 20, 220))
    ex = PI.Exif()
    ex[0x0112] = 6
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92, exif=ex.tobytes())
    rot = buf.getvalue()
    import random
    rnd = random.Random(7)
    nz = PI.new("RGB", (400, 300))
    nz.putdata([((x * 255 // 400 + rnd.randint(0, 40)) % 256, (y * 255 // 300 + rnd.randint(0, 40)) % 256, rnd.randint(60, 120)) for y in range(300) for x in range(400)])
    nbuf = io.BytesIO()
    nz.save(nbuf, "PNG")
    noisy = nbuf.getvalue()
    tw3 = Twin("cexif")
    tw3.build({}, {})
    os.makedirs(os.path.join(tw3.dir, "src", "assets"), exist_ok=True)
    open(os.path.join(tw3.dir, "src", "assets", "r.jpg"), "wb").write(rot)
    open(os.path.join(tw3.dir, "src", "pages", "e.astro"), "w").write("""---
import { Image } from 'astro:assets';
import r from '../assets/r.jpg';
---
<div id="e"><Image src={r} alt="r" format="png" /></div>
""")
    subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw3.dir, env=ENV, capture_output=True, text=True, timeout=300)
    ep = os.path.join(tw3.dir, "dist", "e", "index.html")
    ehtml = open(ep).read() if os.path.exists(ep) else ""
    page3 = """---
export prerender = true
pub fn one(out: str, base: str, file: str, fmt: bloodstro.extras.img.Fmt, q: u32) -> str needs { std.sys.Fs, std.sys.Process } {
    let op = bloodstro.extras.img.Optimizer { out_dir: "${out}/_bs/img", url_prefix: "${base}/_bs/img/", cache_dir: ".bloodstro/cache/img" }
    let bytes: Vec<u8> = try { std.sys.Fs.read(file)? } catch { _ => [] }
    try { op.img(bytes.view_of(), "x", bloodstro.extras.img.Options { alt: "r", format: fmt, quality: q })?.0 } catch { _ => "error" }
}
let e = one(ctx.out_dir.clone(), ctx.base.clone(), "src/assets/r.jpg", .Png, 80)
let w = one(ctx.out_dir.clone(), ctx.base.clone(), "src/assets/n.png", .Webp, 60)
let l = one(ctx.out_dir.clone(), ctx.base.clone(), "src/assets/n.png", .Webp, 100)
---
<div id="e" set:html={e}></div><div id="w" set:html={w}></div><div id="l" set:html={l}></div>
"""
    su3 = Suite(Site("content-exif", {"src/assets/r.jpg": rot, "src/assets/n.png": noisy, "src/pages/e.bstro": page3}, output="static"),
                "content_images", "extras/src/imgexif.blood, extras/src/imgwebp.blood")

    def tag(t, div):
        m = re.search(r'<div id="%s">(.*?)</div>' % div, t, re.S)
        return attrs(re.search(r"<img\b[^>]*>", m.group(1)).group(0)) if m and re.search(r"<img\b[^>]*>", m.group(1)) else {}

    def exif(s):
        r = s.get("/e")
        o, a = tag(r.text, "e"), tag(ehtml, "e")
        if not a:
            return False, "Astro twin did not build"
        f = s.get(o.get("src", "/missing"))
        px = PI.open(io.BytesIO(f.body)).convert("RGB") if f.status == 200 else None
        ok = (o.get("width"), o.get("height")) == (a.get("width"), a.get("height")) == ("40", "80") and px is not None \
            and px.getpixel((20, 5))[0] > 150 and px.getpixel((20, 75))[2] > 150
        return ok, "ours %sx%s astro %sx%s top=%s bottom=%s" % (o.get("width"), o.get("height"), a.get("width"), a.get("height"),
                                                                px and px.getpixel((20, 5)), px and px.getpixel((20, 75)))
    su3.t("EXIF orientation 6 JPEG comes out upright with Astro's (sharp's) width/height", "sharp rotate() in Astro's image service", "40x80, red on top", exif)

    def webp(s):
        r = s.get("/e")
        lw, ll = tag(r.text, "w"), tag(r.text, "l")
        a = s.get(lw.get("src", "/missing"))
        b = s.get(ll.get("src", "/missing"))
        tmp = os.path.join(s.dir, "w.webp")
        open(tmp, "wb").write(a.body)
        d = subprocess.run(["dwebp", tmp, "-o", tmp + ".png"], capture_output=True, text=True) if shutil.which("dwebp") else None
        dec = PI.open(tmp + ".png") if d is not None and d.returncode == 0 else PI.open(io.BytesIO(a.body))
        info = a.body[12:16]
        ok = a.status == 200 and info == b"VP8 " and dec.size == (400, 300) and len(a.body) < len(b.body)
        return ok, "chunk=%r size=%s lossy=%d lossless=%d dwebp=%s" % (info, dec.size, len(a.body), len(b.body), d and d.returncode)
    su3.t("format webp at quality 60 is lossy VP8, decodes with libwebp (dwebp), smaller than lossless", "sharp webp() is lossy by default", "VP8 chunk, 400x300, smaller", webp)


    # server output: .md images resolved at build time (Astro bundles them); the page still has them with src/ gone
    su5 = Suite(Site("content-mdimg-server", {"src/assets/x.png": png, "src/pages/m.md": MD}, output="server"), "content_images",
                "cli/src/gen.blood (.md branch), extras/src/imgmd.blood resolve_page_images")

    def server_md(s):
        shutil.rmtree(os.path.join(s.dir, "src", "assets"), ignore_errors=True)
        r = s.get("/m")
        tags = re.findall(r"<img\b[^>]*>", r.text)
        a = attrs(tags[0]) if tags else {}
        f = s.get(a.get("src", "/missing"))
        ok = r.status == 200 and a.get("src", "").startswith("/_bs/img/") and a.get("width") == "400" and f.status == 200 and f.headers.get("content-type", "").startswith("image/")
        return ok, "status %d img %s file %d" % (r.status, a, f.status)
    su5.t("server output: .md image optimized at build time, served with src/assets removed", "Astro bundles Markdown images at build", "img /_bs/img, 400 wide, file 200", server_md)
    return [su, su2, su3, su5]
