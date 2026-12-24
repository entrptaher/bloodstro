"""Demo: the stored theme survives a client-router swap (review item). With localStorage theme=light, /about loads light and
after a soft navigation to /blog <html data-theme> is still light, on both twins (Astro: re-apply on astro:after-swap,
Bloodstro: bs:after-swap)."""
import json, re
from lib import *
import _demo
from demo_history import probe

DOC = "docs.astro.build/en/guides/view-transitions/#astroafter-swap"


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_theme", "bloodstro-demo/src/layouts/Base.bstro theme script, astro-compare/src/layouts/Base.astro")
    cache = {}

    def markup(site):
        """Without a browser: each page's inline theme script applies the stored theme and re-applies it on its router's
        after-swap event (bs:after-swap / astro:after-swap), once."""
        if not tw.build():
            return False, "twin did not build: " + tail(tw.log)
        bad = []
        for path in ("/", "/about", "/blog"):
            for name, h, ev in (("bloodstro", site.get(path).text, "bs:after-swap"), ("astro", tw.page(path) or "", "astro:after-swap")):
                m = [x for x in re.findall(r"<script[^>]*>(.*?)</script>", h, re.S) if "localStorage.getItem('theme')" in x]
                if len(m) != 1 or ("addEventListener('%s'" % ev) not in m[0] or "__themeSwap" not in m[0]:
                    bad.append((name, path, len(m)))
        return not bad, "bad=%r" % bad
    su.t("the theme script re-applies the stored theme after every router swap (markup, both twins)", DOC, "listener in the one theme script", markup)

    def theme(site):
        v = probe(site, tw, cache)
        good = lambda x: x.get("theme_load") == "light" and x.get("theme_after_swap") == "light"
        return all(good(x) for x in v.values()), json.dumps({k: [x.get("theme_load"), x.get("theme_after_swap"), x.get("fail")] for k, x in v.items()})
    _demo.browser_t(su, "data-theme equals the stored theme after a client-router navigation", DOC, "light, light on both", theme)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
