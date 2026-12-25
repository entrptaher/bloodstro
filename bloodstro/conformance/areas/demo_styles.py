"""Demo: `/styles` (scoped styles with `scoped_style_strategy: .Attribute`, Astro's default, and `<style define:vars>` per component
instance, compiler 6e5f753/ef9db0f) and `/styles/plain` (a `.html` page, cfd3ba5). Compared with the static Astro twin: the markup
of <main> with scope tokens normalized (attributes and define:vars style attributes included), the component's scoped CSS rules,
and the .html page served byte for byte as its source."""
import re
from lib import *
import _demo
from compiler_styles import norm_scope

DOC = "docs.astro.build/en/reference/configuration-reference/#scopedstylestrategy + docs.astro.build/en/reference/directives-reference/#definevars"
SRC = _demo.DEV + "/bloodstro-demo/src/pages/styles/plain.html"


def main_markup(h):
    m = re.search(r"<main[^>]*>(.*)</main>", h, re.S)
    return canon(norm_scope(m.group(1))) if m else None


def scoped_rules(site_get, html):
    css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
    for href in re.findall(r'<link[^>]*rel="stylesheet"[^>]*href="([^"]+)"', html) + re.findall(r'<link[^>]*href="([^"]+)"[^>]*rel="stylesheet"', html):
        css += site_get(href)
    # a stylesheet shared by a cluster of pages also holds the other pages' scoped rules (other component ids); only this page's
    # components count (Astro's per-page file has none of the others)
    cids = set(re.findall(r"data-(?:bs|astro)-cid-([0-9a-z]{8,10})", html))
    css = re.sub(r"\s+", "", css)
    rules = [(sel, body) for sel, body in re.findall(r"([^{}]*data-(?:bs|astro)-cid-[^{}]*)\{([^}]*)\}", css)
             if set(re.findall(r"data-(?:bs|astro)-cid-([0-9a-z]{8,10})", sel)) <= cids]
    rules = [(norm_scope(sel), body) for sel, body in rules]
    return sorted((sel, ";".join(sorted(d for d in body.split(";") if d))) for sel, body in rules)


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_styles", "cli/src/css.blood, codegen.blood scope_attr/define:vars, gen.blood .html pages")

    def twin(p):
        return tw.page(p) if tw.build() else None

    def markup(site):
        a, b = main_markup(site.get("/styles").text), main_markup(twin("/styles") or "")
        return a is not None and a == b and a.count('style="--c:') >= 12, "ours=%r | astro=%r" % ((a or "")[:400], (b or "")[:400])
    su.t("scoped markup and define:vars style attributes of <main> equal (attribute strategy)", DOC, "equal canonical markup", markup)

    def rules(site):
        import os
        b_html = twin("/styles") or ""
        ra = scoped_rules(lambda u: site.get(u).text, site.get("/styles").text)
        rb = scoped_rules(lambda u: open(os.path.join(tw.dist, u.lstrip("/"))).read() if os.path.exists(os.path.join(tw.dist, u.lstrip("/"))) else "", b_html)
        return len(ra) == 3 and ra == rb, "ours=%r | astro=%r" % (ra, rb)
    su.t("the component's scoped CSS rules equal", DOC, "3 rules, same selectors and declarations", rules)

    def plain(site):
        want = open(SRC, "rb").read()
        r = site.get("/styles/plain")
        theirs = open(tw.dist + "/styles/plain/index.html", "rb").read() if tw.build() else b""
        return r.body == want and theirs == want, "ours equal=%s (%d bytes, starts %r) astro equal=%s" % (r.body == want, len(r.body), r.body[:60], theirs == want)
    su.t(".html page served as written", "docs.astro.build/en/basics/astro-pages/#html-pages", "both byte for byte the source", plain,
         suspect="FRAMEWORK_BUGS #19: cli/src/gen.blood injects the router head before <!doctype> and minifies .html pages")
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
