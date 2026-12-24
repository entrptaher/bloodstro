#!/usr/bin/env python3
"""Screenshot both sites. usage: shoot.py [bloodstro_url astro_url]  (defaults: 4481, 4482)"""
import sys, pathlib
from playwright.sync_api import sync_playwright
B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4481"
A = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:4482"
PAGES = {"home": "/", "post": "/blog/why-static-first", "list": "/blog", "tag": "/tags/performance",
         "search": "/search", "about": "/about", "404": "/nope"}
out = pathlib.Path(__file__).parent / "shots"; out.mkdir(exist_ok=True)
with sync_playwright() as p:
    br = p.chromium.launch()
    for name, base in (("bloodstro", B), ("astro", A)):
        for w, h in ((1280, 900), (390, 800)):
            ctx = br.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if "--still" in sys.argv else "no-preference")
            pg = ctx.new_page()
            for page, path in PAGES.items():
                pg.goto(base + path); pg.wait_for_timeout(1200)
                pg.screenshot(path=str(out / f"{name}-{page}-{w}.png"), full_page=True)
            ctx.close()
    br.close()
