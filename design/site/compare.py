#!/usr/bin/env python3
"""Writes design/site/shots/compare.html: a grid of every screenshot, Bloodstro left, Astro right."""
import pathlib
d = pathlib.Path(__file__).parent / "shots"
pages = ["home", "post", "list", "tag", "search", "about", "404"]
h = ['<!doctype html><meta charset="utf-8"><title>Bloodstro vs Astro</title><style>body{background:#0a0a0a;color:#eee;font:14px monospace;margin:1rem}h2{text-transform:uppercase;letter-spacing:.15em;border-top:1px solid #333;padding-top:1rem}.g{display:grid;grid-template-columns:1fr 1fr;gap:12px}.m{grid-template-columns:repeat(4,1fr)}img{width:100%;border:1px solid #333}</style><h1>Bloodstro (left) and Astro (right)</h1>']
for p in pages:
    h.append(f"<h2>{p}</h2><div class=g><figure><figcaption>bloodstro 1280</figcaption><img loading=lazy src=bloodstro-{p}-1280.png></figure><figure><figcaption>astro 1280</figcaption><img loading=lazy src=astro-{p}-1280.png></figure></div>")
    h.append(f"<div class='g m'><figure><figcaption>bloodstro 390</figcaption><img loading=lazy src=bloodstro-{p}-390.png></figure><figure><figcaption>astro 390</figcaption><img loading=lazy src=astro-{p}-390.png></figure></div>")
(d / "compare.html").write_text("\n".join(h))
