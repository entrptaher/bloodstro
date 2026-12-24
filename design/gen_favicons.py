#!/usr/bin/env python3
"""Favicon set for both sites: favicon.svg (drop with a falling droplet), favicon.ico (16,32,48), apple-touch-icon.png,
icon-192.png, icon-512.png, site.webmanifest. Needs rsvg-convert and pillow. Writes to bloodstro-demo/public and astro-compare/public."""
import subprocess, pathlib, io, json
from PIL import Image
root = pathlib.Path(__file__).resolve().parents[1]
SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><title>Bloodstro</title><rect width="64" height="64" rx="12" fill="#0a0a0a"/><path fill="#dc1f3a" fill-rule="evenodd" d="M31 5.5c-3 10-17 22-17 33a17 17 0 0 0 34 0c0-11-14-23-17-33zM22 40a9 9 0 0 0 9 9c-6-1-10-4-9-9z"/><path fill="#dc1f3a" d="M50 14c-.6 3.2-4 5.2-4 7.8a4 4 0 0 0 8 0c0-2.6-3.4-4.6-4-7.8z" transform="translate(-1 -1)"/><path fill="#dc1f3a" d="M31 54.5c-1.2 2.6-2.6 3.8-2.6 5.2a2.6 2.6 0 0 0 5.2 0c0-1.4-1.4-2.6-2.6-5.2z"/></svg>
'''
def png(size):
    out = subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), "/dev/stdin"], input=SVG.encode(), capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(out)).convert("RGBA")
manifest = json.dumps({"name": "Field Notes", "short_name": "Field Notes", "icons": [
    {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"}],
    "theme_color": "#0a0a0a", "background_color": "#0a0a0a", "display": "browser"}, indent=1) + "\n"
for site in ("bloodstro-demo", "astro-compare"):
    d = root / site / "public"
    (d / "favicon.svg").write_text(SVG)
    png(180).save(d / "apple-touch-icon.png", optimize=True); png(192).save(d / "icon-192.png", optimize=True); png(512).save(d / "icon-512.png", optimize=True)
    png(48).save(d / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    (d / "site.webmanifest").write_text(manifest)
