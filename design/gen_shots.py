#!/usr/bin/env python3
"""Side-by-side Bloodstro vs Astro screenshots (from design/site/shots) -> design/shots/*.webp (<120 KB each)."""
import os, subprocess
from PIL import Image, ImageDraw, ImageFont
H = os.path.dirname(os.path.abspath(__file__))
SRC, DST = f"{H}/site/shots", f"{H}/shots"; os.makedirs(DST, exist_ok=True)
FONT = ImageFont.truetype(subprocess.check_output(["fc-match", "-f", "%{file}", "monospace:bold"]).decode(), 15)
BG, RED = (10, 10, 10), (220, 31, 58)
def pair(page, vw, out_w_each, crop_h):
    ims = []
    for s in ("bloodstro", "astro"):
        im = Image.open(f"{SRC}/{s}-{page}-{vw}.png").convert("RGB")
        im = im.crop((0, 0, im.width, min(im.height, crop_h)))
        sc = out_w_each / im.width
        ims.append(im.resize((out_w_each, int(im.height * sc)), Image.LANCZOS))
    gap, bar = 16, 34
    W = out_w_each * 2 + gap; Hh = max(i.height for i in ims) + bar
    c = Image.new("RGB", (W, Hh), BG); d = ImageDraw.Draw(c)
    for k, (im, name) in enumerate(zip(ims, ("BLOODSTRO", "ASTRO 7.5.3"))):
        x = k * (out_w_each + gap)
        d.rectangle([x, 8, x + d.textlength(name, font=FONT) + 20, 28], fill=RED if k == 0 else (60, 60, 60))
        d.text((x + 10, 10), name, fill=BG if k == 0 else (230, 230, 230), font=FONT)
        c.paste(im, (x, bar))
    return c
jobs = [("home", 1280, 640, 1100), ("post", 1280, 640, 1100), ("search", 1280, 640, 900),
        ("home", 390, 300, 1000), ("post", 390, 300, 1000), ("search", 390, 300, 800)]
for page, vw, w, ch in jobs:
    c = pair(page, vw, w, ch); _d = __import__("os").path.join(__import__("tempfile").gettempdir(), "bloodstro-shots"); __import__("os").makedirs(_d, exist_ok=True); png = f"{_d}/{page}-{vw}.png"; c.save(png)
    out = f"{DST}/{page}-{vw}.webp"
    for q in (80, 70, 60, 50):
        subprocess.check_call(["cwebp", "-quiet", "-q", str(q), png, "-o", out])
        if os.path.getsize(out) < 120_000: break
    print(out, os.path.getsize(out), "q", q)
