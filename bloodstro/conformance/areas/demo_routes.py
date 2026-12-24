"""Demo: route priority page (`/routes/*`). Five files can answer overlapping URLs (`about`, `[slug]`, `docs/intro`,
`docs/[...rest]`)., `[...rest]` (next to `routes/index`, FRAMEWORK_BUGS #12 fixed in 636663b). The real demo and the real Astro twin are built; each URL must be answered by the same file
(the page says which one) with equal text and head fields, and an unmatched URL is a 404 on both."""
import os
from lib import *
import _demo

DOC = "docs.astro.build/en/guides/routing/#route-priority-order"
CASES = [
    ("/routes", "Route priority"),
    ("/routes/about", "routes/about (static)"),
    ("/routes/hello", "routes/[slug], slug = hello"),
    ("/routes/docs/intro", "routes/docs/intro (static)"),
    ("/routes/docs/guide/setup", "routes/docs/[...rest], rest = guide/setup"),
    ("/routes/docs/api", "routes/docs/[...rest], rest = api"),
    ("/routes/x/y", "routes/[...rest], rest = x/y"),
    ("/routes/x/y/z", "routes/[...rest], rest = x/y/z"),
]


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_routes", "bloodstro-demo/src/pages/routes, cli/src routing (15f03bc)")
    for path, marker in CASES:
        def fn(site, path=path, marker=marker):
            r = site.get(path)
            if not tw.build():
                return False, "Astro twin did not build: " + tail(tw.log)
            theirs = tw.page(path)
            if theirs is None:
                return False, "Astro twin has no " + path
            a, b = _demo.main_text(r.text), _demo.main_text(theirs)
            return (r.status == 200 and a == b and all(m in a for m in marker.split(", ")) and _demo.head_fields(r.text) == _demo.head_fields(theirs),
                    "status %d ours=%r | astro=%r" % (r.status, a[:200], b[:200]))
        su.t("%s is answered by the same file (%s)" % (path, marker), DOC, "equal text; marker %r" % marker, fn)

    def none(site):
        r = site.get("/routes/nope/a")
        if not tw.build():
            return False, "Astro twin did not build"
        return r.status == 404 and tw.page("/routes/nope/a") is None and "[...rest]" not in r.text, "status %d" % r.status
    su.t("an unlisted rest path is 404 on both (static output has no file)", DOC, "404 / no file", none)

    def order(site):
        r = site.get("/routes/about")
        return "routes/[slug]" not in _demo.main_text(r.text) and "[...rest]" not in _demo.main_text(r.text), _demo.main_text(r.text)[:120]
    su.t("static beats [slug] and [...rest]", DOC, "static marker only", order)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
