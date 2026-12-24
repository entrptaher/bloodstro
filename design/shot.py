#!/usr/bin/env python3
"""shot.py url|file out.png [width] [height] [wait_ms]: headless Chromium screenshot via Playwright."""
import sys, os
from playwright.sync_api import sync_playwright
src, out = sys.argv[1], sys.argv[2]
w = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
h = int(sys.argv[4]) if len(sys.argv) > 4 else 600
wait = int(sys.argv[5]) if len(sys.argv) > 5 else 2500
if "://" not in src: src = "file://" + os.path.abspath(src)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": w, "height": h})
    pg.goto(src); pg.wait_for_timeout(wait); pg.screenshot(path=out, full_page=True); b.close()
