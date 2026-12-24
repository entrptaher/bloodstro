#!/usr/bin/env python3
"""Font files of the design system, all SIL OFL 1.1 (licenses in design/fonts/OFL-*.txt). Needs fonttools + brotli.

1. Field Serif Italic (the /fonts demo's local font): Liberation Serif Italic 2.1.5 (Red Hat, OFL 1.1, Reserved Font Names
   Liberation/Tinos/Arimo/Cousine) subset to the code points the demo uses, renamed "Field Serif" as the OFL requires for a
   modified font with a Reserved Font Name. Replaces the earlier GNU FreeFont FreeSerif subset (GPL-3 + font exception).
   -> bloodstro-demo/src/assets/fonts/FieldSerifItalic.ttf and astro-compare/src/assets/fonts/FieldSerifItalic.ttf
2. Bloodstro Mono: the IBM Plex Mono subsets (Reserved Font Name "Plex") renamed in their name tables to "Bloodstro Mono".
   -> design/fonts/bsmono-*.woff2 and both public/fonts/ copies
Anton (no Reserved Font Name) is used as subset with its original name.
usage: python3 design/gen_fonts.py [liberation-serif-italic.ttf]"""
import sys, pathlib, shutil
from fontTools.ttLib import TTFont
from fontTools import subset
R = pathlib.Path(__file__).resolve().parents[1]
LIB = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
CODEPOINTS = list(range(0x20, 0x7F)) + [0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026]

def rename(f, family, sub, full, ps, unique):
    n = f["name"]
    for nid, v in ((1, family), (2, sub), (3, unique), (4, full), (6, ps)):
        for r in list(n.names):
            if r.nameID == nid: n.setName(v, nid, r.platformID, r.platEncID, r.langID)
    for nid in (16, 17, 21, 22): n.removeNames(nameID=nid)

# 1. Field Serif
f = TTFont(LIB)
o = subset.Options(); o.layout_features = ["*"]; o.name_IDs = ["*"]; o.name_languages = ["*"]; o.notdef_outline = True; o.hinting = False
s = subset.Subsetter(o); s.populate(unicodes=CODEPOINTS); s.subset(f)
rename(f, "Field Serif", "Italic", "Field Serif Italic", "FieldSerif-Italic", "Field Serif Italic 1.0 (Bloodstro demo)")
f["name"].setName("Subset of Liberation Serif Italic 2.1.5 (Basic Latin and punctuation), renamed as the SIL OFL 1.1 requires. Made for the Bloodstro /fonts demo.", 10, 3, 1, 0x409)
tmp = R / "design/fonts/FieldSerifItalic.ttf"; f.save(tmp)
for d in ("bloodstro-demo", "astro-compare"): shutil.copy(tmp, R / d / "src/assets/fonts/FieldSerifItalic.ttf")
tmp.unlink()

# 2. Bloodstro Mono
for w, sub in (("400", "Regular"), ("500", "Medium"), ("600", "SemiBold")):
    p = R / f"design/fonts/bsmono-{w}.woff2"
    f = TTFont(p)
    rename(f, "Bloodstro Mono" if w == "400" else f"Bloodstro Mono {sub}", "Regular", f"Bloodstro Mono {sub}", f"BloodstroMono-{sub}", f"Bloodstro Mono {sub} 1.0")
    f.flavor = "woff2"; f.save(p)
    for d in ("bloodstro-demo", "astro-compare"):
        q = R / d / "public/fonts" / p.name
        if q.exists(): shutil.copy(p, q)
print("ok")
