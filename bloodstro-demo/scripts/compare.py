#!/usr/bin/env python3
"""Compares the visible text of <main> and key head fields of every route between the Astro twin's
static output and the Bloodstro demo's static output. usage: compare.py [astro_dist] [demo_dist]"""
import re, sys, pathlib, html
ROOT = pathlib.Path(__file__).resolve().parents[2]
a = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "astro-compare/dist-static")
b = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / "bloodstro-demo/dist")
def text(h):
    m = re.search(r"<main[^>]*>(.*)</main>", h, re.S)
    t = m.group(1) if m else ""
    t = re.sub(r"<(script|style)\b.*?</\1>", "", t, flags=re.S)
    code = "".join(re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<pre\b.*?</pre>", t, flags=re.S))
    t = re.sub(r"<pre\b.*?</pre>", " [code] ", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    # code blocks compared with all whitespace removed (token spans differ between highlighters)
    return re.sub(r"\s+", " ", html.unescape(t)).strip() + " || " + re.sub(r"\s+", "", html.unescape(code))
def head(h):
    f = lambda p: html.unescape((re.search(p, h) or [None, ""])[1])
    return (f(r"<title>(.*?)</title>"), f(r'name="description" content="(.*?)"'), f(r'rel="canonical" href="(.*?)"'), f(r'property="og:type" content="(.*?)"'))
bad = 0; n = 0
for p in sorted(a.rglob("index.html")) + [a / "404.html"]:
    rel = p.relative_to(a)
    if str(rel).startswith("posts"): continue
    q = b / rel
    n += 1
    if not q.exists(): print("MISSING", rel); bad += 1; continue
    ha, hb = p.read_text(), q.read_text()
    if text(ha) != text(hb):
        bad += 1; ta, tb = text(ha), text(hb)
        i = next((i for i in range(min(len(ta), len(tb))) if ta[i] != tb[i]), min(len(ta), len(tb)))
        print("TEXT DIFF", rel, "\n  astro:", ta[max(0,i-40):i+60], "\n  blood:", tb[max(0,i-40):i+60])
    elif head(ha) != head(hb):
        bad += 1; print("HEAD DIFF", rel, head(ha), head(hb))
print(f"{n} pages compared, {bad} differ")
sys.exit(1 if bad else 0)
