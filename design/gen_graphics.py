#!/usr/bin/env python3
"""Generate README graphics: hero, section strips, feature stamp rows. Text is outlined (no fonts needed)."""
import os
from svgkit import *
OUT = os.path.join(HERE, "img"); os.makedirs(OUT, exist_ok=True)
def write(n, s): open(f"{OUT}/{n}", "w").write(s)
DEFS = INK_FILTER("ink", "0.012 0.02", 2.6) + STAMP_FILTER + HATCH_DEFS + grain_defs()

def card(w, h, body, title):
    bg = (f'<rect width="{w}" height="{h}" fill="{GROUND}"/>'
          f'<rect width="{w}" height="{h}" filter="url(#grain)"/>')
    return svg(w, h, bg + body, DEFS, title)

def tabs(x, y, names, active, size=14):
    out, cx = [], x
    for n in names:
        fr, w = label(cx, y, n, size, INK if n == active else INK3, "bsmono-500", 0.14)
        ln = (f'<rect x="{f2(cx)}" y="{y+9}" width="{f2(w)}" height="{3 if n==active else 1.5}" '
              f'fill="{RED if n==active else "#3a3a3a"}" filter="url(#rough)"/>')
        out += [fr, ln]; cx += w + 22
    return "".join(out), cx

# ---- hero
W, H = 1000, 500
b = []
lk, lw, lh = lockup_body(48, 44, 72)
b.append(lk)
size = 19; y = 190; lead = 40
lines = [
  [("an ", None), ("ASTRO-STYLE", "stamp"), (" framework for ", None), ("BLOOD", "stamp"), (".", None)],
  [("pages are plain html. ", None), ("ISLANDS", "stamp"), (" compile to ", None), ("WASM", "stamp"), (".", None)],
  [("render on demand with ", None), ("SSR", "stamp"), (", or ship ", None), ("ONE BINARY", "stamp"), (".", None)],
]
for i, parts in enumerate(lines):
    fr, _ = runs(48, y + i * lead, parts, size); b.append(fr)
fr, x2 = label(48, 345, "early pre-alpha.", 16, RED); b.append(fr)
fr2, _ = label(48 + x2, 345, " blood, its tls and its crypto are unaudited. do not use in production.", 16, INK2)
b.append(fr2)
tb, _ = tabs(48, 398, ["TERMINAL", "FROM SOURCE"], "TERMINAL"); b.append(tb)
b.append(f'<rect x="48" y="420" width="640" height="52" fill="{PANEL}"/>')
fr, w = label(70, 452, "$ bloodstro new mysite && cd mysite && bloodstro dev", 16, BODY); b.append(fr)
fr, _ = label(668, 452, "copy", 15, INK3, anchor="end"); b.append(fr)
# decorative big drop, bottom right, very dim
b.append(f'<g opacity=".10" transform="translate(690 150)" filter="url(#ink)">{drop(0, 0, 300)}</g>')
write("hero.svg", card(W, H, "".join(b), "Bloodstro: an Astro-style framework for Blood"))

# ---- section strips
def strip(name, title, sub):
    w, h = 1000, 64
    b = [f'<rect width="{w}" height="{h}" fill="{GROUND}"/>', f'<rect x="0" y="62" width="{w}" height="2" fill="#2a2a2a"/>', f'<rect x="0" y="61" width="150" height="3" fill="{RED}" filter="url(#rough)"/>']
    fr, tw = label(48 - 48 + 4, 38, title, 22, INK, "bsmono-500", 0.22); b.append(fr)
    fr, _ = label(4 + tw + 24, 38, sub, 15, INK3); b.append(fr)
    # small drop
    b.append(f'<g filter="url(#ink)">{drop(w-44, 12, 36)}</g>')
    write(f"strip-{name}.svg", svg(w, h, "".join(b), DEFS + INK_FILTER("ink", "0.02 0.03", 1.2), title.lower()))
for n, t, s in [("features","FEATURES","what works, proven by tests"),("started","GETTING STARTED","install, build, run"),
                ("layout","REPOSITORY LAYOUT","where things live"),("fast","REALLY FAST?","sometimes. see the losses too"),
                ("license","LICENSE","mit")]:
    strip(n, t, s)

# ---- feature stamp rows
feats = [
 ("ROUTING", ["FILE-BASED", "[SLUG]", "[...REST]", "PAGINATION", "REDIRECTS", "ENDPOINTS", "MIDDLEWARE"]),
 ("COMPONENTS", [".BSTRO", "PROPS", "SLOTS", "SCOPED CSS", "CLASS:LIST", "SET:HTML"]),
 ("CONTENT", ["MARKDOWN", "GFM", "COLLECTIONS", "MDX", "RSS", "SITEMAP", "HIGHLIGHTING"]),
 ("ISLANDS", ["CLIENT:LOAD", "CLIENT:IDLE", "CLIENT:VISIBLE", "CLIENT:MEDIA", "CLIENT:ONLY"]),
 ("OUTPUT", ["STATIC + BR/GZ", "ONE NATIVE BINARY", "ETAG + 304", "SSE RELOAD"]),
]
W = 1000; rowh = 52; H = 20 + rowh * len(feats)
b = []
for i, (k, items) in enumerate(feats):
    y = 46 + i * rowh
    fr, _ = label(24, y - 5, k, 13, INK2, "bsmono-500", 0.16); b.append(fr)
    cx = 190
    for it in items:
        fr, w = stamp(cx, y - 19, it, 13); b.append(fr); cx += w + 10
write("features.svg", card(W, H, "".join(b), "Bloodstro features"))
print("ok")
