"""Demo: `/hooks`, Markdown through three hooks (content 81e5772): a source hook (BLEED -> drop), an HTML hook (wrap tables whose
first column is Group) and a heading-id hook (`§ ` headings get `wound-<slug>`, numbered on repeat). The Astro twin does the same
with Sätteri mdast/hast plugins in astro.config.mjs (Astro 7's markdown.processor); they act only on these markers, which the
check proves on the two blog posts that have tables."""
import re
from lib import *
import _demo

DOC = "docs.astro.build/en/guides/markdown-content/#markdown-plugins + #heading-ids"


def prose(h):
    m = re.search(r'<div class="prose"[^>]*>(.*?)</div>\s*</main>', h, re.S)
    return canon(re.sub(r' data-(astro|bs)-cid-[a-z0-9]+(="")?', "", m.group(1))) if m else None


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_hooks", "bloodstro-demo/src/pages/hooks.bstro, content/src/markdown.blood render_markdown_hooked")

    def twin(p):
        return tw.page(p) if tw.build() else None

    def markup(site):
        a, b = prose(site.get("/hooks").text), prose(twin("/hooks") or "")
        ok = a is not None and a == b and 'class="bank-table"' in a and 'id="wound-wounds-1"' in a and "\U0001FA78" in a
        return ok, "ours=%r | astro=%r" % ((a or "")[:500], (b or "")[:500])
    su.t("hooked Markdown renders the same HTML (drop, wrapped Group table, custom ids)", DOC, "equal canonical markup", markup)

    def ids(site):
        ia = re.findall(r'<h[1-6] id="([^"]+)"', site.get("/hooks").text)
        ib = re.findall(r'<h[1-6] id="([^"]+)"', twin("/hooks") or "")
        return ia == ib == ["wound-wounds", "wound-wounds-1", "plain-heading"], "ours=%r astro=%r" % (ia, ib)
    su.t("heading ids: custom with repeat numbering, default otherwise", DOC, "wound-wounds, wound-wounds-1, plain-heading", ids)

    def untouched(site):
        bad = []
        for p in ("/blog/islands-explained", "/blog/measuring-page-weight"):
            for name, h in (("bloodstro", site.get(p).text), ("astro", twin(p) or "")):
                if ('class="bank-table"' in h) or 'id="wound-' in h or "<table" not in h:
                    bad.append((name, p))
        return not bad, "bad=%r" % bad
    su.t("the hooks leave other Markdown alone (blog posts with tables)", "plugins run on every file; their markers decide", "no wrap, no custom ids", untouched)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
