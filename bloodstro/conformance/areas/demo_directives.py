"""Demo: client directives showcase (`/directives`). The Bloodstro page uses real `client:*` directives on its Counter island
(incl. the custom `client:hover` and `client:only` with a fallback slot). The twin is a separate Astro 7.5.3 project
(~/.cache/bs-demo/astro-directives: @astrojs/preact, the same layout) whose page puts a Preact counter with the same markup behind
Astro's real directives (`client:load`, `client:idle={{timeout}}`, `client:visible={{rootMargin}}`, `client:only="preact"`, and
`client:hover` added with addClientDirective). Compared: the static shell, the directive options on the island elements
(<bloodstro-island opts> vs <astro-island opts.value>) and, in Chromium, what is hydrated when and that every counter counts."""
import html, json, os, re, subprocess
from lib import *
import _demo

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/reference/directives-reference/#client-directives"
TWIN = os.path.join(_demo.WS, "astro-directives")
WANT_INITIAL = {"d-load": True, "d-idle": True, "d-hover": False, "d-only": True, "d-margin": True, "d-visible": False}
WANT_COUNTS = {"d-load": "2", "d-idle": "3", "d-hover": "4", "d-only": "5", "d-margin": "6", "d-visible": "7"}


class DirectivesTwin:
    """The Preact Astro project; its src is refreshed from astro-compare (layout, components, styles) on every build."""
    def __init__(self):
        self.built, self.log = None, ""
        self.dist = os.path.join(TWIN, "dist")

    def build(self):
        if self.built is not None:
            return self.built
        if not os.path.exists(os.path.join(TWIN, "node_modules", "@astrojs", "preact")):
            self.built, self.log = False, "missing %s: run astro-compare/directives-twin/setup.sh" % TWIN
            return False
        subprocess.run(["rsync", "-a", _demo.DEV + "/astro-compare/directives-twin/astro.config.mjs", TWIN + "/"], check=True)
        subprocess.run(["rsync", "-a", _demo.DEV + "/astro-compare/directives-twin/src/", os.path.join(TWIN, "src") + "/"], check=True)
        for d in ("layouts", "components", "styles", "data"):
            subprocess.run(["rsync", "-a", _demo.DEV + "/astro-compare/src/%s/" % d, os.path.join(TWIN, "src", d) + "/"], check=True)
        subprocess.run(["rsync", "-a", "--delete", _demo.DEV + "/astro-compare/public/", os.path.join(TWIN, "public") + "/"], check=True)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=TWIN, env=ENV, capture_output=True, text=True, timeout=600)
        self.log, self.built = r.stdout + r.stderr, r.returncode == 0
        return self.built

    def page(self, path):
        p = os.path.join(self.dist, path.strip("/"), "index.html")
        return open(p).read() if os.path.exists(p) else None


def opts(h, tag):
    out = {}
    for sec, el in re.findall(r'<section[^>]*\bid="(d-[a-z]+)"[^>]*>.*?(<%s\b[^>]*>)' % tag, h, re.S):
        m = re.search(r'opts="([^"]*)"', el)
        v = json.loads(html.unescape(m.group(1))) if m else None
        if tag == "astro-island" and isinstance(v, dict):
            v = v.get("value")
        out[sec] = v if isinstance(v, dict) else None
    return out


def suites():
    s = _demo.DemoSite()
    tw = DirectivesTwin()
    su = Suite(s, "demo_directives", "bloodstro-demo/src/pages/directives.bstro, islands loader, codegen client directives")

    def shell(site):
        r = site.get("/directives")
        if not tw.build():
            return False, "directives twin did not build: " + tail(tw.log)
        theirs = tw.page("/directives")
        a, b = _demo.main_text(r.text), _demo.main_text(theirs)
        return r.status == 200 and a == b and "Loading counter" in a and _demo.head_fields(r.text) == _demo.head_fields(theirs), "ours=%r | astro=%r" % (a[:300], b[:300])
    su.t("static shell text, head fields and the client:only fallback equal Astro's", DOC, "equal <main> text; fallback in the HTML on both", shell)

    def options(site):
        if not tw.build():
            return False, "directives twin did not build"
        a, b = opts(site.get("/directives").text, "bloodstro-island"), opts(tw.page("/directives"), "astro-island")
        want = {"d-idle": {"timeout": 500}, "d-hover": {"delay": 20}, "d-margin": {"rootMargin": "4000px"}}
        return all(a.get(k) == b.get(k) == v for k, v in want.items()), "ours=%r | astro=%r" % (a, b)
    su.t("directive options reach the island element as on <astro-island opts>", DOC, "timeout 500, delay 20, rootMargin 4000px on both", options)

    def browser(site):
        out = {}
        st = _demo.StaticServer(tw.dist, _demo.PORTS[1]) if tw.build() else None
        try:
            for name, url in (("bloodstro", "http://127.0.0.1:%d" % site.port), ("astro", "http://127.0.0.1:%d" % _demo.PORTS[1])):
                r = subprocess.run([PY, os.path.join(HERE, "_demo_directives_browser.py"), url], capture_output=True, text=True, timeout=180)
                out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        finally:
            if st:
                st.stop()
        ok = all(v.get("initial") == WANT_INITIAL and all((v.get("after") or {"x": False}).values()) and v.get("counts") == WANT_COUNTS and not v.get("errors")
                 for v in out.values())
        return ok, json.dumps(out)
    _demo.browser_t(su, "each directive hydrates at its trigger, on Bloodstro and on Astro's <astro-island>", DOC,
         "load, idle, only and the 4000px margin hydrated at load; hover and visible wait for hover/scroll; every counter counts", browser)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
