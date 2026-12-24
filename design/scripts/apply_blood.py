#!/usr/bin/env python3
"""Puts design/blood.css into both global.css files (between BLOOD markers) and the header blood svg into both Header components."""
import pathlib, re
R = pathlib.Path(__file__).resolve().parents[2]
css = (R / "design/blood.css").read_text(); svg = (R / "design/blood.header.svg.html").read_text().strip()
for site in ("bloodstro-demo", "astro-compare"):
    p = R / site / "src/styles/global.css"; s = p.read_text()
    s = re.sub(r"/\* BLOOD:BEGIN.*?/\* BLOOD:END \*/\n?", "", s, flags=re.S)
    p.write_text(s.rstrip("\n") + "\n" + css)
for p in (R / "bloodstro-demo/src/components/Header.bstro", R / "astro-compare/src/components/Header.astro"):
    s = p.read_text()
    s = re.sub(r"\n  <!-- blood -->.*?<!-- /blood -->", "", s, flags=re.S)
    s = re.sub(r"(Field Notes</a>)", lambda m: m.group(1) + f"\n  <!-- blood -->{svg}<!-- /blood -->", s, count=1)
    p.write_text(s)
print("ok")
