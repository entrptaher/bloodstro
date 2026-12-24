#!/usr/bin/env python3
"""Adds a `c-<check>` alias symbol to public/icons.svg for every check in parity.json that has none (default: drop).
Run after demo-agent adds a parity row, then commit both sprites (identical bytes)."""
import json, pathlib, re
root = pathlib.Path(__file__).resolve().parents[2]
ALIAS = {"demo_history": "clock", "demo_theme": "drop"}
checks = [p["check"] for p in json.load(open(root / "bloodstro-demo/src/data/parity.json"))["pages"]]
svg = (root / "bloodstro-demo/public/icons.svg").read_text()
add = "".join(f'<symbol id="c-{c}" viewBox="0 0 24 24"><use href="#{ALIAS.get(c, "drop")}"/></symbol>' for c in dict.fromkeys(checks) if f'id="c-{c}"' not in svg)
if add: svg = svg.replace("</svg>", add + "</svg>")
for s in ("bloodstro-demo", "astro-compare"): (root / s / "public/icons.svg").write_text(svg)
print("added" if add else "up to date", re.findall(r'id="c-([^"]+)"', add))
