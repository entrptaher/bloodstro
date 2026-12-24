"""Chromium probe for demo_directives (islands/.venv python): which sections are hydrated when. usage: BASE -> JSON."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
IDS = ["d-load", "d-idle", "d-hover", "d-only", "d-margin", "d-visible"]
res = {}
H = "(id) => !!document.querySelector('#' + id + ' [hydrated]')"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1000, "height": 700})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base + "/directives")
    pg.wait_for_timeout(1500)
    res["initial"] = {i: pg.evaluate(H, i) for i in IDS}
    pg.hover("#d-hover output, #d-hover [data-bs=count]")
    pg.wait_for_function("!!document.querySelector('#d-hover [hydrated]')", timeout=5000)
    pg.evaluate("document.getElementById('d-visible').scrollIntoView()")
    pg.wait_for_function("!!document.querySelector('#d-visible [hydrated]')", timeout=5000)
    res["after"] = {i: pg.evaluate(H, i) for i in IDS}
    counts = {}
    for i in IDS:
        pg.evaluate("(id) => document.getElementById(id).scrollIntoView()", i)
        pg.click("#%s [data-bs=inc], #%s [data-inc]" % (i, i))
        counts[i] = pg.inner_text("#%s output" % i)
    res["counts"] = counts
    res["errors"] = errors
    b.close()
print(json.dumps(res))
