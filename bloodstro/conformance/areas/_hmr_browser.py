"""Chromium probe for build_dev_hmr (run with islands/.venv/bin/python: Playwright lives there).
usage: _hmr_browser.py BASE_URL PROJECT_DIR   edits the project while the page is open, prints one JSON object."""
import json, os, sys, time
from playwright.sync_api import sync_playwright

base, proj = sys.argv[1], sys.argv[2]
page_f = os.path.join(proj, "src/pages/index.bstro")
isl_f = os.path.join(proj, "src/islands/Counter.bstro")
res = {}


def edit(path, a, b):
    t = open(path).read()
    assert a in t, (path, a)
    open(path, "w").write(t.replace(a, b))


def wait(pg, js, secs=120):
    t = time.time() + secs
    while time.time() < t:
        try:
            if pg.evaluate(js):
                return round(time.time() - (t - secs), 1)
        except Exception:
            pass  # a reload is in progress
        time.sleep(0.2)
    return None


with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base + "/")
    pg.wait_for_selector("bloodstro-island[hydrated]", timeout=30000)
    pg.click("[data-bs=inc]")
    pg.click("[data-bs=inc]")
    res["count_before"] = pg.inner_text("[data-bs=count]")
    pg.evaluate("window.__mark = 1")
    color = "getComputedStyle(document.querySelector('p.t')).color"
    res["color_before"] = pg.evaluate(color)
    # 1. style-only edit: new color, same document (mark kept), island state kept
    edit(page_f, "color: rgb(255, 0, 0)", "color: rgb(0, 0, 255)")
    res["css_secs"] = wait(pg, color + " == 'rgb(0, 0, 255)'")
    res["css_mark"] = pg.evaluate("window.__mark")
    res["css_count"] = pg.inner_text("[data-bs=count]")
    # 2. island edit: that island re-mounted (fresh state, new markup), rest of the page kept
    edit(isl_f, 'aria-live="polite"', 'aria-live="polite" data-v="2"')
    res["island_secs"] = wait(pg, "!!document.querySelector('bloodstro-island[hydrated] output[data-v=\"2\"]')")
    res["island_mark"] = pg.evaluate("window.__mark")
    res["island_count"] = pg.inner_text("[data-bs=count]")
    pg.click("[data-bs=inc]")
    res["island_count_after_click"] = pg.inner_text("[data-bs=count]")
    # 3. markup edit: full reload
    edit(page_f, "<h1>One</h1>", "<h1>Two</h1>")
    res["full_secs"] = wait(pg, "document.querySelector('h1') && document.querySelector('h1').textContent == 'Two'")
    res["full_mark"] = pg.evaluate("window.__mark === undefined ? 'gone' : 'kept'")
    res["errors"] = errors
    b.close()
print(json.dumps(res))
