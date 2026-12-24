"""Chromium probe for demo_island (islands/.venv python). usage: BASE [visits] -> JSON: the greeting before and after the island."""
import json, sys
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

base, visits = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    ctx = b.new_context()
    if visits:
        ctx.add_cookies([{"name": "bs_visits", "value": visits, "domain": urlparse(base).hostname, "path": "/"}])
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    island_reqs = []
    pg.on("request", lambda r: island_reqs.append(r.url) if "/_server-islands/" in r.url else None)
    pg.goto(base + "/island")
    pg.wait_for_function("!document.querySelector('.greet-wait')", timeout=8000)
    res["greeting"] = " ".join(pg.inner_text(".greet").split())
    res["island_requests"] = len(island_reqs)
    res["errors"] = errors
    b.close()
print(json.dumps(res))
