"""Shared helpers for the Bloodstro SVG generators: text -> outlines (no font needed at render
time, so GitHub's <img> sandbox renders them identically), the ink filter, stamps, drop mark."""
import os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
GROUND, PANEL, INK, INK2, INK3 = "#0a0a0a", "#141414", "#f2f2f2", "#a2a2a2", "#686868"
RED, REDHI, REDDK = "#dc1f3a", "#f4475f", "#b8162e"
BODY = "#e3e1dd"

_fonts = {}
def font(name):
    if name not in _fonts:
        f = TTFont(os.path.join(HERE, "fonts", name + ".woff2"))
        _fonts[name] = (f, f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm, f["hmtx"])
    return _fonts[name]

def f2(v):
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return s if s != "-0" else "0"

def text_path(name, text, size, x, y, spacing=0.0):
    """Outline `text` with baseline at y. Returns (path d, advance width). spacing in em."""
    f, gs, cmap, upm, hmtx = font(name)
    sc = size / upm
    pen = SVGPathPen(gs, ntos=lambda v: ("%.1f" % v).rstrip("0").rstrip(".") if v != int(v) else str(int(v)))
    cx = x
    for ch in text:
        g = cmap.get(ord(ch))
        if g is None:
            g = cmap.get(ord("?"))
        if ch != " ":
            gs[g].draw(TransformPen(pen, (sc, 0, 0, -sc, cx, y)))
        cx += hmtx[g][0] * sc + spacing * size
    return pen.getCommands(), cx - x

_used = {}
def text_uses(name, text, size, x, y, spacing=0.0):
    """Like text_path but emits <use> references to shared glyph outlines (registered for svg())."""
    f, gs, cmap, upm, hmtx = font(name)
    sc = size / upm
    out, cx = [], x
    for ch in text:
        g = cmap.get(ord(ch)) or cmap.get(ord("?"))
        if ch != " ":
            gid = f"{name[:2]}{name[-3:]}{g}".replace("-", "")
            if gid not in _used:
                pen = SVGPathPen(gs, ntos=lambda v: str(int(round(v))))
                gs[g].draw(TransformPen(pen, (1, 0, 0, -1, 0, 0)))
                _used[gid] = pen.getCommands()
            out.append(f'<use href="#{gid}" x="{f2(cx/sc)}" y="{f2(y/sc)}"/>')
        cx += hmtx[g][0] * sc + spacing * size
    return f'<g transform="scale({f2(sc) if False else repr(round(sc,5))})">' + "".join(out) + '</g>', cx - x

def mono_w(size, spacing=0.0):
    return 0.6 * size + spacing * size   # IBM Plex Mono advance is 600/1000

def cap_height(name):
    f = font(name)[0]
    return f["OS/2"].sCapHeight / font(name)[3]

INK_FILTER = lambda fid, bf="0.012 0.02", scale=2.2, seed=3: (
    f'<filter id="{fid}" x="-5%" y="-10%" width="110%" height="120%" color-interpolation-filters="sRGB">'
    f'<feTurbulence type="fractalNoise" baseFrequency="{bf}" numOctaves="2" seed="{seed}" result="n"/>'
    f'<feDisplacementMap in="SourceGraphic" in2="n" scale="{scale}" xChannelSelector="R" yChannelSelector="G"/></filter>')

# Rough edge for small stamps: high frequency, tiny displacement.
STAMP_FILTER = (
    '<filter id="rough" x="-3%" y="-15%" width="106%" height="130%" color-interpolation-filters="sRGB">'
    '<feTurbulence type="fractalNoise" baseFrequency="0.9 0.35" numOctaves="2" seed="7" result="n"/>'
    '<feDisplacementMap in="SourceGraphic" in2="n" scale="2.4" xChannelSelector="R" yChannelSelector="G"/></filter>')

# Bloodstro drop: curved-flank drop with a hollow highlight and a satellite droplet. 100x100 box.
DROP_D = ("M50 3C47 22 17 44 17 66A33 33 0 0 0 83 66C83 44 53 22 50 3Z"
          "M30 68A20 20 0 0 0 49 87C37 86 29 78 30 68Z")
SAT_D = "M88 10C87 16 80 20 80 25A8 8 0 0 0 96 25C96 20 89 16 88 10Z"

def drop(x, y, h, fill=RED):
    """Drop mark scaled so its box is h tall, top-left at x,y."""
    s = h / 100.0
    return (f'<g transform="translate({f2(x)} {f2(y)}) scale({f2(s)})" fill="{fill}">'
            f'<path fill-rule="evenodd" d="{DROP_D}" transform="rotate(-8 50 50)"/><path d="{SAT_D}"/></g>')

def lockup_body(x, y, h, fill=RED, fid="ink"):
    """Drop + BLOODSTRO. h = drop height. Returns (svg fragment, width, height)."""
    cap = cap_height("anton-400")
    size = h * 0.98 / cap * 0.80    # cap height ~ 0.78 of drop
    capmm = cap * size
    base = y + h * 0.90
    d, w = text_uses("anton-400", "BLOODSTRO", size, x + h * 1.12, base, 0.015)
    frag = (f'<g filter="url(#{fid})" fill="{fill}">{drop(x, y, h, fill)}{d}</g>')
    return frag, h * 1.12 + w, h

def stamp(x, y, label, size=15, pad=0.55, fid="rough", bg=RED, fg=GROUND, spacing=0.06):
    """Stamp (red box, dark uppercase text). x,y = top-left. Returns (fragment, width)."""
    cw = mono_w(size, spacing)
    w = len(label) * cw + pad * size * 2 - spacing * size
    hgt = size * 1.45
    d, _ = text_uses("bsmono-500", label, size, x + pad * size, y + hgt * 0.5 + size * 0.35, spacing)
    return (f'<rect x="{f2(x)}" y="{f2(y)}" width="{f2(w)}" height="{f2(hgt)}" fill="{bg}" filter="url(#{fid})"/>'
            f'<g fill="{fg}">{d}</g>'), w

def label(x, y, text, size=15, fill=BODY, font_name="bsmono-400", spacing=0.0, anchor="start"):
    w = sum(font(font_name)[4][font(font_name)[2].get(ord(c)) or font(font_name)[2][63]][0] for c in text) * size / font(font_name)[3] + spacing * size * len(text)
    if anchor == "end": x -= w
    elif anchor == "middle": x -= w / 2
    d, w = text_uses(font_name, text, size, x, y, spacing)
    return f'<g fill="{fill}">{d}</g>', w

def runs(x, y, parts, size=16, spacing=0.0):
    """Lay out a line of mixed parts: ("text", color) or ("STAMP", "stamp"). Returns (frag, end x)."""
    out, cx = [], x
    sy = y - size * 1.05      # stamp top for baseline y
    for t, st in parts:
        if st == "stamp":
            fr, w = stamp(cx, sy + size * 0.05, t, size * 0.92)
            out.append(fr); cx += w
        else:
            fr, w = label(cx, y, t, size, st if st else BODY)
            out.append(fr); cx += w
    return "".join(out), cx

HATCH_DEFS = (
    '<pattern id="hatch-fill" width="3" height="3" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
    '<rect width="3" height="3" fill="#dc1f3a"/><rect width="1" height="3" fill="#0a0a0a" opacity=".24"/></pattern>'
    '<pattern id="hatch-void" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">'
    '<rect width="1" height="5" fill="#2a2a2a"/></pattern>'
    '<pattern id="hatch-loss" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">'
    '<rect width="5" height="5" fill="#161616"/><rect width="2" height="5" fill="#454545"/></pattern>'
    '<linearGradient id="bar-grad" x1="0" x2="1"><stop offset="0" stop-color="#b8162e"/><stop offset=".78" stop-color="#dc1f3a"/><stop offset="1" stop-color="#e8324c"/></linearGradient>')

def svg(w, h, body, defs="", title="", desc=""):
    t = f"<title>{title}</title>" if title else ""
    gl = "".join(f'<path id="{k}" d="{v}"/>' for k, v in _used.items()); _used.clear()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">{t}'
            f'<defs>{defs}{gl}</defs>{body}</svg>\n')

def grain_defs():
    return ('<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.8" '
            'numOctaves="2" seed="11"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .05 0"/></filter>')

def lockup_letters(x, y, h):
    """Baseline y and the centre x of each letter of BLOODSTRO in lockup_body(x, y, h)."""
    cap = cap_height("anton-400")
    size = h * 0.98 / cap * 0.80
    base = y + h * 0.90
    f, gs, cmap, upm, hmtx = font("anton-400")
    cx, centres = x + h * 1.12, []
    for ch in "BLOODSTRO":
        adv = hmtx[cmap[ord(ch)]][0] * size / upm
        centres.append(cx + adv / 2); cx += adv + 0.015 * size
    return base, centres

DRIP_CSS = ("<style>.dp{transform-box:fill-box;transform-origin:50% 0;animation:dp var(--t,6s) ease-in var(--d,0s) infinite}"
            "@keyframes dp{0%{transform:scaleY(.15);opacity:1}55%{transform:scaleY(1) translateY(0);opacity:1}"
            "88%{transform:scaleY(1) translateY(46px);opacity:0}100%{transform:scaleY(.15);opacity:0}}"
            "@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.cur{animation:blink 1.1s steps(1) infinite}"
            "@media (prefers-reduced-motion:reduce){.dp,.cur{animation:none}.dp{transform:none}}</style>")

def drip(x, y, length, w=5, color=RED, dur=6.0, delay=0.0):
    """A hanging drip: stem + round bulb. Animated via .dp (CSS in DRIP_CSS)."""
    r = w * 0.95
    d = (f"M{f2(x-w/2)} {f2(y-1)}L{f2(x-w/2)} {f2(y+length)}A{f2(r)} {f2(r)} 0 1 0 {f2(x+w/2)} {f2(y+length)}"
         f"L{f2(x+w/2)} {f2(y-1)}Z")
    return f'<path class="dp" style="--t:{dur}s;--d:{delay}s" d="{d}" fill="{color}"/>'
