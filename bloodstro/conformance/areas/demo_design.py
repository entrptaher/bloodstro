"""Demo: the Bloodstro design system on both twins (design-agent; probe in _demo_design_browser.py, islands/.venv python).
Bench bar labels sit outside the fills, every <use> resolves in its sprite, favicons and the manifest serve 200, no page
overflows horizontally at 390 or 320 px, and prefers-reduced-motion leaves no running animation (while the default has some).
Adopted by demo-agent from design/checks; a negative suite proves the probe fails on a broken page."""
import json, os, subprocess
from lib import *
import _demo

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "design/README.md"


def probe(site, tw, cache):
    if "v" not in cache:
        out = {}
        st = _demo.StaticServer(tw.dist, _demo.PORTS[1]) if tw.build() else None
        try:
            for name, url in (("bloodstro", site.url), ("astro", "http://127.0.0.1:%d" % _demo.PORTS[1])):
                r = subprocess.run([PY, os.path.join(HERE, "_demo_design_browser.py"), url], capture_output=True, text=True, timeout=900)
                out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-400:]}
        finally:
            if st:
                st.stop()
        cache["v"] = out
    return cache["v"]


def suites():
    if not _demo.VISUAL:   # browser-only area: final visual phase (BS_VISUAL=1); shown as SKIP, never as a pass
        _demo.skip("demo_design", "browser-only area (every check needs Chromium)")
        return []
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_design", "bloodstro-demo/src/styles/global.css, public/icons.svg, design/gen_blood.py")
    cache = {}

    def each(f, keys):
        def run(site):
            v = probe(site, tw, cache)
            return all(("fail" not in x) and f(x) for x in v.values()), json.dumps({k: {kk: x.get(kk) for kk in keys + ["fail"]} for k, x in v.items()})[:1500]
        return run
    su.t("bench bars: name and value outside the fill, no text inside the track (6 rows)", DOC, "0 bad on both",
         each(lambda x: x["bars"]["rows"] == 6 and not x["bars"]["bad"], ["bars"]))
    su.t("every <use href=file#id> on every sitemap page resolves to a symbol", DOC, "0 missing on both",
         each(lambda x: x["use"]["refs"] > 0 and not x["use"]["missing"], ["use"]))
    su.t("favicon.svg, favicon.ico, apple-touch-icon, manifest and its icons serve 200", DOC, "all 200 on both",
         each(lambda x: len(x["icons"]) >= 6 and all(v == 200 for v in x["icons"].values()), ["icons"]))
    su.t("no horizontal overflow at 390 and 320 px on every sitemap page and the 404 page", DOC, "scrollWidth <= viewport on both",
         each(lambda x: x["pages"] > 10 and not x["overflow"], ["pages", "overflow"]))
    su.t("prefers-reduced-motion: no running animation on /, /showcase, /blog, 404 (default motion has some)", DOC, "0 running on both",
         each(lambda x: x["motion_default"] > 0 and not x["reduced_running"], ["motion_default", "reduced_running"]))
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
