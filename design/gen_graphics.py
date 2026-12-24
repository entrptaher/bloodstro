#!/usr/bin/env python3
"""Generate README graphics: hero, section strips, feature stamp rows. Text is outlined (no fonts needed)."""
import os
from svgkit import *
OUT = os.path.join(HERE, "img"); os.makedirs(OUT, exist_ok=True)
def write(n, s): open(f"{OUT}/{n}", "w").write(s)
DEFS = INK_FILTER("ink", "0.012 0.02", 2.6) + STAMP_FILTER + HATCH_DEFS + grain_defs() + DRIP_CSS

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
base, cs = lockup_letters(48, 44, 72)
for i, (ci, ln, du, de) in enumerate([(1, 22, 6.5, 0), (3, 12, 5.2, 1.7), (5, 30, 7.1, 3.1), (7, 16, 5.8, 0.9), (8, 9, 6.0, 4.2)]):
    b.append(drip(cs[ci] + (i % 2) * 3, base - 4, ln, 5, RED, du, de))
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
b.append(f'<rect class="cur" x="{f2(70 + w + 4)}" y="438" width="9" height="19" fill="{RED}"/>')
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

# ---- drip divider
def divider():
    w, h = 1000, 84
    b = [f'<rect width="{w}" height="{h}" fill="{GROUND}"/>', f'<rect x="0" y="10" width="{w}" height="5" fill="{RED}" filter="url(#rough)"/>']
    import random
    rnd = random.Random(5)
    x = 20
    i = 0
    while x < w - 20:
        ln = rnd.choice([10, 16, 24, 34, 48])
        wd = rnd.choice([4, 5, 6, 8])
        b.append(f'<path d="M{f2(x-wd/2-3)} 13Q{f2(x-wd/2)} 13 {f2(x-wd/2)} {15+ln*0.5}L{f2(x-wd/2)} {15+ln}A{f2(wd*0.95)} {f2(wd*0.95)} 0 1 0 {f2(x+wd/2)} {15+ln}L{f2(x+wd/2)} {15+ln*0.5}Q{f2(x+wd/2)} 13 {f2(x+wd/2+3)} 13Z" fill="{RED}"/>')
        if ln >= 34:
            b.append(drip(x, 15 + ln + wd, 0.1, wd * 0.7, RED, 5 + (i % 3), (i * 0.7) % 4))
        x += rnd.randint(34, 90); i += 1
    write("drip.svg", svg(w, h, "".join(b), DEFS, ""))
divider()

# ---- nav buttons
def nav(name, text):
    size = 13
    d, w = text_path("bsmono-500", text, size, 0, 0, 0.14)
    W2 = int(w + 28)
    b = [f'<rect width="{W2}" height="34" fill="{GROUND}"/>', f'<rect x="0.5" y="0.5" width="{W2-1}" height="33" fill="none" stroke="#2a2a2a"/>']
    fr, _ = label(14, 21, text, size, INK, "bsmono-500", 0.14); b.append(fr)
    b.append(f'<rect x="14" y="27" width="{f2(w)}" height="3" fill="{RED}" filter="url(#rough)"/>')
    write(f"nav-{name}.svg", svg(W2, 34, "".join(b), STAMP_FILTER, text.lower()))
for n, t in [("features","FEATURES"),("start","GET STARTED"),("fast","REALLY FAST"),("layout","LAYOUT"),("license","LICENSE")]: nav(n, t)
print("ok")
