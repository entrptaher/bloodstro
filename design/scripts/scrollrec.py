# usage: scrollrec.py <url> <out.webp> [selector-to-stop-at]: 1280x800 frames while scrolling from top to the target, then 3 s idle
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (lead's visual phase)")
import sys, os, shutil, subprocess
from playwright.sync_api import sync_playwright
url, out = sys.argv[1], sys.argv[2]; sel = sys.argv[3] if len(sys.argv) > 3 else ".bench"
tmp = os.path.expanduser("~/.cache/bs-design/frames-scroll"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 800}); pg.goto(url); pg.wait_for_timeout(1500)
    end = pg.evaluate(f"document.querySelector('{sel}').getBoundingClientRect().top + scrollY - 160")
    k = 0
    for i in range(16): pg.screenshot(path=f"{tmp}/f{k:03d}.png"); k += 1; pg.wait_for_timeout(125)   # 2 s at the top
    steps = 56
    for i in range(steps):
        pg.evaluate(f"window.scrollTo(0, {end} * {i + 1} / {steps})"); pg.wait_for_timeout(60); pg.screenshot(path=f"{tmp}/f{k:03d}.png"); k += 1
    for i in range(32): pg.wait_for_timeout(125); pg.screenshot(path=f"{tmp}/f{k:03d}.png"); k += 1     # 4 s on the bench
    b.close()
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "8", "-i", f"{tmp}/f%03d.png", "-vf", "scale=1024:-1", "-c:v", "libwebp", "-loop", "0", "-q:v", "62", out], check=True)
shutil.rmtree(tmp); print(out, os.path.getsize(out))
