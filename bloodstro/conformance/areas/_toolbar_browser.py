"""Chromium probe for build_ecosystem (islands/.venv python): the dev toolbar. usage: BASE"""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto(base + "/")
    pg.wait_for_selector("bs-dev-toolbar", state="attached", timeout=20000)
    pg.wait_for_selector("bloodstro-island[hydrated]", timeout=20000)
    res["buttons"] = pg.evaluate("[...document.querySelector('bs-dev-toolbar').shadowRoot.querySelectorAll('.bar button')].map(b => b.dataset.app)")
    pg.evaluate("document.querySelector('bs-dev-toolbar').shadowRoot.querySelector('button[data-app=inspect]').click()")
    res["islands"] = pg.evaluate("[...document.querySelector('bs-dev-toolbar').shadowRoot.querySelectorAll('.panel .row[data-island]')].map(r => r.dataset.island + ':' + r.textContent.includes('hydrated'))")
    pg.evaluate("document.querySelector('bs-dev-toolbar').shadowRoot.querySelector('button[data-app=audit]').click()")
    res["audit"] = pg.evaluate("[...document.querySelector('bs-dev-toolbar').shadowRoot.querySelectorAll('.panel .row[data-audit]')].map(r => r.textContent)")
    pg.evaluate("document.querySelector('bs-dev-toolbar').shadowRoot.querySelector('button[data-app=hello]').click()")
    res["app"] = pg.evaluate("document.querySelector('bs-dev-toolbar').shadowRoot.querySelector('.panel[data-app=hello]')?.textContent || ''")
    res["errors"] = errs
    b.close()
print(json.dumps(res))
