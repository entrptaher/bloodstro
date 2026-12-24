"""Chromium probe for build_island_api (islands/.venv python): the demo's CopyCode and Search islands. usage: BASE -> JSON."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {"errors": []}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    ctx = b.new_context()
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: res["errors"].append(str(e)))
    pg.goto(base + "/")
    pg.wait_for_selector("button.copy", timeout=15000)
    res["label0"] = pg.text_content("button.copy")
    pg.click("button.copy")
    pg.wait_for_function("document.querySelector('button.copy').textContent === 'Copied'", timeout=5000)
    res["clipboard"] = pg.evaluate("navigator.clipboard.readText()")
    pg.wait_for_function("document.querySelector('button.copy').textContent === 'Copy'", timeout=5000)
    res["label_after"] = pg.text_content("button.copy")
    pg.goto(base + "/search")
    pg.wait_for_selector("[data-bs=q]", timeout=15000)
    pg.wait_for_timeout(500)
    pg.keyboard.press("/")
    res["focused"] = pg.evaluate("document.activeElement && document.activeElement.dataset.bs")
    res["typed"] = pg.input_value("[data-bs=q]")
    b.close()
print(json.dumps(res))
