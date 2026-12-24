"""Demo: `/data`, data collections (content 2ad067f): JSON glob (authors), YAML file() with reference() to authors (tags),
TOML file() (palette). Equal to the Astro twin's content layer (glob/file loaders, reference(), getEntry), entries by id."""
import re
from lib import *
import _demo

DOC = "docs.astro.build/en/guides/content-collections/#built-in-loaders + #defining-collection-references"


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_data", "bloodstro-demo/src/pages/data.bstro, content/src/data.blood, content/src/toml.blood")

    def page(site):
        r = site.get("/data")
        if not tw.build():
            return None, None, "Astro twin did not build: " + tail(tw.log)
        return r.text, tw.page("/data"), ""

    def text(site):
        a, b, err = page(site)
        if b is None:
            return False, err or "twin has no /data"
        ta, tb = _demo.main_text(a), _demo.main_text(b)
        return ta == tb and _demo.head_fields(a) == _demo.head_fields(b), "ours=%r | astro=%r" % (ta[:400], tb[:400])
    su.t("authors, tags with resolved authors and the TOML palette equal", DOC, "equal <main> text", text)

    def refs(site):
        a, b, err = page(site)
        if b is None:
            return False, err
        want = ["#Content by Mara Venn", "#CSS by Mara Venn", "#Performance by Oskar Thale"]
        ta = _demo.main_text(a)
        return all(w in ta for w in want), ta[:600]
    su.t("reference() resolves each tag's author", DOC, ", ".join(["#Content by Mara Venn", "#CSS by Mara Venn", "#Performance by Oskar Thale"]), refs)

    def swatches(site):
        a, b, err = page(site)
        if b is None:
            return False, err
        sa, sb = re.findall(r'<rect [^>]*fill="([^"]+)"', a), re.findall(r'<rect [^>]*fill="([^"]+)"', b)
        return sa == sb == ["#0a0a0a", "#f2f2f2", "#dc1f3a", "#ea3b52"], "ours=%r astro=%r" % (sa, sb)
    su.t("TOML tables become entries in id order with their values", DOC, "ground, ink, red, stamp colors", swatches)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
