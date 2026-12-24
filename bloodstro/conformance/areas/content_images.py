"""Images referenced from Markdown: optimized files with width/height/lazy/async, remote and absolute sources untouched.
Both sides are real .md pages (content emits a page_img call per relative image; the uses.blood file only makes the CLI add
the extras package until gen.blood does it for .md, see REQUESTS.md); the Astro twin is a real .md page with the same image."""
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
    su = Suite(Site("content-images", {"src/assets/x.png": png, "src/pages/m.md": MD, "src/lib/uses.blood": "// pulls in bloodstro.extras (the CLI adds the package when a .blood file names it)\n"}, output="static"), "content_images",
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
            else:
                w, h = 0, 0
        else:
            w = h = 0
        a = attrs(tags[0])
        return (w, h) == (400, 300) and a.get("width") == "400" and a.get("height") == "300", "file %dx%d attrs %sx%s" % (w, h, a.get("width"), a.get("height"))
    su.t("md image: file dimensions equal the width/height attributes", "Astro: width/height of the emitted file", "400x300", dims)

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
pub fn pic(out: str, base: str) -> str needs { std.sys.Fs } {
    let op = bloodstro.extras.img.Optimizer { out_dir: "${out}/_bs/img", url_prefix: "${base}/_bs/img/", cache_dir: ".bloodstro/cache/img" }
    let bytes: Vec<u8> = try { std.sys.Fs.read("src/assets/x.png")? } catch { _ => [] }
    let o = bloodstro.extras.img.Options { alt: "a", widths: [200, 400] }
    try { op.picture(bytes.view_of(), "x", o, [.Webp], .Png)?.0 } catch { _ => "error" }
}
pub fn one(out: str, base: str) -> str needs { std.sys.Fs } {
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
    su2 = Suite(Site("content-pic", {"src/assets/x.png": png, "src/pages/p.bstro": page2, "src/lib/uses.blood": "// bloodstro.extras\n"}, output="static"), "content_images",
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
    return [su, su2]
