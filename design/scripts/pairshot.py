# usage: pairshot.py <step> <bs-base> <astro-base> <w> <path>...  reduced motion, full page; prints pixel diff per path
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (browser check)")
import sys, subprocess
from playwright.sync_api import sync_playwright
step, A, B, W = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]); out = os.path.expanduser("~/.cache/bloodstro-design/shots/"); os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": W, "height": 800}, reduced_motion="reduce")
    for u in sys.argv[5:]:
        n = u.strip("/").replace("/", "-") or "home"
        for base, sfx in ((A, ""), (B, "-astro")):
            pg = ctx.new_page(); pg.goto(base + u); pg.wait_for_timeout(900); pg.screenshot(path=f"{out}design-{n}-{step}-{W}{sfx}.png", full_page=True); pg.close()
        subprocess.run(["python3", "-c", f"""
from PIL import Image, ImageChops
a=Image.open('{out}design-{n}-{step}-{W}.png').convert('RGB'); b=Image.open('{out}design-{n}-{step}-{W}-astro.png').convert('RGB')
if a.size!=b.size: print('{u}', 'size', a.size, b.size)
else:
  d=ImageChops.difference(a,b).convert('L').point(lambda v:255 if v>13 else 0); n=sum(1 for v in d.getdata() if v); print('{u}', '%.2f%%'%(100*n/(a.width*a.height)), d.getbbox())
"""])
    b.close()
