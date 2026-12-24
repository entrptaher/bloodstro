"""Demo: Back/Forward through the client router (review item). On both twins: the /about counter island counts after a
router round trip and history Back, Forward works, and /transitions still navigates after Back. Bloodstro is expected to fail
here until platform-agent's router fix lands (islands are not re-mounted after a history swap)."""
import json, os, subprocess
from lib import *
import _demo

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/guides/view-transitions/#script-behavior-with-view-transitions"


def probe(site, tw, cache):
    if "v" not in cache:
        out = {}
        st = _demo.StaticServer(tw.dist, _demo.PORTS[1]) if tw.build() else None
        try:
            for name, url in (("bloodstro", site.url), ("astro", "http://127.0.0.1:%d" % _demo.PORTS[1])):
                r = subprocess.run([PY, os.path.join(HERE, "_demo_nav_browser.py"), url], capture_output=True, text=True, timeout=180)
                out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-400:]}
        finally:
            if st:
                st.stop()
        cache["v"] = out
    return cache["v"]


def suites():
    if not _demo.VISUAL:   # browser-only area: final visual phase (BS_VISUAL=1); shown as SKIP, never as a pass
        _demo.skip("demo_history", "browser-only area (every check needs Chromium)")
        return []
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_history", "extras/assets/bs-router.js (history swap), islands loader (re-mount)")
    cache = {}

    def counter(site):
        v = probe(site, tw, cache)
        good = lambda x: x.get("about_back", [None, None])[1] is not None and x["about_back"][0] is not None and int(x["about_back"][1]) == int(x["about_back"][0]) + 1 and x.get("about_soft") is True and x.get("forward_ok") is True
        return all(good(x) for x in v.values()), json.dumps({k: {kk: x.get(kk) for kk in ("about_first", "about_back", "about_soft", "forward_ok", "fail", "errors")} for k, x in v.items()})
    su.t("/about: the counter island counts after Back (soft navigation), Forward works", DOC, "count +1 after Back on both", counter)

    def transitions(site):
        v = probe(site, tw, cache)
        good = lambda x: (x.get("transitions_after_back") or ["", False])[1] is True and x["transitions_after_back"][0].startswith("/transitions/")
        return all(good(x) for x in v.values()), json.dumps({k: x.get("transitions_after_back", x.get("fail")) for k, x in v.items()})
    su.t("/transitions: the router still navigates after Back", DOC, "second card opens with no reload on both", transitions)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
