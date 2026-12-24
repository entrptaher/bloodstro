"""Chromium probe for demo_directives (islands/.venv python): which sections are hydrated when. usage: BASE -> JSON."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
IDS = ["d-load", "d-idle", "d-hover", "d-only", "d-margin", "d-visible"]
res = {}
# hydrated: <bloodstro-island hydrated> / Astro's <astro-island> drops its `ssr` attribute once the component has hydrated
H = """(id) => { const e = document.querySelector('#' + id + ' bloodstro-island, #' + id + ' astro-island');
  if (!e) return null; return e.localName === 'astro-island' ? !e.hasAttribute('ssr') : e.hasAttribute('hydrated') }"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1000, "height": 700})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base + "/directives")
    pg.wait_for_timeout(1500)
    res["initial"] = {i: pg.evaluate(H, i) for i in IDS}
    pg.hover("#d-hover output")
    pg.wait_for_function("(%s)('d-hover')" % H, timeout=5000)
    pg.evaluate("document.getElementById('d-visible').scrollIntoView()")
    pg.wait_for_function("(%s)('d-visible')" % H, timeout=5000)
    res["after"] = {i: pg.evaluate(H, i) for i in IDS}
    counts = {}
    for i in IDS:
        pg.evaluate("(id) => document.getElementById(id).scrollIntoView()", i)
        pg.click("#%s [data-bs=inc]" % i)
        pg.wait_for_timeout(100)
        counts[i] = pg.inner_text("#%s output" % i)
    res["counts"] = counts
    res["errors"] = errors
    b.close()
print(json.dumps(res))
