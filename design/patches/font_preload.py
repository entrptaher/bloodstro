#!/usr/bin/env python3
"""SCORE #16 (Lighthouse CLS): preload the 600 weight too. Without it the bold headings swap in after the first paint and
re-wrap (CLS 0.02-0.03 on / and /blog, measured with a PerformanceObserver; 0 with the preload). Idempotent.
usage: python3 design/patches/font_preload.py [root: repo (default) or workspace with demo/ + astro/]"""
import pathlib, sys
R = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[2]
D, A = (R / "demo", R / "astro") if (R / "demo").exists() else (R / "bloodstro-demo", R / "astro-compare")
L4 = '<link rel="preload" href="/fonts/bsmono-400.woff2" as="font" type="font/woff2" crossorigin />'
L6 = '<link rel="preload" href="/fonts/bsmono-600.woff2" as="font" type="font/woff2" crossorigin />'
for p in (D / "src/layouts/Base.bstro", A / "src/layouts/Base.astro"):
    s = p.read_text()
    if L6 in s: continue
    assert L4 in s, p
    p.write_text(s.replace(L4, L4 + "\n    " + L6, 1)); print("patched", p)
