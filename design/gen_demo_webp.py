#!/usr/bin/env python3
"""Record the islands live (search typing, counter click, theme toggle) -> design/shots/islands.webp (<1.5 MB, <=8 s).
Needs the Bloodstro demo preview running. usage: gen_demo_webp.py [base_url]"""
import sys, os, subprocess, glob, shutil
from playwright.sync_api import sync_playwright
base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4481"
H = os.path.dirname(os.path.abspath(__file__)); tmp = __import__("os").path.join(__import__("tempfile").gettempdir(), "bloodstro-vid"); shutil.rmtree(tmp, ignore_errors=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 900, "height": 520}, record_video_dir=tmp, record_video_size={"width": 900, "height": 520})
    pg = ctx.new_page()
    pg.goto(base + "/search"); pg.wait_for_timeout(500)
    pg.click("#q"); pg.keyboard.type("static", delay=160); pg.wait_for_timeout(700)
    pg.fill("#q", ""); pg.keyboard.type("mdx", delay=160); pg.wait_for_timeout(600)
    pg.goto(base + "/about"); pg.wait_for_timeout(400)
    btn = pg.locator('bloodstro-island[component="Counter"] button').last
    btn.scroll_into_view_if_needed()
    for _ in range(4): btn.click(); pg.wait_for_timeout(260)
    pg.click('button[aria-label="Toggle theme"]'); pg.wait_for_timeout(700)
    pg.click('button[aria-label="Toggle theme"]'); pg.wait_for_timeout(500)
    ctx.close(); b.close()
webm = glob.glob(tmp + "/*.webm")[0]
out = f"{H}/shots/islands.webp"
for fps, w, q in ((12, 720, 70), (10, 640, 60), (8, 560, 50)):
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-t", "8", "-i", webm, "-vf", f"fps={fps},scale={w}:-1:flags=lanczos",
                           "-loop", "0", "-c:v", "libwebp", "-q:v", str(q), "-compression_level", "6", out])
    if os.path.getsize(out) < 1_500_000: break
print(out, os.path.getsize(out))
