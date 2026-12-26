#!/usr/bin/env python3
"""Record the dev loop (edit a file -> browser reloads over SSE) -> design/shots/dev-loop.webp.
Starts nothing: needs `bloodstro dev --port 4490` running in a scratch site dir (arg 2)."""
import sys, os, subprocess, glob, shutil, re
from playwright.sync_api import sync_playwright
url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4490"
site = sys.argv[2] if len(sys.argv) > 2 else __import__("os").path.join(__import__("tempfile").gettempdir(), "bloodstro-devsite")
page_file = f"{site}/src/pages/index.bstro"
orig = open(page_file).read()
H = os.path.dirname(os.path.abspath(__file__)); tmp = __import__("os").path.join(__import__("tempfile").gettempdir(), "bloodstro-vid2"); shutil.rmtree(tmp, ignore_errors=True)
html = f"""<body style="margin:0;background:#0a0a0a;color:#e3e1dd;font:14px 'IBM Plex Mono',monospace;display:flex;height:100vh">
<div style="width:42%;padding:16px;box-sizing:border-box"><div style="color:#0a0a0a;background:#dc1f3a;display:inline-block;padding:2px 8px;font-weight:700;letter-spacing:.08em">SRC/PAGES/INDEX.BSTRO</div>
<pre id=src style="white-space:pre-wrap;line-height:1.5"></pre></div>
<iframe src="{url}" style="flex:1;border:0;background:#fff;border-left:2px solid #dc1f3a"></iframe></body>"""
def show(pg, text): pg.evaluate("t=>document.getElementById('src').textContent=t", text)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 900, "height": 400}, record_video_dir=tmp, record_video_size={"width": 900, "height": 400})
        pg = ctx.new_page(); pg.set_content(html); show(pg, orig); pg.wait_for_timeout(1000)
        new = orig.replace("Hello Bloodstro</h1>", "Hello, blood.</h1>")
        open(page_file, "w").write(new); show(pg, new); pg.wait_for_timeout(6000)
        ctx.close(); b.close()
finally:
    open(page_file, "w").write(orig)
webm = glob.glob(tmp + "/*.webm")[0]; out = f"{H}/shots/dev-loop.webp"
subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-t", "8", "-i", webm, "-vf", "fps=10,scale=720:-1:flags=lanczos",
                       "-loop", "0", "-c:v", "libwebp", "-q:v", "65", "-compression_level", "6", out])
print(out, os.path.getsize(out))
