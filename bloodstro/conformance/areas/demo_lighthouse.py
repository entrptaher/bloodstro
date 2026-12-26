"""Demo: Lighthouse 100/100/100/100 on every page of both twins, mobile and desktop (bench/SCOREBOARD.md row 16). Visual phase only
(BS_VISUAL=1): bloodstro-demo/scripts/parity/lh-all.mjs (Lighthouse from bench/node_modules, one headless Chrome) over every
page of the twin's static sitemap plus the 404 page, against the static builds. Before that phase, demo_audit checks the
Lighthouse audits that only need the HTML."""
import json, os, re, subprocess
from lib import *
import _demo

LH = _demo.DEV + "/bloodstro-demo/scripts/parity/lh-all.mjs"
DOC = "developer.chrome.com/docs/lighthouse (performance, accessibility, best-practices, seo)"
CATS = ("performance", "accessibility", "best-practices", "seo")


def suites():
    if not _demo.VISUAL:   # browser-only area: final visual phase (BS_VISUAL=1); shown as SKIP, never as a pass
        _demo.skip("demo_lighthouse", "browser-only area (every check needs Chromium)")
        return []
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_lighthouse", "bloodstro-demo pages and design (see the failing audit ids)")
    cache = {}

    def run(site):
        if "v" not in cache:
            tw.build()
            sm = open(os.path.join(tw.dist, "sitemap-0.xml")).read()
            pages = sorted(set(re.sub(r"^https://fieldnotes\.example", "", u) or "/" for u in re.findall(r"<loc>([^<]+)</loc>", sm))) + ["/404.html"]   # the 404 page itself: Lighthouse scores a 404 status as 0
            st = _demo.StaticServer(tw.dist, _demo.PORTS[1])
            out = {}
            try:
                for name, url in (("bloodstro", site.url), ("astro", "http://127.0.0.1:%d" % _demo.PORTS[1])):
                    r = subprocess.run(["node", LH, url, ",".join(pages)], capture_output=True, text=True, timeout=7200, env=ENV)
                    out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-400:]}
            finally:
                st.stop()
            cache["v"] = out
        return cache["v"]

    for mode in ("mobile", "desktop"):
        def all100(site, mode=mode):
            v = run(site)
            below = []
            for name, res in v.items():
                if "fail" in res:
                    below.append((name, res["fail"][:120]))
                    continue
                for page, m in res["pages"].items():
                    bad = {c: m[mode][c] for c in CATS if m[mode][c] < 100}
                    if bad:
                        below.append((name, page, bad, m[mode]["failing"][:4]))
            return not below, "%d below 100: %r" % (len(below), below[:6])
        su.t("Lighthouse %s: 100 in all four categories on every page, both twins" % mode, DOC, "no page below 100", all100)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
