#!/usr/bin/env python3
"""Puts design/blood.css into both global.css files (between BLOOD markers) and the header blood svg into both Header components."""
import pathlib, re, sys
R = pathlib.Path(__file__).resolve().parents[2]
css = (R / "design/blood.css").read_text(); svg = (R / "design/blood.header.svg.html").read_text().strip()
# the stylesheet source is design/site/global.src.css; the sites get it split (design/split_css.py) once their pages
# import the feature files (design/patches/css_split.py), before that as one monolithic global.css
src = R / "design/site/global.src.css"; s = src.read_text()
s = re.sub(r"/\* BLOOD:BEGIN.*?/\* BLOOD:END \*/\n?", "", s, flags=re.S)
src.write_text(s.rstrip("\n") + "\n" + css)
import subprocess, shutil
if (R / "bloodstro-demo/src/styles/demo.css").exists(): subprocess.run([sys.executable, str(R / "design/split_css.py")], check=True)
else:
    for site in ("bloodstro-demo", "astro-compare"): shutil.copy(src, R / site / "src/styles/global.css")
for p in (R / "bloodstro-demo/src/components/Header.bstro", R / "astro-compare/src/components/Header.astro"):
    s = p.read_text()
    s = re.sub(r"\n  <!-- blood -->.*?<!-- /blood -->", "", s, flags=re.S)
    s = re.sub(r"(Field Notes</a>)", lambda m: m.group(1) + f"\n  <!-- blood -->{svg}<!-- /blood -->", s, count=1)
    p.write_text(s)
print("ok")
