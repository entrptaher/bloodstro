"""Compiler: client directive options (`client:visible={{rootMargin}}`, `client:idle={{timeout}}`), `client:only` fallback slot,
custom client directives (`client:hover` + `src/directives/hover.js`), `transition:persist` on islands.
Astro 7.5.3 needs a UI framework renderer for islands (none is installed in astro-compare), so the expectations come from the
documented behavior (docs.astro.build/en/reference/directives-reference/#client-directives) and run in headless Chromium."""
import json, os, subprocess
from lib import *
import _cmp

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "..", "..", "cli", "fixtures", "site", "src", "islands")
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/reference/directives-reference/#client-directives"


def read(n):
    with open(os.path.join(FX, n)) as f:
        return f.read()


def page(body):
    return '---\nimport Counter from "../islands/Counter.bstro"\n---\n<html><head><title>t</title></head><body>%s</body></html>\n' % body


HOVER_JS = ('export default (start, opts, el) => {\n  el.dataset.dir = "ran"; el.dataset.opt = String(opts.delay ?? "");\n'
            '  el.addEventListener("pointerenter", start, { once: true });\n}\n')

FILES = {
    "src/islands/Counter.bstro": read("Counter.bstro"),
    "src/islands/Counter.island.blood": read("Counter.island.blood"),
    "src/directives/hover.js": HOVER_JS,
    "src/pages/opts.bstro": page('<Counter client:visible={{ rootMargin: "300px" }} start={1} /><Counter client:idle={{ timeout: 500 }} /><Counter client:load transition:persist="ctr" /><Counter client:load transition:persist />'),
    "src/pages/pprops.bstro": page('<Counter client:load transition:persist="a" transition:persist-props /><Counter client:load transition:persist="b" transition:persist-props="false" /><Counter client:only transition:persist="c" transition:persist-props="true"><p slot="fallback">fb</p></Counter><Counter client:load transition:persist-props={true} />'),
    "src/pages/only.bstro": page('<Counter client:only><p slot="fallback">Loading counter</p></Counter>'),
    "src/pages/only_plain.bstro": page('<Counter client:only />'),
    "src/pages/custom.bstro": page('<Counter client:hover={{ delay: 5 }} start={7} />'),
    "src/pages/margin.bstro": page('<div style="height:1500px"></div><div id="far"><Counter client:visible={{ rootMargin: "4000px" }} /></div><div style="height:1500px"></div><div id="plain"><Counter client:visible /></div>'),
    "src/pages/plain.bstro": page('<Counter client:load />'),
}
FILES["src/pages/margin.bstro"] = page('<div style="height:1500px"></div><div id="far"><Counter client:visible={{ rootMargin: "4000px" }} /></div><div style="height:1500px"></div><div id="plain"><Counter client:visible /></div>')


def suites():
    s = Site("cisl", FILES, output="server")
    su = Suite(s, "compiler_islands", "cli/src/codegen.blood gen_component, islands/src/island.blood open_ext, islands/assets/bloodstro-islands.js")

    def body(path):
        r = s.get(path)
        return r.status, r.text

    def opts_checks(site):
        st, h = body("/opts")
        want = ['opts="{&quot;rootMargin&quot;:&quot;300px&quot;}"', 'client="visible"', 'opts="{&quot;timeout&quot;:500}"', 'client="idle"']
        miss = [w for w in want if w not in h]
        return st == 200 and not miss, "missing %r in %r" % (miss, h[:600])
    su.t("options become the opts attribute", DOC + ": client:visible={{rootMargin}} / client:idle={{timeout}}", "opts JSON on <bloodstro-island>", opts_checks)

    def plain_no_opts(site):
        st, h = body("/plain")
        return st == 200 and "opts=" not in h and "data-bs-persist" not in h, h[:300]
    su.t("no options, no extra attributes", DOC, "no opts / persist attribute", plain_no_opts)

    def persist(site):
        st, h = body("/opts")
        import re
        ids = re.findall(r'data-bs-persist="([^"]+)"', h)
        return st == 200 and "ctr" in ids and len(ids) == 2 and ids[0] != ids[1], repr(ids)
    su.t("transition:persist on an island", "docs.astro.build/en/guides/view-transitions/#maintaining-state: transition:persist keeps the island",
         "data-bs-persist=\"ctr\" and a stable generated id", persist)

    def persist_props(site):
        import re
        st, h = body("/pprops")
        tags = re.findall(r"<bloodstro-island[^>]*>", h)
        want = [' data-bs-persist="a"', ' data-bs-persist="b"', ' data-bs-persist="c"']
        okp = len(tags) == 4 and all(w in t for w, t in zip(want, tags))
        okv = (tags and re.search(r' data-bs-persist-props(?=[ >])', tags[0]) and ' data-bs-persist-props="false"' in tags[1]
               and ' data-bs-persist-props="true"' in tags[2] and ' data-bs-persist-props="true"' in tags[3])
        # the attribute sits on the island element (Astro copies data-astro-transition-persist-props onto <astro-island>) and the markup after it is intact
        okm = "Loading" not in h and "fb</p>" in h and h.count("</bloodstro-island>") == 4 and all(t.endswith(">") and " ssr" in t or 'client="only"' in t for t in tags)
        return st == 200 and okp and bool(okv) and okm, repr(tags)
    su.t("transition:persist-props on an island", "astro 7.5.3 runtime/server/hydration.js transitionDirectivesToCopyOnIsland: data-astro-transition-persist-props is copied onto the island element",
         "data-bs-persist-props (flag, \"false\", \"true\") on each <bloodstro-island>, markup unchanged", persist_props)

    def only_fb(site):
        st, h = body("/only")
        i = h.find("<bloodstro-island")
        j = h.find("</bloodstro-island>")
        inner = h[i:j]
        return st == 200 and "Loading counter" in inner and ' ssr' not in inner and 'client="only"' in inner, inner[:300]
    su.t("client:only fallback slot is the island's server markup", DOC + ": client:only with slot=\"fallback\"", "fallback inside the island, no ssr attribute", only_fb)

    def only_plain(site):
        st, h = body("/only_plain")
        return st == 200 and 'client="only"' in h and "Loading" not in h and 'slot="fallback"' not in h, h[:300]
    su.t("client:only without fallback is empty", DOC, "empty island element", only_plain)

    def custom_html(site):
        st, h = body("/custom")
        import re
        m = re.search(r'"client:hover":"(/_bs/dir-hover\.[0-9a-f]+\.js)"', h)
        if not (st == 200 and 'client="hover"' in h and 'opts="{&quot;delay&quot;:5}"' in h and m):
            return False, h[:700]
        js = s.get(m.group(1))
        return js.status == 200 and js.text == HOVER_JS, "asset status %d" % js.status
    su.t("custom directive: attribute, manifest entry and module asset", "docs.astro.build/en/reference/directives-reference/#custom-client-directives (addClientDirective)",
         "client=\"hover\", manifest client:hover -> /_bs/dir-hover.<hash>.js serving the project file", custom_html)

    def browser(site):
        r = subprocess.run([PY, os.path.join(HERE, "_islands_browser.py"), "http://127.0.0.1:%d" % s.port], capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            return False, "browser script failed: " + (r.stderr or r.stdout)[-500:]
        return True, json.loads(r.stdout.strip().splitlines()[-1])
    cache = {}

    def probe(site):
        if "r" not in cache:
            ok, v = browser(site)
            cache["r"] = (ok, v)
        return cache["r"]

    def need(key, want, label):
        def fn(site):
            ok, v = probe(site)
            if not ok:
                return False, v
            return v.get(key) == want, "%s=%r (all: %r)" % (key, v.get(key), v)
        return fn
    su.t("custom directive module runs with its options", "custom directive receives (load, options, element)", "data-dir=ran, options.delay=5",
         lambda site: (lambda ok_v: (ok_v[0] and ok_v[1].get("custom_ran") == "ran" and ok_v[1].get("custom_opts_seen") == "5", ok_v[1]))(probe(site)), browser=True)
    su.t("custom directive keeps the island asleep until it calls start()", "start() is the hydrate callback", "not hydrated before hover, hydrated after, counter works",
         lambda site: (lambda ok_v: (ok_v[0] and ok_v[1].get("custom_hydrated_before") is False and ok_v[1].get("custom_hydrated_after") is True and ok_v[1].get("custom_count") == "8", ok_v[1]))(probe(site)), browser=True)
    su.t("client:visible rootMargin starts an island before it is visible", DOC + ": rootMargin", "far island started, plain island not until scrolled",
         lambda site: (lambda ok_v: (ok_v[0] and ok_v[1].get("margin_far_started") is True and ok_v[1].get("margin_plain_started") is False and ok_v[1].get("margin_plain_after_scroll") is True, ok_v[1]))(probe(site)), browser=True)
    su.t("client:only fallback is replaced when the island starts", DOC, "fallback gone, counter present",
         lambda site: (lambda ok_v: (ok_v[0] and ok_v[1].get("only_fallback_gone") is True and ok_v[1].get("only_count") == "0" and not ok_v[1].get("errors"), ok_v[1]))(probe(site)), browser=True)

    # a custom directive without its module is a build error that names the file to create
    def missing(site):
        files = dict(FILES)
        del files["src/directives/hover.js"]
        t = Site("cisl-missing", files, output="server")
        ok = t.build()
        return (not ok) and "src/directives/hover.js" in t.build_log, tail(t.build_log, 300)
    su.t("missing custom directive module fails the build with the path", "Astro: unknown directive is an error", "build fails mentioning src/directives/hover.js", missing)
    return _cmp.pin_ports([su])
