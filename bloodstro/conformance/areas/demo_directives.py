"""Demo: client directives showcase (`/directives`). The Bloodstro page uses real `client:*` directives (incl. the custom
`client:hover` and `client:only` with a fallback slot). Astro 7.5.3 has no UI-framework renderer installed, so the twin
implements the same start strategies in a custom element; the observable behavior (what is hydrated when, the
SSR fallback, the count after a click) must be equal, and the static shell text equal."""
import json, os, subprocess
from lib import *
import _demo

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/reference/directives-reference/#client-directives"
WANT_INITIAL = {"d-load": True, "d-idle": True, "d-hover": False, "d-only": True, "d-margin": True, "d-visible": False}
WANT_COUNTS = {"d-load": "2", "d-idle": "3", "d-hover": "4", "d-only": "5", "d-margin": "6", "d-visible": "7"}


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_directives", "bloodstro-demo/src/pages/directives.bstro, src/directives/hover.js, astro-compare/src/pages/directives.astro")

    def shell(site):
        r = site.get("/directives")
        if not tw.build():
            return False, "Astro twin did not build: " + tail(tw.log)
        theirs = tw.page("/directives")
        a, b = _demo.main_text(r.text), _demo.main_text(theirs)
        # the only server-rendered fallback is the client:only slot
        return r.status == 200 and a == b and "Loading counter" in r.text and "Loading counter" in theirs and _demo.head_fields(r.text) == _demo.head_fields(theirs), "ours=%r | astro=%r" % (a[:300], b[:300])
    su.t("static shell text, head fields and the client:only fallback are equal", DOC, "equal <main> text; fallback in the HTML on both", shell)

    def opts(site):
        h = site.get("/directives").text
        want = ['client="idle"', 'opts="{&quot;timeout&quot;:500}"', 'client="hover"', 'opts="{&quot;delay&quot;:20}"', 'client="only"',
                'opts="{&quot;rootMargin&quot;:&quot;4000px&quot;}"']
        miss = [w for w in want if w not in h]
        return not miss, "missing %r" % miss
    su.t("directive options reach the island element", DOC + " (client:visible rootMargin, client:idle timeout)", "client + opts attributes", opts)

    def browser(site):
        out = {}
        st = _demo.StaticServer(tw.dist, _demo.PORTS[1])
        try:
            for name, url in (("bloodstro", "http://127.0.0.1:%d" % site.port), ("astro", "http://127.0.0.1:%d" % st.port)):
                r = subprocess.run([PY, os.path.join(HERE, "_demo_directives_browser.py"), url], capture_output=True, text=True, timeout=180)
                out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        finally:
            st.stop()
        ok = all(v.get("initial") == WANT_INITIAL and all(v.get("after", {}).values()) and v.get("counts") == WANT_COUNTS and not v.get("errors") for v in out.values())
        return ok, json.dumps(out)
    su.t("each directive starts at its trigger, on both", DOC,
         "load, idle, only and the 4000px margin are hydrated at load; hover and visible wait for hover/scroll; every counter counts", browser)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
