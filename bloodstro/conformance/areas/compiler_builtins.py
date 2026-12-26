"""Compiler: built-in components `<Debug>`, `<ResponsiveImage>`, `<ResponsivePicture>` (docs/PARITY_PLAN.md L85), each snippet
diffed against real Astro 7.5.3 output (`astro:components` Debug, `astro/components/Responsive*.astro`)."""
import os, re, shutil
from lib import *
import _cmp

SUSPECT = "cli/src/codegen.blood gen_debug, builtins.blood, extras/src/debug.blood"
CITE = "astro 7.5.3 components/Debug.astro: Astro.props first key + JSON.stringify(value, null, 2) through <Code>"
DEF_ASTRO = "import { Debug } from 'astro:components';"
POINT = "@derive(std.Json)\nstruct Pt {\n    a: str\n    n: u64\n    t: bool\n    e: Vec<str>\n    z: Option<str>\n}\n"
ITEMS = [
    dict(id="dbg_vec", front_astro=DEF_ASTRO + "\nconst items = ['a<b', 'c/d', 'é', 'q\"uote'];", front_blood='let items: Vec<str> = ["a<b", "c/d", "é", "q\\"uote"]',
         astro="<Debug items={items} />", blood="<Debug items={items} />", cite=CITE),
    dict(id="dbg_struct", front_astro=DEF_ASTRO + "\nconst o = { a: 'x', n: 5, t: true, e: [], z: null };", front_blood=POINT + 'let o = Pt { a: "x", n: 5, t: true, e: [], z: .None }',
         astro="<Debug o={o} />", blood="<Debug o={o} />", cite=CITE),
    dict(id="dbg_str", front_astro=DEF_ASTRO, front_blood="", astro='<Debug s="str" />', blood='<Debug s="str" />', cite=CITE),
    dict(id="dbg_num", front_astro=DEF_ASTRO, front_blood="", astro="<Debug n={42} />", blood="<Debug n={42} />", cite=CITE),
    dict(id="dbg_nested", front_astro=DEF_ASTRO + "\nconst data = [{ a: 'p', n: 1, t: false, e: ['u', 'v'], z: 'w' }, { a: 'q', n: 2, t: true, e: [], z: null }];",
         front_blood=POINT + 'let data: Vec<Pt> = [Pt { a: "p", n: 1, t: false, e: ["u", "v"], z: .Some("w") }, Pt { a: "q", n: 2, t: true, e: [], z: .None }]',
         astro="<Debug data={data} />", blood="<Debug data={data} />", cite=CITE),
    dict(id="dbg_twice", front_astro=DEF_ASTRO + "\nconst a = 1; const b = 'two';", front_blood='let a: u64 = 1\nlet b = "two"',
         astro="<div><Debug a={a} /><p>x</p><Debug b={b} /></div>", blood="<div><Debug a={a} /><p>x</p><Debug b={b} /></div>", cite=CITE),
]




# ---- <Font cssVariable preload /> against Astro's `fonts` config + astro:assets Font (local provider)
FD = ASTRO_DIR + "/"
FONT_SRC = {"FieldSerifItalic.ttf": "src/assets/fonts/FieldSerifItalic.ttf", "bsmono-400.woff2": "public/fonts/bsmono-400.woff2", "bsmono-600.woff2": "public/fonts/bsmono-600.woff2"}
FONT_ASTRO_CFG = """import { defineConfig, fontProviders } from 'astro/config';
const v = (weight, style, f) => ({ weight, style, src: ['./src/fonts/' + f] });
export default defineConfig({ devToolbar: { enabled: false }, fonts: [
  { provider: fontProviders.local(), name: 'Sans Face', cssVariable: '--font-sans', options: { variants: [v(400, 'italic', 'FieldSerifItalic.ttf')] } },
  { provider: fontProviders.local(), name: 'Mono', cssVariable: '--font-mono', fallbacks: ['monospace'], options: { variants: [v(400, 'normal', 'bsmono-400.woff2'), v(600, 'normal', 'bsmono-600.woff2')] } },
] });
"""
FONT_ASTRO_PAGE = """---
import { Font } from 'astro:assets';
---
<html><head><Font cssVariable="--font-sans" preload /><Font cssVariable="--font-mono" /></head><body>x</body></html>
"""
FONT_BLOOD_FN = """
pub fn fonts() -> Vec<bloodstro.extras.fonts.FontFamily> {
    [
        bloodstro.extras.fonts.FontFamily { name: "Sans Face", css_variable: "--font-sans", fallbacks: ["sans-serif"], variants: [
            bloodstro.extras.fonts.FontVariant { weight: "400", style: "italic", src: ["src/fonts/FieldSerifItalic.ttf"] }] },
        bloodstro.extras.fonts.FontFamily { name: "Mono", css_variable: "--font-mono", fallbacks: ["monospace"], variants: [
            bloodstro.extras.fonts.FontVariant { weight: "400", style: "normal", src: ["src/fonts/bsmono-400.woff2"] },
            bloodstro.extras.fonts.FontVariant { weight: "600", style: "normal", src: ["src/fonts/bsmono-600.woff2"] }] },
    ]
}
"""
FONT_BLOOD_PAGE = """---
export prerender = true
---
<html><head><Font cssVariable="--font-sans" preload /><Font cssVariable="--font-mono" /></head><body>x</body></html>
"""


def font_mask(t):
    t = re.sub(r"([A-Za-z]+ ?[A-Za-z]*)-[0-9a-f]{16}", r"\1-H", t)
    return re.sub(r"/_(?:astro|bs)/fonts/[0-9a-f]+\.(ttf|woff2)", r"/fonts/F.\1", t)


class FontTag:
    def __init__(self):
        import types
        self.site = types.SimpleNamespace(mode="preview")

    def run(self):
        from _twin import astro_project, astro_build
        area = "compiler_builtins"
        data = {f: open(FD + p, "rb").read() for f, p in FONT_SRC.items()}
        ad = astro_project("cfont", dict({"src/pages/f.astro": FONT_ASTRO_PAGE}, **{"src/fonts/" + f: b for f, b in data.items()}), FONT_ASTRO_CFG)
        rc, log = astro_build(ad)
        s = Site("cfont", {}, output="static")
        s.files = dict({"bloodstro.config.blood": s.config_text() + FONT_BLOOD_FN, "src/pages/f.bstro": FONT_BLOOD_PAGE}, **{"src/fonts/" + f: b for f, b in data.items()})
        ok = s.build()
        sup = "cli/src/builtins.blood builtin_font_source, codegen.blood"
        cite = "astro 7.5.3 components/Font.astro + docs.astro.build/en/guides/fonts/"
        try:
            if rc != 0 or not ok:
                record(area, "<Font>: both build", cite, "both build", False, "astro rc=%d %s | bloodstro %s %s" % (rc, tail(log, 300), ok, tail(s.build_log, 500)), "", sup)
                return

            def head(t):
                m = re.search(r"<head>(.*)</head>", t, re.S)
                return m.group(1) if m else ""

            def parts(h):
                h = font_mask(h)
                return sorted(re.findall(r"@font-face\{.*?\}", h)) + re.findall(r":root\{[^}]*\}", h) + re.findall(r"<link[^>]*>", h)
            a = parts(head(open(os.path.join(ad, "dist", "f", "index.html")).read()))
            b = parts(head(open(os.path.join(s.dir, "dist", "f", "index.html")).read()))
            record(area, "<Font> renders the family's @font-face, css variable and preload links like Astro (preload on one tag, none on the other)", cite,
                   "%d rules/links as Astro" % len(a), a == b and len(a) >= 5 and any("rel=\"preload\"" in x for x in a), "ours=%s\nastro=%s" % (b, a), "", sup)
        finally:
            if not os.environ.get("KEEP_FIXTURES"):
                shutil.rmtree(s.dir, ignore_errors=True)
                shutil.rmtree(ad, ignore_errors=True)


# ---- <ResponsiveImage> / <ResponsivePicture>: Astro's components are <Image {...props} class={className} /> and the Picture equivalent
RESP_ASTRO = """---
import { Image, Picture } from 'astro:assets';
import ResponsiveImage from 'astro/components/ResponsiveImage.astro';
import ResponsivePicture from 'astro/components/ResponsivePicture.astro';
import x from '../assets/x.png';
---
<html><head><title>t</title></head><body>
<div id="ri"><ResponsiveImage src={x} alt="a" layout="constrained" width={200} /></div><div id="i"><Image src={x} alt="a" layout="constrained" width={200} /></div>
<div id="rf"><ResponsiveImage src={x} alt="d" layout="fixed" width={100} class="k" /></div><div id="f"><Image src={x} alt="d" layout="fixed" width={100} class="k" /></div>
<div id="rp"><ResponsivePicture src={x} alt="b" layout="full-width" formats={['webp']} /></div><div id="p"><Picture src={x} alt="b" layout="full-width" formats={['webp']} /></div>
</body></html>
"""
RESP_BLOOD = """<html><head><title>t</title></head><body>
<div id="ri"><ResponsiveImage src="src/assets/x.png" alt="a" layout="constrained" width={200} /></div><div id="i"><Image src="src/assets/x.png" alt="a" layout="constrained" width={200} /></div>
<div id="rf"><ResponsiveImage src="src/assets/x.png" alt="d" layout="fixed" width={100} class="k" /></div><div id="f"><Image src="src/assets/x.png" alt="d" layout="fixed" width={100} class="k" /></div>
<div id="rp"><ResponsivePicture src="src/assets/x.png" alt="b" layout="full-width" formats="webp" /></div><div id="p"><Picture src="src/assets/x.png" alt="b" layout="full-width" formats="webp" /></div>
</body></html>
"""
# attributes the layout decides (Astro getWidths/getSizes + data-astro-image*); src/srcset files and formats are <Image> core (extras/src/img.blood)
LAYOUT_ATTRS = ("alt", "sizes", "width", "height", "class", "data-astro-image", "data-astro-image-fit", "data-astro-image-pos", "loading", "decoding")


def _png(w, h):
    import struct, zlib
    rows = b"".join(b"\x00" + b"".join(bytes([(x * 7 + y * 3) % 256, (x * 3) % 256, (y * 5) % 256]) for x in range(w)) for y in range(h))

    def ch(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b"")


class Responsive:
    def __init__(self):
        import types
        self.site = types.SimpleNamespace(mode="preview")

    def run(self):
        from _twin import astro_project, astro_build
        area = "compiler_builtins"
        sup = "cli/src/builtins.blood builtin_ns (ResponsiveImage -> image, ResponsivePicture -> picture), IMAGE_PROPS layout"
        cite = "astro 7.5.3 components/ResponsiveImage.astro, ResponsivePicture.astro"
        png = _png(400, 300)
        ad = astro_project("cresp", {"src/pages/r.astro": RESP_ASTRO, "src/assets/x.png": png}, "export default { devToolbar: { enabled: false } };\n")
        rc, log = astro_build(ad)
        s = Site("cresp", {"src/pages/r.bstro": RESP_BLOOD, "src/assets/x.png": png}, output="static")
        ok = s.build()
        try:
            if rc != 0 or not ok:
                record(area, "<ResponsiveImage>/<ResponsivePicture>: both build", cite, "both build", False, "astro rc=%d %s | bloodstro %s %s" % (rc, tail(log, 300), ok, tail(s.build_log, 500)), "", sup)
                return
            ah = open(os.path.join(ad, "dist", "r", "index.html")).read()
            bh = open(os.path.join(s.dir, "dist", "r", "index.html")).read()

            def block(h, i):
                m = re.search(r'<div id="%s">(.*?)</div>' % i, h, re.S)
                return m.group(1) if m else ""

            def strip_files(t):
                return re.sub(r'(src|srcset)="[^"]*"', r'\1=""', t)
            same = all(block(h, a) == block(h, b) for h in (ah, bh) for a, b in (("ri", "i"), ("rf", "f"), ("rp", "p")))
            record(area, "<ResponsiveImage>/<ResponsivePicture> render exactly what <Image>/<Picture> render with the same props (both in Astro and in Bloodstro)", cite,
                   "identical blocks", same and bool(block(bh, "ri")), "bloodstro ri=%r i=%r" % (block(bh, "ri")[:200], block(bh, "i")[:200]), "", sup)

            def attrs(t):
                out = []
                for tag in re.findall(r"<img\b[^>]*>", t):
                    d = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
                    out.append({k: d.get(k) for k in LAYOUT_ATTRS})
                return out
            for i in ("ri", "rf", "rp"):
                a, b = attrs(block(ah, i)), attrs(block(bh, i))
                record(area, "<%s> (%s): layout attributes equal Astro's" % ("ResponsivePicture" if i == "rp" else "ResponsiveImage", i), cite + " + assets/layout.js",
                       str(a), a == b and bool(a), "ours=%s astro=%s" % (b, a), "", sup)
        finally:
            if not os.environ.get("KEEP_FIXTURES"):
                shutil.rmtree(s.dir, ignore_errors=True)
                shutil.rmtree(ad, ignore_errors=True)


def suites():
    return _cmp.pin_ports(twin_suites("compiler_builtins", "cbuiltins", {}, {}, ITEMS, SUSPECT)) + [FontTag(), Responsive()]
