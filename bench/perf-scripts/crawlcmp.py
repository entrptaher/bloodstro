#!/usr/bin/env python3
"""crawlcmp.py PORT_A PORT_B [OUTDIR]: crawl every same-site page link from / on server A (GET, html only), fetch each from A and B,
compare bodies byte for byte (X-Request-Id style per-request values are not in bodies). Prints a summary and writes differing
pairs to OUTDIR (default ~/.cache/bs-perf/crawldiff)."""
import re, sys, os, urllib.request, urllib.parse, hashlib
A, B = sys.argv[1], sys.argv[2]
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.expanduser('~/.cache/bs-perf/crawldiff')
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(port, p):
    try:
        r = op.open(f'http://127.0.0.1:{port}{p}', timeout=10)
        return r.status, r.headers.get('content-type', ''), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get('content-type', ''), e.read()
    except Exception as e:
        return 0, '', str(e).encode()
seen, todo, pages = set(), ['/'], []
extra = ['/404-nope', '/rss.xml', '/api/posts.json', '/sitemap-index.xml']
todo += extra
while todo and len(seen) < 400:
    p = todo.pop(0)
    if p in seen: continue
    seen.add(p)
    st, ct, body = get(A, p)
    pages.append(p)
    if 'html' in ct:
        for h in re.findall(rb'href="(/[^"#?]*)', body):
            h = h.decode()
            if h.startswith('/_bs/') or re.search(r'\.(css|js|woff2?|png|jpe?g|svg|ico|webp|avif|wasm)$', h): continue
            if h not in seen: todo.append(h)
os.makedirs(OUT, exist_ok=True)
same = diff = 0
for p in pages:
    a = get(A, p); b = get(B, p)
    if a[0] == b[0] and a[2] == b[2]:
        same += 1
    else:
        diff += 1
        n = re.sub(r'[^a-z0-9]+', '_', p.lower()).strip('_') or 'root'
        open(f'{OUT}/{n}.A', 'wb').write(a[2]); open(f'{OUT}/{n}.B', 'wb').write(b[2])
        print(f'DIFF {p}: status {a[0]}/{b[0]} bytes {len(a[2])}/{len(b[2])}')
print(f'{len(pages)} urls: {same} identical, {diff} differ')
