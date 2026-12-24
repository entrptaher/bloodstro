#!/usr/bin/env python3
"""Writes src/data/parity.json (and the Astro twin's copy) from the demo check results, for the "Parity with Astro" section of
the home page. Nothing here is a measured number: check results come from conformance/areas/demo_*.py runs (one JSON per area,
written by scripts/parity/conf.sh), pixel differences from scripts/parity/shot.sh (Bloodstro and Astro screenshots of the same
page, PIL difference with 5% tolerance). usage: parity.py [results_dir]   (default ~/.cache/bs-demo/results)"""
import json, os, sys, time

RES = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.cache/bs-demo/results")
HERE = os.path.dirname(os.path.abspath(__file__))
OUTS = [os.path.join(HERE, "..", "src", "data", "parity.json"), os.path.join(HERE, "..", "..", "astro-compare", "src", "data", "parity.json")]

# page registry: (title, link, feature, check area, screenshot names). The numbers come from the result files.
PAGES = [
    ("View transitions", "/transitions", "transition:name, animate, persist, client router", "demo_transitions", ["transitions", "transitions-detail"]),
    ("Client directives", "/directives", "load, idle, visible with options, custom directive, client:only", "demo_directives", ["directives"]),
    ("Route priority", "/routes", "static before [slug] before [...rest]", "demo_routes", ["routes", "routes-rest"]),
    ("Pagination", "/paginate", "Astro-shaped paginate()", "demo_paginate", ["paginate"]),
    ("i18n", "/hello", "locale URLs, switcher, fallback", "demo_i18n", ["i18n-en", "i18n-fr"]),
    ("Scripts", "/scripts", "bundled TypeScript module, raw glob", "demo_scripts", ["scripts"]),
    ("Data collections", "/data", "JSON, YAML with reference(), TOML", "demo_data", ["data"]),
    ("Styles", "/styles", "attribute-scoped styles, define:vars, a .html page", "demo_styles", ["styles", "styles-plain"]),
    ("Markdown hooks", "/hooks", "source, HTML and heading-id hooks", "demo_hooks", ["hooks"]),
    ("Fonts", "/fonts", "local font through the Fonts API, preload", "demo_fonts", ["fonts"]),
    ("Slots", "/slots", "function slots with arguments, slots.render", "demo_slots", ["slots"]),
    ("Gallery", "/gallery", "<Picture>, Markdown images", "demo_gallery", ["gallery", "gallery-notes"]),
    ("Sitemap index", "/sitemap-index.xml", "sitemap-index.xml and sitemap-0.xml with i18n alternates", "demo_sitemap", []),
    ("Docs theme", "/docs", "Starlight-like: sidebar, TOC, asides, tabs, search (no twin)", "demo_docs", []),
    ("Server build from any cwd", "/", "server output serves the same pages from another directory", "demo_cwd", []),
    ("Env footer", "/", "typed PUBLIC_EDITION field in every footer", "demo_env", ["home"]),
    ("Cookies and CSP", "/cookies", "on demand: cookies, hashed Content-Security-Policy", "demo_cookies", ["cookies"]),
    ("Server island", "/island", "on demand: server:defer with a fallback", "demo_island", ["island"]),
    ("Session", "/session", "on demand: server-side session", "demo_session", ["session"]),
    ("Live collection", "/live", "on demand: loader per request, errors as values", "demo_live", ["live"]),
    ("Route cache", "/cache", "on demand: maxAge, swr, X-Astro-Cache", "demo_cache", ["cache"]),
]


def load(name):
    p = os.path.join(RES, name + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


rows, heads = [], set()
for title, link, feature, area, shots in PAGES:
    r = load(area)
    passed = sum(1 for x in r["results"] if x["ok"]) if r else 0
    total = len(r["results"]) if r else 0
    if r:
        heads.add(r.get("head", "?"))
    diffs = [load("shot-" + n) for n in shots]
    diffs = [d for d in diffs if d]
    # the largest difference of the page's screenshot pairs, in tenths of a percent (integer for the template)
    pd = max((round(1000.0 * d["ae"] / d["total"]) for d in diffs), default=-1)
    rows.append(dict(title=title, link=link, feature=feature, check=area, passed=passed, total=total, failing=[x["name"] for x in (r or {"results": []})["results"] if not x["ok"]],
                     diff_permille=pd, diff=("%.1f%%" % (pd / 10.0)) if pd >= 0 else "n/a", ok=bool(r) and passed == total))
out = dict(generated=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), framework=",".join(sorted(heads)),
           passed=sum(r["passed"] for r in rows), total=sum(r["total"] for r in rows), pages=rows)
for p in OUTS:
    with open(p, "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")
print("%d/%d checks over %d pages -> %s" % (out["passed"], out["total"], len(rows), ", ".join(OUTS)))
