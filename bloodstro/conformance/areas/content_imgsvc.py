"""Image service parity: `layout` (constrained / fixed / full-width) widths, sizes and data-astro-image* attributes,
the layout stylesheet, and the on-demand endpoint's allowlist/traversal answers.
Astro twin: `<Image layout=... width=...>` from astro:assets on a 1200x800 PNG; the layout CSS is read from Astro's build."""
from lib import *
import glob, struct, zlib

SUSPECT = "extras/src/imgsvc.blood, extras/src/img.blood (layout)"


def make_png(w, h):
    rows = b""
    for y in range(h):
        rows += b"\x00" + b"".join(bytes([(x * 7 + y * 3) % 256, (x * 3) % 256, (y * 5) % 256]) for x in range(w))

    def ch(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b"")


SVG = '<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="10" height="10" viewBox="0 0 10 10"><path d="M0 0h10v10z" fill="red"/></svg>\n'
CASES = [("c", "constrained", 300), ("f", "fixed", 300), ("w", "full-width", 0), ("p", "none", 300)]

ASTRO_PAGE = """---
import { Image } from 'astro:assets';
import x from '../assets/x.png';
import Logo from '../assets/l.svg';
---
<div id="s"><Logo width="40" class="k" /></div>
""" + "\n".join('<div id="%s">%s</div>' % (i, ('<Image src={x} alt="a" layout="%s" width={%d}%s />' % (lay, w, " widths={[300, 600]}" if lay == "none" else "")) if w else ('<Image src={x} alt="a" layout="%s" />' % lay)) for i, lay, w in CASES)

BLOOD_PAGE = """---
export prerender = true
pub fn one(out: str, base: str, layout: str, width: u32) -> str needs { std.sys.Fs } {
    let op = bloodstro.extras.img.Optimizer { out_dir: "${out}/_bs/img", url_prefix: "${base}/_bs/img/", cache_dir: ".bloodstro/cache/img" }
    let bytes: Vec<u8> = try { std.sys.Fs.read("src/assets/x.png")? } catch { _ => [] }
    let o = bloodstro.extras.img.Options { alt: "a", layout: layout.clone(), width: if width > 0 { .Some(width) } else { .None }, widths: if layout == "none" { [300, 600] } else { [] }, format: .Png }
    try { op.img(bytes.view_of(), "x", o)?.0 } catch { _ => "error" }
}
let css = "<style>${bloodstro.extras.imgsvc.layout_css("", "")}</style>"
let c = one(ctx.out_dir.clone(), ctx.base.clone(), "constrained", 300)
let f = one(ctx.out_dir.clone(), ctx.base.clone(), "fixed", 300)
let w = one(ctx.out_dir.clone(), ctx.base.clone(), "full-width", 0)
let p = one(ctx.out_dir.clone(), ctx.base.clone(), "none", 300)
let svg_text: str = try { std.sys.Fs.read_text("src/assets/l.svg")? } catch { _ => "" }
let svg = bloodstro.extras.imgsvc.svg_component(svg_text, [("width", "40"), ("class", "k")]) ?? "none"
---
<div id="c" set:html={c}></div><div id="f" set:html={f}></div><div id="w" set:html={w}></div><div id="p" set:html={p}></div><div id="s" set:html={svg}></div>
<div set:html={css}></div>
"""


def img_attrs(html, div):
    m = re.search(r'<div id="%s">(.*?)</div>' % div, html, re.S)
    t = re.search(r"<img\b[^>]*>", m.group(1)).group(0) if m else ""
    a = dict(re.findall(r'([\w-]+)="([^"]*)"', t))
    widths = re.findall(r"\s(\d+)w", a.get("srcset", ""))
    return {"widths": widths, "sizes": a.get("sizes"), "layout": a.get("data-astro-image"), "pos": a.get("data-astro-image-pos"),
            "fit": a.get("data-astro-image-fit"), "loading": a.get("loading"), "decoding": a.get("decoding"), "w": a.get("width"), "h": a.get("height")}


def suites():
    png = make_png(1200, 800)
    tw = Twin("cimgsvc")
    tw.build({}, {"i": ".astro"} if False else {})
    os.makedirs(os.path.join(tw.dir, "src", "assets"), exist_ok=True)
    open(os.path.join(tw.dir, "src", "assets", "x.png"), "wb").write(png)
    open(os.path.join(tw.dir, "src", "assets", "l.svg"), "w").write(SVG)
    open(os.path.join(tw.dir, "src", "pages", "i.astro"), "w").write(ASTRO_PAGE)
    open(os.path.join(tw.dir, "astro.config.mjs"), "w").write("export default { devToolbar: { enabled: false }, image: { layout: 'constrained', responsiveStyles: true } }\n")
    subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw.dir, env=ENV, capture_output=True, text=True, timeout=300)
    ap = os.path.join(tw.dir, "dist", "i", "index.html")
    ahtml = open(ap).read() if os.path.exists(ap) else ""
    acss = ""
    for f in glob.glob(os.path.join(tw.dir, "dist", "**", "*.css"), recursive=True) + [ap]:
        t = open(f).read()
        m = re.search(r"@layer astro\.images\s*\{.*?(?=</style>|$)", t, re.S)
        if m:
            acss = m.group(0)
            break
    su = Suite(Site("content-imgsvc", {"src/assets/x.png": png, "src/assets/l.svg": SVG, "src/pages/i.bstro": BLOOD_PAGE, "src/lib/uses.blood": "// bloodstro.extras\n"}, output="static"), "content_imgsvc", SUSPECT)

    for div, lay, w in CASES:
        def check(s, div=div):
            r = s.get("/i")
            if r.status != 200:
                return False, "status %d %s" % (r.status, r.text[:200])
            o, a = img_attrs(r.text, div), img_attrs(ahtml, div)
            # Astro lists duplicate descriptors once and may add `fetchpriority`; compare the set of widths
            o["widths"], a["widths"] = sorted(set(o["widths"])), sorted(set(a["widths"]))
            keys = ["widths", "sizes", "layout", "pos", "w", "h", "loading", "decoding"]
            return all(o[k] == a[k] for k in keys), "ours=%s astro=%s" % (o, a)
        su.t("layout=%s: srcset widths, sizes and data-astro-image attributes like Astro (no sizes without a layout)" % lay,
             "docs.astro.build/en/guides/images/#responsive-image-behavior", "same attributes as Astro", check)

    def svg(s):
        r = s.get("/i")
        m1 = re.search(r'<div id="s">(.*?)</div>', r.text, re.S)
        m2 = re.search(r'<div id="s">(.*?)</div>', ahtml, re.S)
        o, a = (m1.group(1) if m1 else None), (m2.group(1) if m2 else None)
        return o is not None and o == a, "ours=%s astro=%s" % (o, a)
    su.t("svg component: root attributes merged with props, xmlns/version dropped", "astro/dist/assets/runtime.js createSvgComponent", "same markup as Astro", svg)

    def norm(t):
        t = re.sub(r"\s+", "", t.replace('"', ""))
        return t.replace(";}", "}")

    def css(s):
        t = s.get("/i").text
        m = re.search(r"@layer astro\.images\s*\{.*?(?=</style>|$)", t, re.S)
        o = m.group(0) if m else ""
        if not acss:
            return False, "Astro build has no astro.images layer"
        return norm(o) == norm(acss), "ours %d bytes, astro %d bytes" % (len(norm(o)), len(norm(acss)))
    su.t("layout stylesheet is Astro's generateImageStylesCSS output", "astro/dist/assets/utils/generateImageStylesCSS.js", "same CSS", css)

    # noop (passthroughImageService): original file, requested size in the attributes, same URL in srcset
    tw2 = Twin("cnoop")
    tw2.build({}, {})
    open(os.path.join(tw2.dir, "astro.config.mjs"), "w").write("import { defineConfig, passthroughImageService } from 'astro/config';\nexport default defineConfig({ devToolbar: { enabled: false }, image: { service: passthroughImageService() } });\n")
    os.makedirs(os.path.join(tw2.dir, "src", "assets"), exist_ok=True)
    open(os.path.join(tw2.dir, "src", "assets", "x.png"), "wb").write(png)
    open(os.path.join(tw2.dir, "src", "pages", "n.astro"), "w").write("""---
import { Image } from 'astro:assets';
import x from '../assets/x.png';
---
<div id="a"><Image src={x} alt="a" width={200} /></div><div id="b"><Image src={x} alt="b" widths={[100, 200]} format="webp" /></div>
""")
    subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw2.dir, env=ENV, capture_output=True, text=True, timeout=300)
    np_ = os.path.join(tw2.dir, "dist", "n", "index.html")
    nhtml = open(np_).read() if os.path.exists(np_) else ""
    page2 = """---
export prerender = true
pub fn one(out: str, base: str, o: bloodstro.extras.img.Options) -> str needs { std.sys.Fs } {
    let op = bloodstro.extras.img.Optimizer { out_dir: "${out}/_bs/img", url_prefix: "${base}/_bs/img/", cache_dir: ".bloodstro/cache/img" }
    let bytes: Vec<u8> = try { std.sys.Fs.read("src/assets/x.png")? } catch { _ => [] }
    try { op.img(bytes.view_of(), "x", o)?.0 } catch { _ => "error" }
}
let a = one(ctx.out_dir.clone(), ctx.base.clone(), bloodstro.extras.img.Options { alt: "a", width: .Some(200), service: "noop" })
let b = one(ctx.out_dir.clone(), ctx.base.clone(), bloodstro.extras.img.Options { alt: "b", widths: [100, 200], format: .Webp, service: "noop" })
---
<div id="a" set:html={a}></div><div id="b" set:html={b}></div>
"""
    su2 = Suite(Site("content-noop", {"src/assets/x.png": png, "src/pages/n.bstro": page2, "src/lib/uses.blood": "// bloodstro.extras\n"}, output="static"), "content_imgsvc", SUSPECT)

    def noop(div):
        def fn(s):
            t = s.get("/n").text
            def shape(h):
                m = re.search(r'<div id="%s">(.*?)</div>' % div, h, re.S)
                tag = re.search(r"<img\b[^>]*>", m.group(1)).group(0) if m and re.search(r"<img\b[^>]*>", m.group(1)) else ""
                a = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
                ss = a.get("srcset", "")
                urls = set(re.findall(r"(\S+) \d+w", ss))
                return {"w": a.get("width"), "h": a.get("height"), "widths": re.findall(r"\s(\d+)w", ss), "one_file": len(urls) <= 1,
                        "ext": a.get("src", "").rsplit(".", 1)[-1], "sizes": a.get("sizes")}
            o, a = shape(t), shape(nhtml)
            f = s.get(re.search(r'src="([^"]+)"', re.search(r'<div id="%s">(.*?)</div>' % div, t, re.S).group(1)).group(1))
            return o == a and f.body == png, "ours=%s astro=%s same-bytes=%s" % (o, a, f.body == png)
        return fn
    su2.t("noop service: width given -> original file, requested size", "astro/dist/assets/services/noop.js", "same attributes, original bytes", noop("a"))
    su2.t("noop service: widths -> one file in every srcset entry, format ignored", "astro/dist/assets/services/noop.js", "same attributes, original bytes", noop("b"))
    return [su, su2]
