"""Chromium probe for demo_frameworks (islands/.venv python): the React client:only counter mounts and counts, and the
Tailwind cards get the utilities' computed styles. usage: BASE -> JSON."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {}
# Tailwind: what the utilities resolve to on the first card (grid at 1280 px wide is 3 columns via sm:grid-cols-3)
STYLE = """() => { const g = document.querySelector('main .grid'), c = g && g.firstElementChild, n = c && c.firstElementChild;
  if (!n) return null; const s = getComputedStyle(n), gs = getComputedStyle(g), cs = getComputedStyle(c);
  return { cols: gs.gridTemplateColumns.split(' ').length, gap: gs.columnGap, size: s.fontSize, weight: s.fontWeight,
           color: s.color, radius: cs.borderTopLeftRadius, pad: cs.paddingTop } }"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base + "/react")
    pg.wait_for_selector("#r-only output", timeout=10000)
    res["start"] = pg.inner_text("#r-only output")
    pg.click("#r-only [data-bs=inc]")
    pg.click("#r-only [data-bs=inc]")
    pg.wait_for_timeout(100)
    res["after_inc"] = pg.inner_text("#r-only output")
    pg.click("#r-only [data-bs=dec]")
    pg.wait_for_timeout(100)
    res["after_dec"] = pg.inner_text("#r-only output")
    pg.goto(base + "/tailwind")
    pg.wait_for_load_state("load")
    res["tailwind"] = pg.evaluate(STYLE)
    res["errors"] = errors
    b.close()
print(json.dumps(res))
