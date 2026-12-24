#!/usr/bin/env python3
"""fontwrap.py: no-browser CLS estimate for the /fonts quote. Greedy line breaking with each font's advance widths (no kerning)
at the quote's box widths (1280 and 390 px viewports, CSS of .quote / .quote p). Line-height is fixed (1.3), so the block
height, and the layout shift when the web font replaces the fallback, depends only on the line count."""
import sys, pathlib
from fontTools.ttLib import TTFont
R = pathlib.Path(__file__).resolve().parents[2]
TEXT = "\u201cThe blood is the life.\u201d Ship it once, at build time, and let the browser bleed only what it must."
FONTS = {"Field Serif (web font)": R / "bloodstro-demo/src/assets/fonts/FieldSerifItalic.ttf",
         "Liberation Serif Italic (= Times New Roman metrics)": "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
         "FreeSerif Italic (old font, Linux serif)": "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf"}
def widths(path):
    f = TTFont(path); cmap = f.getBestCmap(); hm = f["hmtx"]; upm = f["head"].unitsPerEm
    return lambda ch: hm[cmap.get(ord(ch), cmap.get(0x3F))][0] / upm
def lines(adv, size, box):
    out, cur = [], ""
    for w in TEXT.split(" "):
        t = (cur + " " + w) if cur else w
        if sum(adv(c) for c in t) * size <= box or not cur: cur = t
        else: out.append(cur); cur = w
    return out + [cur]
# viewport -> (font size px, content box px): main max 54rem (864) - 2*1.25rem padding; .quote padding 1.6rem*2 + 6px border
CASES = {1280: (36.8, 864 - 40 - 51.2 - 6), 390: (24.0, 390 - 40 - 51.2 - 6)}
for vw, (size, box) in CASES.items():
    print(f"viewport {vw}: font {size}px, line box {box:.0f}px, line height {size*1.3:.1f}px")
    for name, p in FONTS.items():
        if not pathlib.Path(p).exists(): continue
        L = lines(widths(p), size, box); adv = widths(p)
        print(f"  {name:52s} {len(L)} lines, longest {max(sum(adv(c) for c in l) * size for l in L):.0f}px")
