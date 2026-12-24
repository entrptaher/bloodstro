"""Chromium probe for build_ecosystem (islands/.venv python): Alpine counters before and after a client-router navigation. usage: BASE"""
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
    pg.wait_for_selector("#c1 span", timeout=10000)
    pg.wait_for_function("document.querySelector('#c1 span').textContent === '0'", timeout=10000)
    pg.click("#c1 button")
    res["first"] = pg.inner_text("#c1 span")
    pg.click("a[href='/two']")
    pg.wait_for_function("location.pathname === '/two'", timeout=10000)
    pg.wait_for_function("document.querySelector('#c2 span') && document.querySelector('#c2 span').textContent === '5'", timeout=10000)
    pg.click("#c2 button")
    res["second"] = pg.inner_text("#c2 span")
    res["class"] = pg.get_attribute("#c2", "class")
    pg.go_back()
    pg.wait_for_function("location.pathname === '/'", timeout=10000)
    pg.wait_for_function("document.querySelector('#c1 span') && document.querySelector('#c1 span').textContent === '0'", timeout=10000)
    pg.click("#c1 button")
    res["back"] = pg.inner_text("#c1 span")
    res["errors"] = errs
    b.close()
print(json.dumps(res))
