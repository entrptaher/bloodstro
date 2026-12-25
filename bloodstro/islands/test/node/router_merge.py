#!/usr/bin/env python3
"""Checks a built site (dist dir) for the router + page loader merge (patches/platform-router-merge.py): a page with
islands links one `bs-page.<hash>.js` (guarded router + its loader, `__loader` names it) and no other router/loader file;
a page without islands links the guarded router only; every merged file parses as an ES module. No browser.
usage: router_merge.py <dist> [--min-island-pages N]"""
import glob, json, os, re, subprocess, sys, tempfile
d = sys.argv[1].rstrip("/")
want = int(sys.argv[sys.argv.index("--min-island-pages") + 1]) if "--min-island-pages" in sys.argv else 1
bad, island_pages = [], 0
for h in sorted(glob.glob(d + "/**/*.html", recursive=True)):
    s = open(h, errors="replace").read()
    mods = re.findall(r'<script type="module" src="(/[^"]*/(?:bs-page|bs-router|bloodstro-islands)\.[0-9a-f]+\.js)"', s)
    m = re.search(r'<script type="application/json" id="bs-islands">(.*?)</script>', s, re.S)
    if "bs-router" not in "".join(mods) and "bs-page" not in "".join(mods) and not m:
        continue  # a page without client router (a bare redirect, say)
    if m:
        island_pages += 1
        meta = json.loads(m.group(1))
        pages = [u for u in mods if "/bs-page." in u]
        if len(mods) != 1 or len(pages) != 1 or meta.get("__loader") != pages[0]:
            bad.append((h, "island page must link exactly its bs-page file", mods, meta.get("__loader")))
    elif len(mods) != 1:
        # the router file, or a bs-page file (router + the page's own small script, ZERO-GAPS 40): one request either way
        bad.append((h, "page without islands must link exactly one router file", mods))
for f in glob.glob(d + "/_bs/bs-page.*.js") + glob.glob(d + "/_bs/bs-router.*.js"):
    t = open(f).read()
    if not t.startswith("if(!globalThis.__bsRouter){globalThis.__bsRouter=1;"):
        bad.append((f, "router is not guarded"))
    with tempfile.NamedTemporaryFile(suffix=".mjs", mode="w") as tf:
        tf.write(t); tf.flush()
        if subprocess.run(["node", "--check", tf.name], capture_output=True).returncode:
            bad.append((f, "does not parse as a module"))
# every hashed script/wasm of _bs is referenced by some page (no orphan router, loader or island module in dist), and a
# custom directive manifest entry points at an existing file
alltext = "".join(open(f, errors="replace").read() for f in glob.glob(d + "/**/*", recursive=True) if os.path.isfile(f) and f.endswith((".html", ".js", ".css", ".json")))
for f in sorted(os.listdir(d + "/_bs")) if os.path.isdir(d + "/_bs") else []:
    if re.search(r"\.[0-9a-f]{10}\.(js|wasm)$", f) and f not in alltext:
        bad.append((f, "unreferenced file in dist/_bs"))
for h in glob.glob(d + "/**/*.html", recursive=True):
    m = re.search(r'<script type="application/json" id="bs-islands">(.*?)</script>', open(h, errors="replace").read(), re.S)
    for k, u in (json.loads(m.group(1)).items() if m else []):
        if not os.path.exists(d + u.split("#")[0]):
            bad.append((h, "manifest entry %s points at a missing file" % k, u))
if island_pages < want:
    bad.append(("", "only %d island pages found" % island_pages))
for b in bad: print("FAIL", *b)
print("router merge: %d island pages, %d failures" % (island_pages, len(bad)))
sys.exit(1 if bad else 0)
