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
    pen = SVGPathPen(gs, ntos=lambda v: f2(v))
    cx = x
    for ch in text:
        g = cmap.get(ord(ch))
        if g is None:
            g = cmap.get(ord("?"))
        if ch != " ":
            gs[g].draw(TransformPen(pen, (sc, 0, 0, -sc, cx, y)))
        cx += hmtx[g][0] * sc + spacing * size
    return pen.getCommands(), cx - x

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
    d, w = text_path("anton-400", "BLOODSTRO", size, x + h * 1.12, base, 0.015)
    frag = (f'<g filter="url(#{fid})" fill="{fill}">{drop(x, y, h, fill)}<path d="{d}"/></g>')
    return frag, h * 1.12 + w, h

def stamp(x, y, label, size=15, pad=0.55, fid="rough", bg=RED, fg=GROUND, spacing=0.06):
    """Stamp (red box, dark uppercase text). x,y = top-left. Returns (fragment, width)."""
    cw = mono_w(size, spacing)
    w = len(label) * cw + pad * size * 2 - spacing * size
    hgt = size * 1.45
    d, _ = text_path("bsmono-500", label, size, x + pad * size, y + hgt * 0.5 + size * 0.35, spacing)
    return (f'<rect x="{f2(x)}" y="{f2(y)}" width="{f2(w)}" height="{f2(hgt)}" fill="{bg}" filter="url(#{fid})"/>'
            f'<path d="{d}" fill="{fg}"/>'), w

def label(x, y, text, size=15, fill=BODY, font_name="bsmono-400", spacing=0.0, anchor="start"):
    d, w = text_path(font_name, text, size, 0, 0, spacing)
    if anchor == "end": x -= w
    elif anchor == "middle": x -= w / 2
    d, w = text_path(font_name, text, size, x, y, spacing)
    return f'<path d="{d}" fill="{fill}"/>', w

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
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">{t}'
            f'<defs>{defs}</defs>{body}</svg>\n')

def grain_defs():
    return ('<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.8" '
            'numOctaves="2" seed="11"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .05 0"/></filter>')
