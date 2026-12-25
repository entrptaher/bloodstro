"""Compiler: built-in components `<Debug>`, `<ResponsiveImage>`, `<ResponsivePicture>` (PARITY_PLAN row 85), each snippet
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


def suites():
    return _cmp.pin_ports(twin_suites("compiler_builtins", "cbuiltins", {}, {}, ITEMS, SUSPECT)) + [FontTag()]
