"""Compiler: UI framework islands written as in Astro: `import Counter from "../components/react/Counter.tsx"` and
`<Counter client:load start={3} />` / `<Counter client:only="react" start={7} />` in a `.bstro` page. The compiler emits
the island placeholder (no JSX parsing) and the build bundles (esbuild) and server-renders (node) it
(cli/src/fwbundle.blood, cli/src/ssr.blood). Oracle: the same Astro 7.5.3 + @astrojs/react/preact twin as build_frameworks."""
import json, os, re, subprocess
from lib import *
import lib
import build_frameworks as bf
import _cmp

AREA = "compiler_frameworks"
SUSPECT = "cli/src/codegen.blood gen_framework_island, gen.blood resolve_fw_markers"

PAGE = '''---
import Counter from "../components/react/Counter.tsx"
import PCounter from "../components/preact/PCounter.jsx"
import VCounter from "../components/VCounter.js"
let three: u64 = 3
---
<html><head><title>fw</title></head><body><Counter client:load start={three} /><PCounter client:load start={5} /><Counter client:only="react" start={7} /><VCounter client:only="vue" start={2} /></body></html>
'''


class FwSyntax:
    def __init__(self):
        files = {"src/components/react/Counter.tsx": bf.REACT, "src/components/preact/PCounter.jsx": bf.PREACT,
                 "src/components/VCounter.js": bf.VUE, "src/pages/index.bstro": PAGE}
        self.site = Site("cfw", files, output="static")

    def run(self):
        s = self.site
        bf.ensure_deps()
        s.generate()
        d = s.dir
        link_node_modules(bf.DEPS, os.path.join(d, "node_modules"))
        env = dict(ENV, ESBUILD=bf.esbuild())
        names = []

        def t(name, astro, expected, fn):
            names.append(name)
            try:
                ok, actual = fn()
            except Exception as e:  # noqa
                ok, actual = False, "exception: %r" % (e,)
            record(AREA, name, astro, expected, ok, actual, "fixture %s" % d, SUSPECT)

        r = subprocess.run([BIN, "build"], cwd=d, env=env, capture_output=True, text=True, timeout=900)
        html = open(os.path.join(d, "dist/index.html")).read() if r.returncode == 0 else ""

        def ssr_html():
            if r.returncode != 0:
                return False, tail(r.stderr, 400)
            ours = bf.island_inner(html)
            theirs = [(h.replace("<!--astro:end-->", ""), ssr, c) for h, ssr, c in bf.island_inner(bf.astro_twin())]
            ok = ([x[0] for x in ours[:3]] == [x[0] for x in theirs] and [x[2] for x in ours[:3]] == [x[2] for x in theirs]
                  and ours[0][1] and ours[1][1] and all(x[0] == "" and not x[1] for x in ours[2:]))
            return ok, "ours %r / astro %r" % (ours, theirs)
        t("`<C client:load />` of .tsx/.jsx components: server HTML equals Astro's; `client:only` renders nothing",
          "docs.astro.build/en/guides/framework-components/#hydrating-interactive-components",
          "island inner HTML equal to the Astro twin's, ssr attribute on rendered ones, client:only empty", ssr_html)

        def shape():
            if r.returncode != 0:
                return False, tail(r.stderr, 300)
            tags = re.findall(r"<bloodstro-island[^>]*>", html)
            fws = [re.search(r'framework="(\w+)"', x).group(1) for x in tags]
            props = [json.loads(re.search(r'props="([^"]*)"', x).group(1).replace("&quot;", '"')) for x in tags]
            urls = [re.search(r'component-url="([^"]+)"', x).group(1) for x in tags]
            served = all(os.path.exists(os.path.join(d, "dist", u.lstrip("/"))) for u in urls)
            ok = (fws == ["react", "preact", "react", "vue"] and [p.get("start") for p in props] == [3, 5, 7, 2] and served
                  and "@@BS" not in html)
            return ok, "frameworks=%s props=%s urls=%s served=%s" % (fws, props, urls, served)
        t("framework from client:only, else from the component's imports; props as JSON; client bundle written",
          "Astro picks the renderer from client:only or the component", "react, preact, react, vue; start 3/5/7/2; every component-url exists", shape)

        def no_esbuild():
            e = dict(ENV, ESBUILD="/nonexistent/esbuild")
            e["PATH"] = ":".join(x for x in e["PATH"].split(":") if not os.path.exists(os.path.join(x, "esbuild")))
            rr = subprocess.run([BIN, "build"], cwd=d, env=e, capture_output=True, text=True, timeout=900)
            out = rr.stdout + rr.stderr
            ok = rr.returncode != 0 and "esbuild" in out and "src/pages/index.bstro" in out
            return ok, "rc=%d %s" % (rr.returncode, out[-300:])
        t("without esbuild the build fails naming the tool and the page", "round 5 rule: optional tools fail clearly",
          "non-zero exit, message names esbuild and the page", no_esbuild)

        def sfc():
            p = Site("cfw-sfc", {"src/components/V.vue": "<template><b/></template>\n",
                                 "src/pages/index.bstro": '---\nimport V from "../components/V.vue"\n---\n<V client:load />\n'}, output="static")
            built = p.build()
            return (not built) and "single-file components" in p.build_log, tail(p.build_log, 200)
        t(".vue single-file components are rejected with a reason", "Astro compiles .vue with @astrojs/vue; Bloodstro has no SFC compiler (GAPS.md)",
          "build fails naming single-file components", sfc)

        lib._cleanup(s, AREA, names)


def suites():
    return [FwSyntax()]
