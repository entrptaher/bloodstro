# usage: fullset.py <tag> <base> <w> : full-page reduced-motion shots of a fixed page list -> ~/.cache/bs-design/full/<tag>/<w>/<name>.png
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (lead's visual phase)")
import sys, os
from playwright.sync_api import sync_playwright
tag, base, W = sys.argv[1], sys.argv[2].rstrip("/"), int(sys.argv[3])
PAGES = ["/", "/blog", "/blog/islands-explained", "/blog/callouts-in-mdx", "/tags/css", "/showcase", "/about", "/data", "/directives", "/fonts",
         "/gallery", "/gallery/notes", "/hello", "/fr/hello", "/hooks", "/paginate", "/routes", "/routes/docs/intro", "/scripts", "/slots", "/styles",
         "/transitions", "/transitions/callouts-in-mdx", "/search", "/docs", "/docs/guides/islands", "/compare", "/compare/weight", "/compare/home", "/nope"]
out = os.path.expanduser(f"~/.cache/bs-design/full/{tag}/{W}"); os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": W, "height": 900}, reduced_motion="reduce")
    for u in PAGES:
        pg = ctx.new_page(); r = pg.goto(base + u); pg.wait_for_timeout(500)
        pg.screenshot(path=f"{out}/{(u.strip('/') or 'home').replace('/', '_')}.png", full_page=True); pg.close()
    b.close()
