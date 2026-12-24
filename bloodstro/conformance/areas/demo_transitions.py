"""Demo: view-transition showcase (`/transitions`, `/transitions/<slug>`). The real demo and the real Astro twin are built;
the transition names, animations and persist ids in the HTML are equal, the page text and head fields are equal, and a
router navigation in a browser keeps the persisted input on both."""
import json, os, subprocess
from lib import *
import _demo
from compiler_transition import facts, with_css

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/guides/view-transitions/"
SLUG = "mixing-components-and-data"
PAGES = ["/transitions", "/transitions/" + SLUG]


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_transitions", "bloodstro-demo/src/pages/transitions, astro-compare/src/pages/transitions")

    def twin_page(path):
        if not tw.build():
            return None, "Astro twin did not build: " + tail(tw.log)
        h = tw.page(path)
        return h, "" if h else "twin has no " + path

    for path in PAGES:
        def same_facts(site, path=path):
            r = site.get(path)
            theirs, err = twin_page(path)
            if r.status != 200 or theirs is None:
                return False, "status %d %s" % (r.status, err)
            a, b = facts(with_css(site, r.text), False), facts(theirs, True)
            ok = a == b and len(a["names"]) >= 1 and a["persist"] == ["scratchpad"]
            return ok, "ours=%r | astro=%r" % (a, b)
        su.t(path + ": transition names, animations and persist ids equal", DOC + "#naming-a-transition", "same facts as the Astro page", same_facts)

        def same_text(site, path=path):
            r = site.get(path)
            theirs, err = twin_page(path)
            if theirs is None:
                return False, err
            a, b = _demo.main_text(r.text), _demo.main_text(theirs)
            return a == b and _demo.head_fields(r.text) == _demo.head_fields(theirs), "ours=%r | astro=%r" % (a[:200], b[:200])
        su.t(path + ": page text and head fields equal", "Astro twin page", "equal <main> text, title, description, canonical", same_text)

    def router(site):
        r = site.get("/transitions")
        theirs, err = twin_page("/transitions")
        if theirs is None:
            return False, err
        ours_ok = 'name="view-transition"' in r.text and "/_bs/bs-router." in r.text
        astro_ok = "astro-view-transitions-enabled" in theirs
        return ours_ok and astro_ok, "bloodstro router tags=%s, astro router tag=%s" % (ours_ok, astro_ok)
    su.t("both pages ship the client router", DOC + "#enabling-view-transitions-spa-mode", "router meta+script on both", router)

    def browser(site):
        out = {}
        st = _demo.StaticServer(tw.dist, _demo.PORTS[1])
        try:
            for name, url in (("bloodstro", "http://127.0.0.1:%d" % site.port), ("astro", "http://127.0.0.1:%d" % st.port)):
                r = subprocess.run([PY, os.path.join(HERE, "_demo_transitions_browser.py"), url], capture_output=True, text=True, timeout=120)
                out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        finally:
            st.stop()
        ok = all(v.get("no_reload") is True and v.get("value_kept") == "kept text" and v.get("same_node") is True and not v.get("errors")
                 and v.get("path", "").startswith("/transitions/") for v in out.values())
        return ok, json.dumps(out)
    _demo.browser_t(su, "list to detail navigation keeps the persisted input, no reload", DOC + "#maintaining-state", "same node, value kept, no reload on both", browser)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
