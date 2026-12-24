"""Chromium probe for demo_history and demo_theme (islands/.venv python). usage: BASE -> JSON."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {}
COUNT = "() => { const o = document.querySelector('main output'); return o ? o.textContent.trim() : null }"
INC = "main [data-bs=inc], main [data-inc]"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    # Back/Forward: the about page's counter island after a client-router round trip and history Back
    pg.goto(base + "/about")
    pg.evaluate("window.__full = true")
    pg.locator(INC).scroll_into_view_if_needed()
    pg.wait_for_timeout(600)
    pg.click(INC)
    res["about_first"] = pg.evaluate(COUNT)
    pg.click("header nav a[href='/blog']")
    pg.wait_for_function("location.pathname == '/blog'", timeout=8000)
    pg.wait_for_timeout(400)
    pg.go_back()
    pg.wait_for_function("location.pathname == '/about'", timeout=8000)
    pg.wait_for_timeout(800)
    res["about_soft"] = pg.evaluate("window.__full === true")
    before = pg.evaluate(COUNT)
    pg.locator(INC).scroll_into_view_if_needed()
    pg.wait_for_timeout(600)
    pg.click(INC)
    pg.wait_for_timeout(200)
    after = pg.evaluate(COUNT)
    res["about_back"] = [before, after]
    pg.go_forward()
    pg.wait_for_function("location.pathname == '/blog'", timeout=8000)
    res["forward_ok"] = True
    # transitions: list -> detail -> Back -> the router still navigates
    pg.goto(base + "/transitions")
    pg.evaluate("window.__full = true")
    pg.click(".vt-card h2 a >> nth=0")
    pg.wait_for_function("location.pathname.startsWith('/transitions/')", timeout=8000)
    pg.go_back()
    pg.wait_for_function("location.pathname == '/transitions'", timeout=8000)
    pg.wait_for_timeout(500)
    pg.click(".vt-card h2 a >> nth=1")
    pg.wait_for_function("location.pathname.startsWith('/transitions/')", timeout=8000)
    pg.wait_for_selector(".vt-body", timeout=8000)
    res["transitions_after_back"] = pg.evaluate("[location.pathname, window.__full === true]")
    # theme: a stored theme survives a client-router swap
    pg.goto(base + "/about")
    pg.evaluate("localStorage.setItem('theme', 'light')")
    pg.goto(base + "/about")
    res["theme_load"] = pg.evaluate("document.documentElement.dataset.theme || ''")
    pg.click("header nav a[href='/blog']")
    pg.wait_for_function("location.pathname == '/blog'", timeout=8000)
    pg.wait_for_timeout(500)
    res["theme_after_swap"] = pg.evaluate("document.documentElement.dataset.theme || ''")
    res["theme_soft"] = pg.evaluate("performance.getEntriesByType('navigation').length == 1 && !!window.__full === false")
    res["errors"] = errors
    b.close()
print(json.dumps(res))
