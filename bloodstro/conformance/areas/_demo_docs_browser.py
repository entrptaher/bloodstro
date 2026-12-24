"""Chromium probe for demo_docs (islands/.venv python). usage: BASE -> JSON."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1400, "height": 900})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base + "/docs/start/introduction")
    pg.fill("#docs-q", "route prio")
    pg.wait_for_selector("#docs-hits li a", timeout=5000)
    res["hits"] = pg.eval_on_selector_all("#docs-hits li a", "els => els.map(a => [a.getAttribute('href'), a.textContent])")
    pg.click("#docs-hits li a >> nth=0")
    pg.wait_for_function("location.pathname == '/docs/guides/routing'", timeout=8000)
    pg.wait_for_timeout(300)
    res["landed"] = pg.evaluate("location.pathname + location.hash")
    res["target_exists"] = pg.evaluate("!!document.getElementById(location.hash.slice(1))")
    pg.fill("#docs-q", "zzzz")
    pg.wait_for_timeout(300)
    res["none"] = pg.inner_text("#docs-hits")
    pg.goto(base + "/docs/start/installation")
    pg.wait_for_timeout(300)
    vis = "() => [...document.querySelectorAll('[role=tabpanel]')].map(p => !p.hidden)"
    res["tabs_initial"] = pg.evaluate(vis)
    pg.click("[role=tab] >> text=Server")
    res["tabs_after_click"] = pg.evaluate(vis)
    res["selected_after_click"] = pg.evaluate("[...document.querySelectorAll('[role=tab]')].map(t => t.getAttribute('aria-selected'))")
    pg.keyboard.press("ArrowLeft")
    res["tabs_after_key"] = pg.evaluate(vis)
    res["focus"] = pg.evaluate("document.activeElement.textContent")
    res["errors"] = errors
    b.close()
print(json.dumps(res))
