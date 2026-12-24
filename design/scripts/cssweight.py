#!/usr/bin/env python3
"""cssweight.py <dist-a> <dist-b> [--pages]: CSS bytes per page (linked stylesheets + inline <style>, brotli q11), per dist.
Prints median / mean / max and, with --pages, every page. SCORE #9 measurement."""
import sys, os, re, glob, brotli, statistics
def page_css(dist, html):
    h = open(html, encoding="utf8", errors="ignore").read()
    out = []
    for href in re.findall(r'<link[^>]+rel="?stylesheet"?[^>]*href="([^"]+)"', h) + re.findall(r'<link[^>]+href="([^"]+)"[^>]+rel="?stylesheet"?', h):
        p = os.path.join(dist, href.split("?")[0].lstrip("/"))
        if os.path.exists(p): out.append(open(p, "rb").read())
    out += [s.encode() for s in re.findall(r"<style[^>]*>(.*?)</style>", h, re.S)]
    return sum(len(brotli.compress(x, quality=11)) for x in dict.fromkeys(out))
res = {}
for dist in [a for a in sys.argv[1:] if not a.startswith("--")]:
    pages = {}
    for html in glob.glob(os.path.join(dist, "**", "*.html"), recursive=True):
        rel = "/" + os.path.relpath(html, dist).replace("index.html", "").rstrip("/")
        if "/posts/" in rel: continue
        pages[rel or "/"] = page_css(dist, html)
    res[dist] = pages
    v = sorted(pages.values())
    print(f"{dist}: {len(v)} pages  median {statistics.median(v)/1024:.1f} KB  mean {statistics.mean(v)/1024:.1f}  max {max(v)/1024:.1f}  min {min(v)/1024:.1f}")
if "--pages" in sys.argv and len(res) == 2:
    a, b = res.values()
    for k in sorted(set(a) & set(b)): print(f"  {k:40s} {a[k]/1024:5.1f} {b[k]/1024:5.1f}")
