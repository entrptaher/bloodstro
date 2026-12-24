"""Demo: `/live`, a live collection (content 7a9dac5): the loader runs per request (`?t=` changes the stock), entries are
validated, cache hints merged, a throwing loader and a missing entry come back as error values. Server builds of the demo
(`get_live_collection` / `get_live_entry`) and of the twin (`src/live.config.ts`, `getLiveCollection` / `getLiveEntry`)."""
import re
from lib import *
import _demo
from demo_cookies import SsrDemo, SsrTwin

DOC = "docs.astro.build/en/guides/content-collections/#live-content-collections"
QUERIES = ["", "?t=7", "?t=fail", "?id=a-neg", "?id=ab-pos"]


def suites():
    s = SsrDemo()
    tw = SsrTwin()
    su = Suite(s, "demo_live", "bloodstro-demo/ondemand/pages/live.bstro, content/src/live.blood")

    def need(fn):
        def run(site):
            if not tw.start():
                return False, "Astro server twin did not start: " + tail(tw.t.log)
            return fn(site)
        return run

    for q in QUERIES:
        def same(site, q=q):
            a, b = site.req("/live" + q), tw.get("/live" + q)
            ta, tb = _demo.main_text(a.text), _demo.main_text(b.text)
            return a.status == b.status == 200 and ta == tb, "ours=%r | astro=%r" % (ta[150:600], tb[150:600])
        su.t("/live%s: entries, cache tags, errors and the single entry equal" % (q or ""), DOC, "equal <main> text", need(same))

    def per_request(site):
        a1, a7 = _demo.main_text(site.req("/live").text), _demo.main_text(site.req("/live?t=7").text)
        return a1 != a7 and "A+ 3" in a1, "t=1 %r | t=7 %r" % (a1[200:320], a7[200:320])
    su.t("the loader runs on every request (no build-time snapshot)", DOC, "different stock for t=1 and t=7", need(per_request))

    orig = su.run
    def run():
        try:
            orig()
        finally:
            tw.stop()
    su.run = run
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
