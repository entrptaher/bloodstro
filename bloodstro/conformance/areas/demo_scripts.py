"""Demo: `/scripts`, a page whose hoisted `<script lang="ts">` imports a TypeScript module (`src/scripts/ink.ts`, bundled and
minified by the build, c00f1f3/jsbundle) and whose frontmatter globs raw text files (`import_glob`/`import_glob_raw`, cb2f444;
Astro: `import.meta.glob(..., { query: '?raw', eager: true })`). The glob output, the bundled behavior in Chromium and the
deterministic drawing must equal the Astro twin. (Astro bundles `<script>` without `lang`; any attribute makes Astro leave a
script inline, so the twin's script has none.)"""
import json, os, re, subprocess
from lib import *
import _demo

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/guides/client-side-scripts/#script-processing + docs.astro.build/en/guides/imports/#importmetaglob"


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_scripts", "bloodstro-demo/src/pages/scripts.bstro, cli/src/jsbundle.blood, cli/src/assetimport.blood")

    def text(site):
        r = site.get("/scripts")
        if not tw.build():
            return False, "Astro twin did not build: " + tail(tw.log)
        theirs = tw.page("/scripts")
        a, b = _demo.main_text(r.text), _demo.main_text(theirs)
        return r.status == 200 and a == b and a.count("../data/notes/") == 3 and _demo.head_fields(r.text) == _demo.head_fields(theirs), "ours=%r | astro=%r" % (a[:300], b[:300])
    su.t("glob keys and raw file texts equal (3 notes, sorted)", DOC, "equal <main> text", text)

    def bundled(site):
        h = site.get("/scripts").text
        srcs = [u for u in re.findall(r'<script type="module" src="(/_bs/[0-9a-f]+\.js)"', h)]
        if len(srcs) != 1:
            return False, "page scripts %r" % srcs
        js = site.get(srcs[0]).text
        bad = [w for w in ("ink.ts", "interface Splat", ": number", "HTMLElement)", "querySelector<") if w in js]
        return "function splats" in js and not bad and js.count("\n") < 10 and not re.search(r"^\s*import\b", js, re.M), "bad=%r lines=%d len=%d" % (bad, js.count("\n"), len(js))
    su.t("one hashed module: the .ts import is bundled in, types stripped, minified", DOC, "no import, no TS syntax, < 10 lines", bundled)

    def browser(site):
        out = {}
        st = _demo.StaticServer(tw.dist, _demo.PORTS[1])
        try:
            for name, url in (("bloodstro", site.url), ("astro", "http://127.0.0.1:%d" % st.port)):
                r = subprocess.run([PY, os.path.join(HERE, "_demo_scripts_browser.py"), url], capture_output=True, text=True, timeout=120)
                out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        finally:
            st.stop()
        b, a = out["bloodstro"], out["astro"]
        ok = b.get("one") == "12" and b.get("two") == "24" and b.get("drops") == 24 and b.get("mopped") == ["0", 0] and not b.get("errors") \
            and all(a.get(k) == b.get(k) for k in ("one", "two", "drops", "first", "mopped")) and not a.get("errors")
        return ok, json.dumps(out)
    _demo.browser_t(su, "Chromium: Spill twice draws the same 24 drops at the same places, Mop clears", DOC, "12, 24, same first drop, 0 on both", browser)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
