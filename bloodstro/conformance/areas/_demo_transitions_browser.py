"""Chromium probe for demo_transitions (run with islands/.venv python): list -> detail through the client router.
usage: _demo_transitions_browser.py BASE  prints one JSON object."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base + "/transitions")
    pg.wait_for_timeout(500)
    pg.evaluate("() => { window.__full = true; window.__pad = document.querySelector('input[name=pad]') }")
    pg.fill("input[name=pad]", "kept text")
    pg.click(".vt-card h2 a >> nth=0")
    pg.wait_for_function("location.pathname.startsWith('/transitions/') && location.pathname.length > 13", timeout=8000)
    pg.wait_for_selector(".vt-body", timeout=8000)
    res["path"] = pg.evaluate("location.pathname")
    res["no_reload"] = pg.evaluate("window.__full === true")
    res["value_kept"] = pg.evaluate("document.querySelector('input[name=pad]').value")
    res["same_node"] = pg.evaluate("document.querySelector('input[name=pad]') === window.__pad")
    res["h1"] = pg.inner_text("h1")
    res["errors"] = errors
    b.close()
print(json.dumps(res))
