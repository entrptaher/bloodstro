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
    try:
        pg.goto(base + "/")
        pg.wait_for_selector("button.copy", timeout=15000)
        res["label0"] = pg.text_content("button.copy")
        pg.click("button.copy")
        pg.wait_for_function("document.querySelector('button.copy').textContent === 'Copied'", timeout=5000)
        res["clipboard"] = pg.evaluate("navigator.clipboard.readText()")
        pg.wait_for_function("document.querySelector('button.copy').textContent === 'Copy'", timeout=5000)
        res["label_after"] = pg.text_content("button.copy")
    except Exception as e:
        res["errors"].append(str(e)[-300:])
    try:
        pg.goto(base + "/search")
        pg.wait_for_selector("[data-bs=q]", timeout=15000)
        pg.wait_for_timeout(500)
        pg.keyboard.press("/")
        res["focused"] = pg.evaluate("document.activeElement && document.activeElement.dataset.bs")
        res["typed"] = pg.input_value("[data-bs=q]")
    except Exception as e:
        res["search_error"] = str(e)[-300:]
    # history: /about -> /blog -> Back, islands must mount again (router drops <script id=bs-islands>)
    hp = ctx.new_page()
    herr = []
    hp.on("pageerror", lambda e: herr.append(str(e)))
    hp.on("console", lambda m: m.type == "error" and herr.append(m.text))
    try:
        hp.goto(base + "/about")
        hp.wait_for_selector("bloodstro-island[component=Counter][hydrated]", timeout=15000)
        hp.click("a[href='/blog']")
        hp.wait_for_function("location.pathname === '/blog'", timeout=10000)
        hp.go_back()
        hp.wait_for_function("location.pathname === '/about'", timeout=10000)
        hp.wait_for_selector("bloodstro-island[component=Counter][hydrated]", timeout=10000)
        before = hp.inner_text("bloodstro-island[component=Counter] [data-bs=count]")
        hp.click("bloodstro-island[component=Counter] [data-bs=inc]")
        res["back_before"] = before
        res["back_after"] = hp.inner_text("bloodstro-island[component=Counter] [data-bs=count]")
        # header theme toggle is the <theme-toggle> inline script element (same markup as Astro twin ThemeToggle.astro)
        res["theme_before"] = hp.evaluate("document.documentElement.dataset.theme || ''")
        hp.click("theme-toggle button[aria-label='Toggle theme']")
        hp.wait_for_timeout(200)
        res["theme_after"] = hp.evaluate("document.documentElement.dataset.theme || ''")
    except Exception as e:
        herr.append(str(e)[-300:])
    res["back_errors"] = herr
    b.close()
print(json.dumps(res))
