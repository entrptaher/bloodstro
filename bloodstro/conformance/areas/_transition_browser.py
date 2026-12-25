"""Chromium probe for compiler_transition: persisted element survives a router navigation, direction attribute (run with islands/.venv python)."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base + "/a")
    pg.evaluate("""() => { window.__dirs = []; new MutationObserver(() => { const d = document.documentElement.getAttribute('data-bs-direction'); if (d) window.__dirs.push(d) })
        .observe(document.documentElement, { attributes: true, attributeFilter: ['data-bs-direction'] }); window.__e = document.getElementById('q'); window.__full = true }""")
    pg.fill("#q", "hello")
    pg.click("a#go")
    pg.wait_for_function("location.pathname == '/b'")
    pg.wait_for_function("document.getElementById('h').textContent == 'Page B'")
    res["same_node"] = pg.evaluate("document.getElementById('q') === window.__e")
    res["value_kept"] = pg.evaluate("document.getElementById('q').value")
    res["no_reload"] = pg.evaluate("window.__full === true")
    # Astro swapBodyElement: a kept element takes the new page's `props` unless it has transition:persist-props
    res["props_copied"] = pg.evaluate("document.getElementById('pp').getAttribute('props')")
    res["props_kept"] = pg.evaluate("document.getElementById('pk').getAttribute('props')")
    pg.go_back()
    pg.wait_for_function("location.pathname == '/a'")
    pg.wait_for_timeout(500)
    res["dirs"] = pg.evaluate("window.__dirs")
    res["after_clear"] = pg.evaluate("document.documentElement.hasAttribute('data-bs-direction')")
    res["errors"] = errors
    b.close()
print(json.dumps(res))
