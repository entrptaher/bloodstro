#!/usr/bin/env python3
"""Generate brand SVGs in brand/: logo.svg, mark.svg, favicon.svg. Needs fonttools. Run from design/."""
import os
from svgkit import *
OUT = os.path.join(HERE, "brand"); os.makedirs(OUT, exist_ok=True)

# logo (red on transparent, for dark backgrounds) and logo on ground
H = 100
frag, w, h = lockup_body(10, 10, H)
logo = svg(int(w + 30), H + 20, frag, INK_FILTER("ink", "0.012 0.02", 2.6), "Bloodstro")
open(f"{OUT}/logo.svg", "w").write(logo)

mark = svg(120, 120, f'<g filter="url(#ink)">{drop(8, 8, 104)}</g>', INK_FILTER("ink", "0.02 0.03", 2.0), "Bloodstro drop")
open(f"{OUT}/mark.svg", "w").write(mark)

fav = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><title>Bloodstro</title>'
       f'<rect width="64" height="64" rx="12" fill="{GROUND}"/>'
       f'<g transform="translate(8 6) scale(.48)" fill="{RED}"><path fill-rule="evenodd" d="{DROP_D}" transform="rotate(-8 50 50)"/>'
       f'<path d="{SAT_D}"/></g></svg>\n')
open(f"{OUT}/favicon.svg", "w").write(fav)
