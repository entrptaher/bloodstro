# run with bloodstro/islands/.venv/bin/python
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (browser check)")
import sys
from playwright.sync_api import sync_playwright
step=sys.argv[1]; out=os.path.expanduser("~/.cache/bloodstro-design/shots/"); os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch()
    for port,sfx in ((4480,""),(4481,"-astro")):
        pg=b.new_page(viewport={"width":1280,"height":900}); pg.goto(f"http://127.0.0.1:{port}/")
        pg.locator(".bench").scroll_into_view_if_needed(); pg.wait_for_timeout(1500)
        for t in ("build","ssr","memory","deploy"):
            pg.locator("[role=tab]",has_text=t).click(); pg.wait_for_timeout(700)
            pg.locator(".bench").scroll_into_view_if_needed(); pg.mouse.wheel(0,120); pg.wait_for_timeout(900)
            pg.locator(".bench").screenshot(path=f"{out}design-bench-{t}-{step}{sfx}.png")
    b.close()
