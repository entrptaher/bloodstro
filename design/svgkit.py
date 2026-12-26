"""Shared helpers for the Bloodstro SVG generators: text -> outlines (no font needed at render
time, so GitHub's <img> sandbox renders them identically), the drop mark and the lockup."""
import os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
GROUND, INK, RED = "#0a0a0a", "#f2f2f2", "#dc1f3a"

_fonts = {}
def font(name):
    if name not in _fonts:
        f = TTFont(os.path.join(HERE, "fonts", name + ".woff2"))
        _fonts[name] = (f, f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm, f["hmtx"])
    return _fonts[name]

def f2(v):
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return s if s != "-0" else "0"

_used = {}
def text_uses(name, text, size, x, y, spacing=0.0):
    """Outline `text` with baseline at y as <use> references to shared glyph paths, which svg()
    emits once in <defs>. Returns (fragment, advance width). spacing in em."""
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
    return f'<g transform="scale({repr(round(sc, 5))})">' + "".join(out) + '</g>', cx - x

def mono_w(size, spacing=0.0):
    return 0.6 * size + spacing * size   # IBM Plex Mono advance is 600/1000

def cap_height(name):
    f = font(name)[0]
    return f["OS/2"].sCapHeight / font(name)[3]

# Bloodstro drop: the full teardrop of the `drop` symbol in the demo icon sprite (24x24 box: rounded
# tip, straight flanks, circular bottom). Its ink spans x 4.6..19.4, y 1.69..22.48.
DROP_D = "M10.9 2.3a1.3 1.3 0 0 1 2.2 0l5.2 8.9a7.4 7.4 0 1 1-12.6 0z"
DROP_INK = (4.6, 1.69, 19.4, 22.48)

def drop(x, y, h, fill=RED):
    """Drop mark with its ink box h tall, top-left at x,y."""
    s = h / (DROP_INK[3] - DROP_INK[1])
    return (f'<path transform="translate({f2(x - DROP_INK[0] * s)} {f2(y - DROP_INK[1] * s)}) scale({f2(s)})"'
            f' d="{DROP_D}" fill="{fill}"/>')

def lockup_body(x, y, h, fill=RED):
    """Drop + BLOODSTRO. h = drop height. Returns (svg fragment, width, height)."""
    cap = cap_height("anton-400")
    size = h * 0.98 / cap * 0.80    # cap height ~ 0.78 of drop
    base = y + h * 0.90
    d, w = text_uses("anton-400", "BLOODSTRO", size, x + h * 1.12, base, 0.015)
    return f'{drop(x, y, h, fill)}<g fill="{fill}">{d}</g>', h * 1.12 + w, h

def svg(w, h, body, defs="", title="", desc=""):
    t = f"<title>{title}</title>" if title else ""
    d = f"<desc>{desc}</desc>" if desc else ""
    gl = "".join(f'<path id="{k}" d="{v}"/>' for k, v in _used.items()); _used.clear()
    df = f"<defs>{defs}{gl}</defs>" if defs or gl else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f'{t}{d}{df}{body}</svg>\n')
