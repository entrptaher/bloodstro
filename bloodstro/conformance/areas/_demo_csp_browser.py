"""Chromium probe for demo_cookies (islands/.venv python): loads /cookies twice, collects CSP violations and page errors,
reads the counter. usage: BASE -> JSON."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1]
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page()
    msgs = []
    pg.on("console", lambda m: msgs.append(m.text) if "Content Security Policy" in m.text or "Content-Security-Policy" in m.text else None)
    pg.on("pageerror", lambda e: msgs.append("pageerror: " + str(e)))
    pg.goto(base + "/cookies")
    pg.wait_for_timeout(800)
    res["first"] = pg.inner_text(".ck-n")
    pg.goto(base + "/cookies")
    pg.wait_for_timeout(800)
    res["second"] = pg.inner_text(".ck-n")
    res["theme_island"] = pg.evaluate("!!document.querySelector('[hydrated]') || !!document.querySelector('site-theme-toggle, theme-toggle, [data-theme-toggle]')")
    pg.goto(base + "/cookies?reset=1")
    res["after_reset"] = pg.inner_text(".ck-n")
    res["js_cookie_visible"] = pg.evaluate("document.cookie.includes('bs_visits')")
    res["violations"] = msgs
    b.close()
print(json.dumps(res))
