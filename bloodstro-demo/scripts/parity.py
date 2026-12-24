#!/usr/bin/env python3
"""Writes src/data/parity.json (and the Astro twin's copy) from the demo check results, for the "Parity with Astro" section of
the home page. Nothing here is a measured number: check results come from conformance/areas/demo_*.py runs (one JSON per area,
written by scripts/parity/conf.sh), pixel differences from scripts/parity/fullshot.py (full-page screenshots of the Bloodstro page
and its Astro twin at 1280 px and at 390 px wide, PIL difference with 5% tolerance; a height difference counts as differing pixels).

A row is green (`ok`) only when every check of its area passes AND, for rows with a twin, every measured pixel difference is at
most BOUND_PERMILLE. Rows without a twin are green on their checks alone and say so.
usage: parity.py [results_dir] [--write]   (repo files only from the default workspace or with --write)"""
import json, os, sys, time

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
WS = os.path.expanduser(os.environ.get("BS_DEMO_WS", "~/.cache/bs-demo"))
RES = ARGS[0] if ARGS else os.path.join(WS, "results")
HERE = os.path.dirname(os.path.abspath(__file__))
# the repo's parity.json files are written only from the default workspace or with --write; another agent's run writes
# $BS_DEMO_WS/parity.json and leaves the committed tables alone
REPO = "--write" in sys.argv or "BS_DEMO_WS" not in os.environ or os.path.realpath(WS) == os.path.realpath(os.path.expanduser("~/.cache/bs-demo"))
OUTS = ([os.path.join(HERE, "..", "src", "data", "parity.json"), os.path.join(HERE, "..", "..", "astro-compare", "src", "data", "parity.json")]
        if REPO else [os.path.join(WS, "parity.json")])
# documented bound: at most 0.5% of the pixels of a page may differ (font rasterization and animation frames stay well below)
BOUND_PERMILLE = 5
# screenshots are taken only in the final visual phase (BS_VISUAL=1); before it a row's color follows its checks and the
# diff columns say "deferred"
VISUAL = os.environ.get("BS_VISUAL") == "1"

# page registry: (title, link, feature, check area, screenshot names, twin, server_only, note). Numbers come from result files.
P = []
def page(title, link, feature, area, shots, twin=True, server_only=False, note="", parity=True, visual_only=False):
    P.append(dict(title=title, link=link, feature=feature, check=area, shots=shots, twin=twin, server_only=server_only, note=note, parity=parity,
                  visual_only=visual_only))

page("View transitions", "/transitions", "transition:name, animate, persist, client router", "demo_transitions", ["transitions", "transitions-detail"])
page("Client directives", "/directives", "load, idle, visible with options, custom directive, client:only", "demo_directives", ["directives"],
     note="twin: Astro's real client:* directives on a Preact counter (astro-compare/directives-twin)")
page("Route priority", "/routes", "static before [slug] before [...rest]", "demo_routes", ["routes", "routes-rest"])
page("Pagination", "/paginate", "Astro-shaped paginate()", "demo_paginate", ["paginate"])
page("i18n", "/hello", "locale URLs, switcher, fallback", "demo_i18n", ["i18n-en", "i18n-fr"])
page("Scripts", "/scripts", "bundled TypeScript module, raw glob", "demo_scripts", ["scripts"])
page("Data collections", "/data", "JSON, YAML with reference(), TOML", "demo_data", ["data"])
page("Markdown hooks", "/hooks", "source, HTML and heading-id hooks", "demo_hooks", ["hooks"])
page("Fonts", "/fonts", "local font through the Fonts API, preload", "demo_fonts", ["fonts"])
page("Slots", "/slots", "function slots with arguments, slots.render", "demo_slots", ["slots"])
page("Styles", "/styles", "attribute-scoped styles, define:vars, a .html page", "demo_styles", ["styles", "styles-plain"])
page("Gallery", "/gallery", "<Picture>, Markdown images, get_image()", "demo_gallery", ["gallery", "gallery-notes"])
page("Sitemap index", "/sitemap-index.xml", "sitemap-index.xml and sitemap-0.xml with i18n alternates", "demo_sitemap", [])
page("Env footer", "/", "typed PUBLIC_EDITION field in every footer", "demo_env", [])
page("Back/Forward", "/about", "islands and the router after history navigation", "demo_history", [], visual_only=True)
page("Theme after navigation", "/about", "data-theme kept across client-router swaps", "demo_theme", [])
page("HTML audits", "/", "Lighthouse's HTML-only audits on every page (no browser)", "demo_audit", [])
page("Lighthouse", "/", "100 in all four categories, mobile and desktop, every page", "demo_lighthouse", [], visual_only=True)
page("React and Tailwind", "", "client:only=\"react\" counter via esbuild; Tailwind CSS 4 via the tailwindcss binary", "demo_frameworks", [],
     note="separate build (bloodstro-demo/frameworks: needs node_modules and the tailwindcss binary); twin: astro-compare/frameworks-twin")
page("Docs theme", "/docs", "Starlight-like: sidebar, TOC, asides, tabs, search", "demo_docs", ["docs", "docs-guide"],
     note="twin: astro-compare docs collection (MDX, <Aside>/<Tabs> components), same 6 pages and /docs/search.json; checked against Starlight's documented behavior; code blocks use the default Shiki theme in the twin, css-variables in the demo")
page("Cookies and CSP", "/cookies", "cookies, hashed Content-Security-Policy", "demo_cookies", ["cookies"], server_only=True)
page("Server island", "/island", "server:defer with a fallback", "demo_island", ["island"], server_only=True)
page("Session", "/session", "server-side session", "demo_session", ["session"], server_only=True)
page("Live collection", "/live", "loader per request, errors as values", "demo_live", ["live"], server_only=True)
page("Middleware", "/middleware", "timer, request id and auth gate chained with sequence", "demo_middleware", ["middleware"], server_only=True)
page("Actions", "/contact", "form action: validation, progressive enhancement", "demo_actions", ["contact"], server_only=True)
page("Guestbook", "/guestbook", "SQLite database: seed, insert from a form", "demo_guestbook", [], twin=False, server_only=True,
     note="no Astro 7 twin: Astro 7 removed @astrojs/db")
page("Route cache", "/cache", "maxAge, swr, X-Astro-Cache", "demo_cache", ["cache"], server_only=True)
page("Server build from any cwd", "/", "server output serves the same pages from another directory", "demo_cwd", [], twin=False,
     note="compares the server build with itself")


def load(name):
    p = os.path.join(RES, name + ".json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    d["skipped"] = sum(1 for x in d["results"] if x.get("skip"))
    d["results"] = [x for x in d["results"] if not x.get("skip")]   # a skipped check is neither a pass nor a fail
    return d


def pm(d):
    """Differing pixels in per mille (exact; the bound is compared on this value, not on the rounded text)."""
    return 1000.0 * d["ae"] / d["total"] if d else -1


def pct(v):
    return ("%.2f%%" % (v / 10.0)) if v >= 0 else "n/a"


rows, heads = [], set()
for p in P:
    r = load(p["check"])
    if not VISUAL and (p["visual_only"] or (r is not None and not r["results"])):
        continue   # every check of this row needs a browser: the row appears in the visual phase
    passed = sum(1 for x in r["results"] if x["ok"]) if r else 0
    total = len(r["results"]) if r else 0
    if r:
        heads.add(r.get("head", "?"))
    full = [pm(load("shot-%s-full" % n)) for n in p["shots"]] if VISUAL else []
    mob = [pm(load("shot-%s-390" % n)) for n in p["shots"]] if VISUAL else []
    dfull, dmob = max(full, default=-1), max(mob, default=-1)
    measured = [d for d in full + mob if d >= 0]
    within = all(d <= BOUND_PERMILLE for d in measured) and (len(measured) == 2 * len(p["shots"]))
    checks_ok = bool(r) and passed == total and total > 0
    ok = checks_ok and (within if p["twin"] and p["shots"] and VISUAL else True) and p["parity"]
    reason = "" if ok else ("checks fail" if not checks_ok else "not parity" if not p["parity"]
                            else "pixel diff above %.1f%%" % (BOUND_PERMILLE / 10.0) if measured else "not measured")
    if checks_ok and not within and measured and p["twin"]:
        reason = "pixel diff above %.1f%%" % (BOUND_PERMILLE / 10.0)
    failing = [x["name"] for x in (r or {"results": []})["results"] if not x["ok"]]
    if failing:
        reason += ": " + "; ".join(failing)   # the row's tooltip on the home page names the failing checks
    rows.append(dict(title=p["title"], link=p["link"], feature=p["feature"], check=p["check"], passed=passed, total=total,
                     diff=pct(dfull) if VISUAL else "deferred", diff_mobile=pct(dmob) if VISUAL else "deferred",
                     twin=p["twin"], server_only=p["server_only"], note=p["note"], ok=ok, why=reason))
out = dict(generated=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), framework=",".join(sorted(heads)), bound="%.1f%%" % (BOUND_PERMILLE / 10.0),
           passed=sum(r["passed"] for r in rows), total=sum(r["total"] for r in rows), green=sum(1 for r in rows if r["ok"]), pages=rows)
for path in OUTS:
    with open(path, "w") as f:
        # compact: the pages embed this file at build time (import_raw), so its bytes are generated code (SCORE #12)
        json.dump(out, f, separators=(",", ":"), ensure_ascii=False)
        f.write("\n")
print("%d/%d checks, %d/%d rows green -> %s" % (out["passed"], out["total"], out["green"], len(rows), ", ".join(OUTS)))
# areas with a result file that no row shows: their checks are not in the totals above (they are in run-all.sh's total)
shown = {p["check"] for p in P}
extra = sorted(f[:-5] for f in os.listdir(RES) if f.startswith("demo_") and f.endswith(".json") and f[:-5] not in shown)
if extra:
    print("  not in the table (own checks, counted by run-all.sh): " + ", ".join(
        "%s %d/%d" % (a, sum(1 for x in load(a)["results"] if x["ok"]), len(load(a)["results"])) for a in extra))
for r in rows:
    if not r["ok"]:
        print("  red: %-26s %s (%d/%d, full %s, 390px %s)" % (r["title"], r["why"][:120], r["passed"], r["total"], r["diff"], r["diff_mobile"]))
