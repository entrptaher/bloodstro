"""Chromium probe for build_dev_fastedit (run via lib.BROWSER_PY so lib.py's RSS/flock guard applies).
usage: _build_dev_fastedit_browser.py BASE_URL PROJECT_DIR — performs two plain text edits to index.bstro's <h1>
and checks each reloads the page, shows the new heading and keeps dynamic expressions and props intact.
Prints one JSON object."""
import json, os, re, sys, time
from playwright.sync_api import sync_playwright

base, proj = sys.argv[1], sys.argv[2]
page_f = os.path.join(proj, "src/pages/index.bstro")
res = {}


def set_h1(text):
    src = open(page_f).read()
    out, n = re.subn(r"<h1>[^<]*</h1>", "<h1>%s</h1>" % text, src, count=1)
    assert n == 1, src[:200]
    open(page_f, "w").write(out)


def wait_h1(pg, text, secs=60):
    t0 = time.time()
    while time.time() - t0 < secs:
        try:
            ok = pg.evaluate(
                "document.querySelector('h1') && document.querySelector('h1').textContent == %s && window.__mark === undefined"
                % json.dumps(text))
            if ok:
                return round(time.time() - t0, 3)
        except Exception:
            pass
        time.sleep(0.1)
    return None


with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base + "/", wait_until="load", timeout=60000)
    pg.wait_for_selector("main h1", timeout=30000)
    res["h1_before"] = pg.inner_text("main h1")
    res["dyn_before"] = pg.inner_text("#dyn")
    res["badge_before"] = pg.inner_text(".badge")
    pg.evaluate("window.__mark = 'keepme'")

    set_h1("Browser edit one")
    res["edit1_s"] = wait_h1(pg, "Browser edit one")
    res["mark1"] = pg.evaluate("window.__mark === undefined ? 'reloaded' : window.__mark")
    res["dyn1"] = pg.inner_text("#dyn")
    res["badge1"] = pg.inner_text(".badge")

    pg.evaluate("window.__mark = 'keepme2'")
    set_h1("Browser edit two")
    res["edit2_s"] = wait_h1(pg, "Browser edit two")
    res["mark2"] = pg.evaluate("window.__mark === undefined ? 'reloaded' : window.__mark")
    res["dyn2"] = pg.inner_text("#dyn")
    res["badge2"] = pg.inner_text(".badge")
    res["errors"] = errors
    b.close()
print(json.dumps(res))
