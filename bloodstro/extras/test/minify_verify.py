#!/usr/bin/env python3
"""Verifies the HTML minifier against Chromium: for every page, the rendered text (document.body.innerText),
the <title> and the element tag sequence must be identical before and after minification.

    scripts/corpus.sh <dist dir>        # writes /tmp/bs-corpus/*.html and /tmp/bs-corpus-out/*.html.min
    ../islands/.venv/bin/python test/minify_verify.py [/tmp/bs-corpus] [/tmp/bs-corpus-out]
"""
import glob, os, sys
from playwright.sync_api import sync_playwright

src = sys.argv[1] if len(sys.argv) > 1 else "/tmp/bs-corpus"
out = sys.argv[2] if len(sys.argv) > 2 else "/tmp/bs-corpus-out"
JS = "()=>[document.title, document.body.innerText, [...document.querySelectorAll('*')].map(e=>e.localName).join(' ')]"
files = sorted(glob.glob(src + "/*.html"))
bad = raw = mini = 0
with sync_playwright() as p:
    br = p.chromium.launch()
    for f in files:
        m = os.path.join(out, os.path.basename(f) + ".min")
        a, b = open(f, encoding="utf-8").read(), open(m, encoding="utf-8").read()
        raw += len(a.encode()); mini += len(b.encode())
        res = []
        for html in (a, b):
            pg = br.new_page(viewport={"width": 1000, "height": 800})
            pg.route("**/*", lambda r: r.abort())  # layout only; no network
            pg.set_content(html)
            res.append(pg.evaluate(JS))
            pg.close()
        if res[0] != res[1]:
            bad += 1
            print("MISMATCH", f)
            for i, name in enumerate(("title", "text", "tags")):
                if res[0][i] != res[1][i]:
                    print("  ", name, repr(res[0][i][:200]), "!=", repr(res[1][i][:200]))
    br.close()
print(f"{len(files)} pages, {bad} mismatches, {raw} -> {mini} bytes ({100 - 100 * mini // max(raw, 1)}% smaller)")
sys.exit(1 if bad or not files else 0)
