"""Demo: `/paginate/[...page]` built with Astro-shaped paginate() (rt 6f45fdc) next to Astro's own `paginate()` in
getStaticPaths. Same pages exist (bare first page, /2, /3, /4), each with equal list, page counts, prev/next links and url.*."""
import re
from lib import *
import _demo

DOC = "docs.astro.build/en/guides/routing/#pagination"


def links(h):
    m = re.search(r'<nav aria-label="Pagination">(.*?)</nav>', h, re.S)
    return re.findall(r'rel="(prev|next)" href="([^"]+)"', m.group(1)) if m else None


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_paginate", "bloodstro-demo/src/pages/paginate/[...page].bstro, rt/src/paginate.blood")

    def pages(site):
        if not tw.build():
            return False, "Astro twin did not build: " + tail(tw.log)
        ours = sorted(p for p in ["/paginate", "/paginate/1", "/paginate/2", "/paginate/3", "/paginate/4", "/paginate/5"] if site.get(p).status == 200)
        theirs = sorted(p for p in ["/paginate", "/paginate/1", "/paginate/2", "/paginate/3", "/paginate/4", "/paginate/5"] if tw.page(p) is not None)
        return ours == theirs and ours == ["/paginate", "/paginate/2", "/paginate/3", "/paginate/4"], "ours=%r astro=%r" % (ours, theirs)
    su.t("the same set of pages is generated (first page at the bare route)", DOC + " ([...page]: no /1)", "/paginate, /2, /3, /4 on both", pages)

    for path in ["/paginate", "/paginate/2", "/paginate/4"]:
        def same(site, path=path):
            r = site.get(path)
            if not tw.build():
                return False, "Astro twin did not build"
            theirs = tw.page(path)
            if theirs is None:
                return False, "twin has no " + path
            a, b = _demo.main_text(r.text), _demo.main_text(theirs)
            return (a == b and links(r.text) == links(theirs) and _demo.head_fields(r.text)[:2] == _demo.head_fields(theirs)[:2],
                    "links ours=%r astro=%r | ours=%r | astro=%r" % (links(r.text), links(theirs), a[:250], b[:250]))
        su.t(path + ": list, counts, url.* and prev/next equal", DOC, "equal <main> text and pagination links", same)
    def canonical(site):
        r = site.get("/paginate")
        want = _demo.head_fields(tw.page("/paginate") or "")[2] if tw.build() else "?"
        got = _demo.head_fields(r.text)[2]
        return got == want, "ours=%r astro=%r (ctx.path of the bare [...page] route)" % (got, want)
    su.t("bare first page: canonical URL (ctx.path) has no trailing slash", DOC + "; trailingSlash: never", "https://fieldnotes.example/paginate",
         canonical, suspect="FRAMEWORK_BUGS #13: rest param empty -> ctx.path ends in '/' (cli prerender / rt ctx.path)")
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
