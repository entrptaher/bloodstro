"""Chromium probes for compiler_islands (run with islands/.venv/bin/python: Playwright lives there).
usage: _islands_browser.py BASE_URL   prints one JSON object of results."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 800, "height": 600})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    # custom directive: its module runs, the island starts only when the module calls start()
    pg.goto(base + "/custom")
    pg.wait_for_timeout(600)
    res["custom_ran"] = pg.eval_on_selector("bloodstro-island", "e => e.dataset.dir || ''")
    res["custom_hydrated_before"] = pg.eval_on_selector("bloodstro-island", "e => e.hasAttribute('hydrated')")
    pg.hover("bloodstro-island")
    pg.wait_for_selector("bloodstro-island[hydrated]", timeout=5000)
    res["custom_hydrated_after"] = True
    res["custom_opts_seen"] = pg.eval_on_selector("bloodstro-island", "e => e.dataset.opt || ''")
    pg.click("bloodstro-island [data-bs=inc]")
    res["custom_count"] = pg.inner_text("bloodstro-island [data-bs=count]")
    # visible with rootMargin: the island 1500px below the fold starts early only with a big margin
    pg.goto(base + "/margin")
    pg.wait_for_timeout(1200)
    res["margin_far_started"] = pg.eval_on_selector("#far bloodstro-island", "e => e.hasAttribute('hydrated')")
    res["margin_plain_started"] = pg.eval_on_selector("#plain bloodstro-island", "e => e.hasAttribute('hydrated')")
    pg.evaluate("document.getElementById('plain').scrollIntoView()")
    pg.wait_for_selector("#plain bloodstro-island[hydrated]", timeout=5000)
    res["margin_plain_after_scroll"] = True
    # client:only fallback: replaced by the island
    pg.goto(base + "/only")
    pg.wait_for_selector("bloodstro-island[hydrated]", timeout=5000)
    res["only_fallback_gone"] = "Loading" not in pg.inner_html("bloodstro-island")
    res["only_count"] = pg.inner_text("bloodstro-island [data-bs=count]")
    res["errors"] = errors
    b.close()
print(json.dumps(res))
