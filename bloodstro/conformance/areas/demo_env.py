"""Demo: env-driven footer. Both sites declare `PUBLIC_EDITION` as a typed public client field (rt a3cf28e `env_schema`; Astro
`env.schema` + `astro:env/client`) with a default and a 40-character limit; the demo checks build both with
PUBLIC_EDITION set in the build environment (_demo.EDITION). Every page's footer must show it, equal to the twin."""
import os, re
from lib import *
import _demo

DOC = "docs.astro.build/en/guides/environment-variables/#type-safe-environment-variables"


def footer(h):
    m = re.search(r"<footer[^>]*>(.*?)</footer>", h, re.S)
    return re.sub(r"\s+", " ", re.sub(r" data-(astro|bs)-cid-[a-z0-9]+", "", m.group(1))).strip() if m else None


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_env", "bloodstro-demo/src/components/Footer.bstro, rt/src/x_env.blood, cli build env freeze")

    def footers(site):
        if not tw.build():
            return False, "twin did not build: " + tail(tw.log)
        sm = open(os.path.join(tw.dist, "sitemap-0.xml")).read()
        pages = sorted(set(re.sub(r"^https://fieldnotes\.example", "", u) or "/" for u in re.findall(r"<loc>([^<]+)</loc>", sm)))
        bad, skipped = [], []
        for p in pages:
            a, b = footer(site.get(p).text), footer(tw.page(p) or "")
            if a is None and b is None:
                skipped.append(p)   # a page without the site layout on both sides (the .html page)
                continue
            if a != b or not a or _demo.EDITION not in a:
                bad.append((p, a, b))
        return len(pages) - len(skipped) > 40 and len(skipped) <= 1 and not bad, "%d sitemap pages, without layout on both: %r, bad=%r" % (len(pages), skipped, bad[:2])
    su.t("every footer of every sitemap page shows PUBLIC_EDITION from the build environment, equal to Astro", DOC, "'%s' on every page" % _demo.EDITION, footers)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
