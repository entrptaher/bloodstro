#!/usr/bin/env python3
"""Page weight of a static site dir: HTML plus the same-origin css, js and wasm it links, as raw / gzip -9 /
brotli -q11 of the decoded bytes (what bench/weight.mjs measures in the browser, without the browser).
usage: weight.py DIST [route ...]   (default routes: / /about /blog /blog/why-static-first /search /404)"""
import gzip, pathlib, re, subprocess, sys
root = pathlib.Path(sys.argv[1])
routes = sys.argv[2:] or ["/", "/about", "/blog", "/blog/why-static-first", "/search"]
def br(b): return len(subprocess.run(["brotli", "-c", "-q", "11"], input=b, capture_output=True).stdout)
def sizes(b): return len(b), len(gzip.compress(b, 9)), br(b)
def page(route):
    p = root / route.strip("/") / "index.html"
    h = p.read_bytes()
    parts = {"html": h}
    for u in re.findall(rb'(?:href|src)="(/[^"#?]+\.(?:css|js|mjs))"', h):
        parts[u.decode()] = (root / u.decode().lstrip("/")).read_bytes()
    for u in re.findall(rb'"(/[^"]+\.wasm)"', h):  # manifest of islands
        parts[u.decode()] = (root / u.decode().lstrip("/")).read_bytes()
    return parts
if __name__ == "__main__":
    print(f"{'route':26} {'raw':>7} {'gzip':>7} {'brotli':>7}   parts (raw/br)")
    for r in routes:
        parts = page(r)
        tot = sizes(b"".join(parts.values()))  # placeholder, replaced by sums below
        t = [sum(sizes(v)[i] for v in parts.values()) for i in range(3)]
        d = "  ".join(f"{k.rsplit('/', 1)[-1][:14]} {sizes(v)[0]}/{sizes(v)[2]}" for k, v in parts.items())
        print(f"{r:26} {t[0]:7} {t[1]:7} {t[2]:7}   {d}")
