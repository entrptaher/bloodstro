"""Chromium probe for demo_scripts (islands/.venv python). usage: BASE -> JSON."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base + "/scripts")
    pg.wait_for_timeout(500)
    pg.click("#spill")
    res["one"] = pg.inner_text("#drops")
    pg.click("#spill")
    res["two"] = pg.inner_text("#drops")
    res["drops"] = pg.evaluate("document.querySelectorAll('.splat .drop').length")
    res["first"] = pg.evaluate("(() => { const d = document.querySelector('.splat .drop'); return [d.style.left, d.style.top, d.style.width] })()")
    pg.click("#mop")
    res["mopped"] = [pg.inner_text("#drops"), pg.evaluate("document.querySelectorAll('.splat .drop').length")]
    res["errors"] = errors
    b.close()
print(json.dumps(res))
