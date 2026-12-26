# light-theme screenshots of home/showcase/post/404 + bench, both twins (4480/4481) -> _work/shots/design-*-light*.png
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (browser check)")
SHOTS = __import__("os").path.expanduser("~/.cache/bloodstro-design/shots")
import os
os.makedirs(SHOTS, exist_ok=True)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch()
    for port,sfx in ((4480,""),(4481,"-astro")):
        ctx=b.new_context(viewport={"width":1100,"height":900},reduced_motion="reduce"); ctx.add_init_script("localStorage.setItem('theme','light')")
        for u,n in (("/","home"),("/showcase","showcase"),("/blog/islands-explained","post"),("/nope","404")):
            pg=ctx.new_page(); pg.goto(f"http://127.0.0.1:{port}{u}"); pg.wait_for_timeout(700)
            pg.screenshot(path=f"{SHOTS}/design-{n}-light{sfx}.png", full_page=(n=="home"))
            if n=="home": pg.locator(".bench").screenshot(path=f"{SHOTS}/design-bench-light{sfx}.png")
            pg.close()
    b.close()
