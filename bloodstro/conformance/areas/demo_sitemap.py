"""Demo: sitemap index (content d02031f). The demo serves `sitemap-index.xml` and `sitemap-0.xml` from endpoints that list every
prerendered page (`site.routes.prerender_paths`) through `bloodstro.content.sitemap_files`; the twin uses the @astrojs/sitemap
integration with the same i18n locales. Both files must be byte-equal (the demo-only /docs pages are filtered out of the demo
sitemap, like @astrojs/sitemap `filter`), with en/fr alternates on /hello; a negative test proves an extra URL is caught."""
import os, re
from lib import *
import _demo

DOC = "docs.astro.build/en/guides/integrations-guide/sitemap/"


def compare(ours, want):
    """True when both sitemap files are the same bytes; the message points at the first difference."""
    i = next((i for i in range(min(len(ours), len(want))) if ours[i] != want[i]), min(len(ours), len(want)))
    return ours == want, "first difference at byte %d: ours %r | astro %r" % (i, ours[max(0, i - 80):i + 80], want[max(0, i - 80):i + 80])


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_sitemap", "bloodstro-demo/src/lib/posts.blood sitemap_parts, content/src/feeds.blood sitemap_files")

    def same(name):
        def fn(site):
            if not tw.build():
                return False, "twin did not build: " + tail(tw.log)
            p = os.path.join(tw.dist, name)
            want = open(p, "rb").read() if os.path.exists(p) else None
            r = site.get("/" + name)
            if want is None or r.status != 200:
                return False, "status %d, twin file %s" % (r.status, "missing" if want is None else "ok")
            return compare(r.body, want)
        return fn
    su.t("sitemap-index.xml byte-equal to @astrojs/sitemap", DOC, "identical bytes", same("sitemap-index.xml"))
    su.t("sitemap-0.xml byte-equal to @astrojs/sitemap (every page, sort order)", DOC, "identical bytes", same("sitemap-0.xml"))

    def negative(site):
        """The comparison must catch one extra page on one side (the review found 6 /docs URLs slipping through before)."""
        if not tw.build():
            return False, "twin did not build"
        want = open(os.path.join(tw.dist, "sitemap-0.xml"), "rb").read()
        extra = want.replace(b"<url><loc>https://fieldnotes.example/about</loc></url>",
                             b"<url><loc>https://fieldnotes.example/about</loc></url><url><loc>https://fieldnotes.example/docs</loc></url>", 1)
        ours = site.get("/sitemap-0.xml").body
        caught = extra != want and not compare(extra, want)[0] and not compare(ours, extra)[0]
        return caught, "injected /docs detected: %s" % caught
    su.t("negative: a /docs URL on one side only is a mismatch", DOC, "compare() reports it", negative)

    def alt(site):
        t = site.get("/sitemap-0.xml").text
        want = ['hreflang="en-US" href="https://fieldnotes.example/hello"', 'hreflang="fr-FR" href="https://fieldnotes.example/fr/hello"']
        return all(w in t for w in want), [w for w in want if w not in t]
    su.t("i18n alternates link /hello and /fr/hello", DOC + "#i18n", "en-US and fr-FR xhtml:link entries", alt)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
