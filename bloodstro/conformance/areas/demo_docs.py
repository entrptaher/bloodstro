"""Demo: a Starlight-like docs theme under /docs (round 5): a `docs` collection with sidebar groups, "On this page" headings,
prev/next links, asides (`:::note|tip|caution|danger`, Starlight's aside markup: aside[aria-label] > title + content), tabs
(`::::tabs` / `:::tab[Label]`, Starlight's <Tabs> roles), and search over an index written at build time (/docs/search.json).
Starlight itself is not installed in the twin (it would change the shared node_modules other agents' checks use), so the
expectations are Starlight's documented behavior; the search and tabs run in Chromium. The Astro twin (astro-compare) builds the
same six pages and /docs/search.json from a `docs` content collection (MDX with <Aside> and <Tabs> components); the last two checks
compare its output with ours."""
import json, os, re, subprocess
from lib import *
import _demo

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "starlight.astro.build/guides/authoring-content/ + /components/tabs/ + /guides/site-search/"
PAGES = ["/docs", "/docs/start/introduction", "/docs/start/installation", "/docs/guides/routing", "/docs/guides/islands", "/docs/reference/configuration"]


def suites():
    s = _demo.DemoSite()
    su = Suite(s, "demo_docs", "bloodstro-demo/src/lib/docs.blood, layouts/Docs.bstro, pages/docs")

    def index(site):
        r = site.get("/docs/search.json")
        try:
            idx = json.loads(r.text)
        except Exception as e:  # noqa
            return False, "not JSON: %r %r" % (e, r.text[:200])
        urls = [p["url"] for p in idx]
        heads = {(p["url"], h["id"], h["text"]) for p in idx for h in p["headings"]}
        ok = sorted(urls) == sorted(PAGES) and ("/docs/guides/routing", "route-priority", "Route priority") in heads and r.h("content-type").startswith("application/json")
        return ok, "urls=%r, %d headings, type %s" % (urls, len(heads), r.h("content-type"))
    su.t("the build writes a search index with every page and its h2/h3 headings", DOC, "6 pages; routing#route-priority present", index)

    def sidebar(site):
        h = site.get("/docs/guides/routing").text
        nav = re.search(r'<nav[^>]*class="docs-side"[^>]*>(.*?)</nav>', h, re.S).group(1)
        groups = re.findall(r"<summary>([^<]+)</summary>", nav)
        links = re.findall(r'<a href="([^"]+)"( aria-current="page")?>', nav)
        cur = [l[0] for l in links if l[1]]
        return groups == ["Start here", "Guides", "Reference"] and len(links) == 5 and cur == ["/docs/guides/routing"], "groups %r links %r current %r" % (groups, links, cur)
    su.t("sidebar: groups in order, every page once, the current page marked", DOC, "3 groups, 5 links, aria-current on routing", sidebar)

    def toc(site):
        bad = []
        for p in PAGES:
            h = site.get(p).text
            m = re.search(r'<aside\b[^>]*\baria-label="On this page"[^>]*>(.*?)</aside>', h, re.S)
            targets = re.findall(r'href="#([^"]+)"', m.group(1)) if m else []
            missing = [t for t in targets if ('id="%s"' % t) not in h]
            if not targets or targets[0] != "_top" or missing:
                bad.append((p, targets, missing))
        return not bad, repr(bad[:3])
    su.t("On this page: Overview first, then every h2/h3, each link has its target", DOC, "no missing ids", toc)

    def asides(site):
        got = []
        for p in PAGES:
            got += re.findall(r'<aside aria-label="([^"]+)" class="bs-aside bs-aside--(\w+)"><p class="bs-aside__title" aria-hidden="true">([^<]+)</p><div class="bs-aside__content">(.*?)</div></aside>', site.get(p).text, re.S)
        kinds = sorted(k for _, k, _, _ in got)
        md_inside = any("<code>" in body for _, k, _, body in got if k == "caution")
        custom = ("Ship less", "tip", "Ship less") in [(a, k, t) for a, k, t, _ in got]
        return kinds == ["caution", "danger", "note", "tip"] and md_inside and custom, "got %r" % [(a, k, t) for a, k, t, _ in got]
    su.t("asides: four kinds, default and custom titles, Markdown inside", DOC + "#asides", "note, tip[Ship less], caution with code, danger", asides)

    def pager(site):
        chain = []
        for p in PAGES:
            h = site.get(p).text
            nxt = re.search(r'<a rel="next" href="([^"]+)"', h)
            chain.append(nxt.group(1) if nxt else None)
        return chain == PAGES[1:] + [None], "next links %r" % chain
    su.t("next links walk the sidebar order", DOC, "docs -> introduction -> ... -> configuration -> none", pager)

    tw = _demo.AstroTwin()

    def twin_index(site):
        if not tw.build():
            return False, "twin build failed: " + tw.log[-300:]
        a = open(os.path.join(tw.dist, "docs", "search.json")).read()
        return json.loads(a) == json.loads(site.get("/docs/search.json").text), "twin %d bytes, ours %d bytes" % (len(a), len(site.get("/docs/search.json").text))
    su.t("the Astro twin's /docs/search.json has the same records as ours", "same content collection, same URLs", "equal JSON", twin_index)

    def shell(h):
        m = re.search(r'<div class="docs">.*?</footer>', h, re.S)
        if not m:
            return None
        # code blocks differ by design: the demo's docs loader uses the css-variables Shiki theme, the twin the site-wide github-dark
        t = re.sub(r"<pre\b.*?</pre>", "<pre/>", m.group(0), flags=re.S)
        return canon(re.sub(r' data-(astro|bs)-cid-[a-z0-9]+(="")?', "", t))

    def twin_pages(site):
        if not tw.build():
            return False, "twin build failed: " + tw.log[-300:]
        bad = []
        for p in PAGES:
            a, b = shell(site.get(p).text), shell(tw.page(p) or "")
            if a is None or a != b:
                bad.append((p, (a or "")[:200], (b or "")[:200]))
        return not bad, "differing pages: %r" % bad[:2]
    su.t("the Astro twin renders the same six pages (sidebar, content, asides, tabs, pager, On this page) as ours, code blocks aside", "same markup", "6 equal pages", twin_pages)

    def browser(site):
        r = subprocess.run([PY, os.path.join(HERE, "_demo_docs_browser.py"), site.url], capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            return False, (r.stderr or r.stdout)[-400:]
        v = json.loads(r.stdout.strip().splitlines()[-1])
        ok = (v["hits"] and v["hits"][0][0] == "/docs/guides/routing#route-priority" and v["landed"] == "/docs/guides/routing#route-priority"
              and v["target_exists"] and v["none"].strip() == "No results" and v["tabs_initial"] == [True, False]
              and v["tabs_after_click"] == [False, True] and v["selected_after_click"] == ["false", "true"]
              and v["tabs_after_key"] == [True, False] and v["focus"] == "Static" and not v["errors"])
        return ok, json.dumps(v)
    _demo.browser_t(su, "Chromium: the search box finds a heading and goes there; tabs switch by click and arrow key", DOC,
         "routing#route-priority first, No results for nonsense, tabs [T,F] -> [F,T] -> [T,F]", browser)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
