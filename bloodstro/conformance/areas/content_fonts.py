"""Fonts API, local provider: @font-face rules, the css variable stack, preload links and metric-adjusted system fallback
faces (size-adjust / ascent / descent / line-gap overrides read from the font file like capsize does).
Astro twin: `fonts: [{ provider: fontProviders.local(), ... }]` plus `<Font cssVariable preload />`. Family hashes and
file hashes differ by design (xxhash of Astro's config object) and are masked."""
from lib import *

SUSPECT = "extras/src/fonts.blood"
FD = "/usr/share/fonts/truetype/freefont/"
DJ = "/usr/share/fonts/truetype/dejavu/"
FILES = {"FreeSans.ttf": FD + "FreeSans.ttf", "FreeSansBold.ttf": FD + "FreeSansBold.ttf", "FreeSerif.ttf": FD + "FreeSerif.ttf",
         "FreeSerifItalic.ttf": FD + "FreeSerifItalic.ttf", "FreeMono.ttf": FD + "FreeMono.ttf"}
if not all(os.path.exists(p) for p in FILES.values()):
    # hosts without GNU FreeFont: the files are only fixtures (committed nothing), DejaVu stands in under the same names
    FD = DJ
    FILES = {"FreeSans.ttf": DJ + "DejaVuSans.ttf", "FreeSansBold.ttf": DJ + "DejaVuSans-Bold.ttf", "FreeSerif.ttf": DJ + "DejaVuSerif.ttf",
             "FreeSerifItalic.ttf": DJ + "DejaVuSansMono-Oblique.ttf", "FreeMono.ttf": DJ + "DejaVuSansMono.ttf"}

ASTRO_CONFIG = """
import { defineConfig, fontProviders } from 'astro/config';
const v = (weight, style, f) => ({ weight, style, src: ['./src/fonts/' + f] });
export default defineConfig({ devToolbar: { enabled: false }, fonts: [
  { provider: fontProviders.local(), name: 'Sans Face', cssVariable: '--font-sans', options: { variants: [v(400, 'normal', 'FreeSans.ttf'), v(700, 'normal', 'FreeSansBold.ttf')] } },
  { provider: fontProviders.local(), name: 'Serif Face', cssVariable: '--font-serif', fallbacks: ['serif'], options: { variants: [v(400, 'normal', 'FreeSerif.ttf'), v(400, 'italic', 'FreeSerifItalic.ttf')] } },
  { provider: fontProviders.local(), name: 'Mono', cssVariable: '--font-mono', fallbacks: ['monospace'], options: { variants: [v(400, 'normal', 'FreeMono.ttf')] } },
  { provider: fontProviders.local(), name: 'Packed', cssVariable: '--font-packed', options: { variants: [v(400, 'normal', 'FreeSans.woff2')] } },
] });
"""

ASTRO_PAGE = """---
import { Font } from 'astro:assets';
---
<html><head><Font cssVariable="--font-sans" preload /><Font cssVariable="--font-serif" /><Font cssVariable="--font-mono" preload /><Font cssVariable="--font-packed" /></head><body>x</body></html>
"""

BLOOD_PAGE = """---
export prerender = true
pub fn fam(out: str, name: str, var: str, fb: str, specs: Vec<(str, str, str)>, preload: bool) -> str needs { std.sys.Fs } {
    let vs: Vec<bloodstro.extras.fonts.FontVariant> = []
    for s in specs { vs.push(bloodstro.extras.fonts.FontVariant { weight: s.0.clone(), style: s.1.clone(), src: ["src/fonts/${s.2}"] }) }
    let f = bloodstro.extras.fonts.FontFamily { name: name.clone(), css_variable: var.clone(), variants: vs, fallbacks: [fb.clone()], preload }
    try { bloodstro.extras.fonts.render_family(f, bloodstro.extras.fonts.FontOptions { out_dir: "${out}/_bs/fonts" })?.head } catch { _ => "error" }
}
let a = fam(ctx.out_dir.clone(), "Sans Face", "--font-sans", "sans-serif", [("400", "normal", "FreeSans.ttf"), ("700", "normal", "FreeSansBold.ttf")], true)
let b = fam(ctx.out_dir.clone(), "Serif Face", "--font-serif", "serif", [("400", "normal", "FreeSerif.ttf"), ("400", "italic", "FreeSerifItalic.ttf")], false)
let c = fam(ctx.out_dir.clone(), "Mono", "--font-mono", "monospace", [("400", "normal", "FreeMono.ttf")], true)
let d = fam(ctx.out_dir.clone(), "Packed", "--font-packed", "sans-serif", [("400", "normal", "FreeSans.woff2")], false)
let head = "${a}${b}${c}${d}"
---
<div id="fonts" set:html={head}></div>
"""


def mask(t):
    t = re.sub(r"([A-Za-z]+ ?[A-Za-z]*)-[0-9a-f]{16}", r"\1-H", t)
    t = re.sub(r"/_(?:astro|bs)/fonts/[0-9a-f]+\.(ttf|woff2)", r"/fonts/F.\1", t)
    return t


def suites():
    if not all(os.path.exists(p) for p in FILES.values()):
        return []
    import io
    from fontTools.ttLib import TTFont
    f = TTFont(FILES["FreeSans.ttf"])
    f.flavor = "woff2"
    wb = io.BytesIO()
    f.save(wb)
    woff2 = wb.getvalue()
    tw = Twin("cfonts")
    tw.build({}, {})
    for f, src in FILES.items():
        os.makedirs(os.path.join(tw.dir, "src", "fonts"), exist_ok=True)
        shutil.copy(src, os.path.join(tw.dir, "src", "fonts", f))
    open(os.path.join(tw.dir, "src", "fonts", "FreeSans.woff2"), "wb").write(woff2)
    open(os.path.join(tw.dir, "astro.config.mjs"), "w").write(ASTRO_CONFIG)
    open(os.path.join(tw.dir, "src", "pages", "f.astro"), "w").write(ASTRO_PAGE)
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw.dir, env=ENV, capture_output=True, text=True, timeout=300)
    p = os.path.join(tw.dir, "dist", "f", "index.html")
    ah = open(p).read() if os.path.exists(p) else ""
    m = re.search(r"<head>(.*)</head>", ah, re.S)
    astro_head = m.group(1) if m else None
    files = {"src/fonts/" + k: open(v, "rb").read() for k, v in FILES.items()}
    files["src/fonts/FreeSans.woff2"] = woff2
    files["src/pages/f.bstro"] = BLOOD_PAGE
    su = Suite(Site("content-fonts", files, output="static"), "content_fonts", SUSPECT)

    def split_faces(h):
        return sorted(re.findall(r"@font-face\{.*?\}", h)) + re.findall(r":root\{[^}]*\}", h) + re.findall(r"<link[^>]*>", h)

    def same(s):
        o = s.get("/f")
        m2 = re.search(r'<div id="fonts">(.*?)</div>', o.text, re.S)
        if not m2:
            return False, "status %d %s" % (o.status, o.text[:200])
        if astro_head is None:
            return False, "Astro twin did not build: " + tail(r.stdout + r.stderr, 600)
        ours, theirs = split_faces(mask(m2.group(1))), split_faces(mask(astro_head))
        return ours == theirs, "ours=%s\nastro=%s" % (ours, theirs)
    su.t("fonts: font-face rules, fallback faces with metric overrides (TTF and WOFF2), css variable stacks and preloads match Astro",
         "docs.astro.build/en/guides/fonts/ (local provider, optimizedFallbacks, preload)", "same CSS and links as Astro", same)
    return [su]
