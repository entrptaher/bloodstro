# capture half (Playwright venv); analysis: dripstats.py. usage: dripmeter.py <name> <url> [selector-to-scroll] [w h]: 40 frames, 250 ms apart -> drop events + _work/shots/design-<name>.webp
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (lead's visual phase)")
import sys, subprocess, os, shutil
from playwright.sync_api import sync_playwright
name, url = sys.argv[1], sys.argv[2]; sel = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
W, H = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (600, 260)
tmp = os.path.expanduser(f"~/.cache/bs-design/frames-{name}"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": W, "height": H}); pg.goto(url); pg.wait_for_timeout(800)
    pour = os.environ.get("POUR")  # scroll the target in gradually during the first frames, to record the pour
    if sel:
        pg.locator(sel).first.scroll_into_view_if_needed(); pg.evaluate("window.scrollBy(0,-40)")
        if pour: pg.evaluate("window.scrollBy(0,-%d)" % (H + 40))
        pg.wait_for_timeout(600)
    for i in range(40):  # 250 ms apart
        if pour and i < 12: pg.evaluate("window.scrollBy(0,%d)" % ((H + 40) // 12))
        pg.screenshot(path=f"{tmp}/f{i:03d}.png"); pg.wait_for_timeout(250)
    b.close()
import subprocess as _s; _s.run(["python3", os.path.join(os.path.dirname(__file__), "dripstats.py"), name, tmp], check=True)
