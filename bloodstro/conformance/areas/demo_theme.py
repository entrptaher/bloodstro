"""Demo: the stored theme survives a client-router swap (review item). With localStorage theme=light, /about loads light and
after a soft navigation to /blog <html data-theme> is still light, on both twins (Astro: re-apply on astro:after-swap,
Bloodstro: bs:after-swap)."""
import json
from lib import *
import _demo
from demo_history import probe

DOC = "docs.astro.build/en/guides/view-transitions/#astroafter-swap"


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_theme", "bloodstro-demo/src/layouts/Base.bstro theme script, astro-compare/src/layouts/Base.astro")
    cache = {}

    def theme(site):
        v = probe(site, tw, cache)
        good = lambda x: x.get("theme_load") == "light" and x.get("theme_after_swap") == "light"
        return all(good(x) for x in v.values()), json.dumps({k: [x.get("theme_load"), x.get("theme_after_swap"), x.get("fail")] for k, x in v.items()})
    su.t("data-theme equals the stored theme after a client-router navigation", DOC, "light, light on both", theme)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
