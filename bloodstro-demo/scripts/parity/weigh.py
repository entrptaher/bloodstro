#!/usr/bin/env python3
"""Requests and script weight per page, Bloodstro vs Astro, from two static builds (no browser).
usage: weigh.py <bloodstro dist> <astro dist-static>, e.g. weigh.py ~/.cache/bs-demo/demo/dist ~/.cache/bs-demo/astro/dist-static
Requests: the HTML, stylesheets, external scripts and their static imports, wasm modules in the islands manifest, Astro's
component/renderer modules, preloads. Script: inline scripts + those JS files + wasm, each brotli-compressed (brotli CLI)."""
import os, re, subprocess, sys, json
def br(b): return len(subprocess.run(["brotli","-c"],input=b,capture_output=True).stdout)
def js_deps(root, url, seen):
    if url in seen or not url.startswith("/"): return
    p = os.path.join(root, url.split("?")[0].split("#")[0].lstrip("/"))
    if not os.path.exists(p): return
    seen.add(url); t = open(p, "rb").read().decode("utf-8", "replace")
    d = os.path.dirname(url)
    for m in re.findall(r'(?:import|from)\s*\(?\s*["\'](\.{0,2}/[^"\']+\.(?:js|wasm))["\']', t):
        js_deps(root, os.path.normpath(os.path.join(d, m)) if m.startswith(".") else m, seen)
def page(root, rel):
    h = open(os.path.join(root, rel), "rb").read().decode()
    ext = set(re.findall(r'<script[^>]*\bsrc="([^"]+)"', h))
    seen = set()
    for u in ext: js_deps(root, u, seen)
    # Bloodstro islands: wasm modules listed in the page manifest
    m = re.search(r'<script type="application/json" id="bs-islands">(.*?)</script>', h, re.S)
    wasm = set(re.findall(r'"(/[^"]+\.wasm)[^"]*"', m.group(1))) if m else set()
    # Astro islands: component-url / renderer-url modules
    for u in re.findall(r'(?:component|renderer)-url="([^"]+)"', h): js_deps(root, u, seen)
    inline = sum(br(x.encode()) for x in re.findall(r'<script(?![^>]*\bsrc=)(?![^>]*application/json)[^>]*>(.*?)</script>', h, re.S) if x.strip())
    jsb = sum(br(open(os.path.join(root, u.lstrip("/")), "rb").read()) for u in seen)
    wb = sum(br(open(os.path.join(root, u.split("#")[0].lstrip("/")), "rb").read()) for u in wasm if os.path.exists(os.path.join(root, u.split("#")[0].lstrip("/"))))
    css = set(re.findall(r'<link[^>]*rel="stylesheet"[^>]*href="([^"]+)"', h)) | set(re.findall(r'<link[^>]*href="([^"]+)"[^>]*rel="stylesheet"', h))
    pre = set(re.findall(r'<link[^>]*rel="(?:preload|modulepreload)"[^>]*href="([^"]+)"', h))
    reqs = 1 + len(css) + len(seen) + len(wasm) + len(pre - seen)
    return reqs, inline + jsb + wb
B, A = sys.argv[1], sys.argv[2]
rows = []
for d, _, fs in os.walk(A):
    for f in fs:
        if f == "index.html" or f == "404.html":
            rel = os.path.relpath(os.path.join(d, f), A)
            if os.path.exists(os.path.join(B, rel)) and not rel.startswith(("posts/","compare/")):
                rows.append((rel, page(B, rel), page(A, rel)))
rows.sort()
tb = ta = 0; wins = 0
for rel, b, a in rows:
    tb += b[1]; ta += a[1]; wins += b[1] <= a[1]
    print("%-45s req %2d / %2d   script %6d / %6d B br %s" % (rel.replace("/index.html","") or "/", b[0], a[0], b[1], a[1], "" if b[1] <= a[1] else "  <-- more"))
print("pages %d, script total %d / %d B br, Bloodstro <= Astro on %d pages" % (len(rows), tb, ta, wins))
