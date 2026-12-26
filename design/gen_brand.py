#!/usr/bin/env python3
"""Generate brand SVGs in brand/: logo.svg, mark.svg, favicon.svg. Needs fonttools. Run from design/."""
import os
from svgkit import *
OUT = os.path.join(HERE, "brand"); os.makedirs(OUT, exist_ok=True)

def centred(w, y, h, fill=RED):
    """Drop of ink height h, centred in a box w wide, top at y."""
    return drop((w - (DROP_INK[2] - DROP_INK[0]) * h / (DROP_INK[3] - DROP_INK[1])) / 2, y, h, fill)

H = 100
frag, w, h = lockup_body(10, 10, H)
open(f"{OUT}/logo.svg", "w").write(svg(int(w + 30), H + 20, frag, "", "Bloodstro"))
open(f"{OUT}/mark.svg", "w").write(svg(120, 120, centred(120, 8, 104), "", "Bloodstro drop"))
open(f"{OUT}/favicon.svg", "w").write(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64" role="img">'
    f'<title>Bloodstro</title><rect width="64" height="64" rx="12" fill="{GROUND}"/>'
    f'{centred(64, 12, 40)}</svg>\n')
