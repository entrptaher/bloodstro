"""Build: UI framework islands like Astro 7.5.3 with @astrojs/react 7 / @astrojs/preact 6 (vue, solid client side).
Bloodstro bundles components with esbuild (ESBUILD env or PATH) from the project's node_modules and server-renders
non-`only` islands in one `node` process after prerendering (cli/src/fwbundle.blood, cli/src/ssr.blood).
Until compiler-agent emits framework islands from `<C client:load />`, the fixture page writes the island placeholder
the compiler will emit (`<bloodstro-island framework=... data-bs-ssr=<component file>>`) and a stand-in for the
loader call platform-agent adds (import component-url, call its default export with the element and props).
Oracle: an Astro twin with the same components (~/.cache/bs-build/astro-fw: astro 7.5.3, @astrojs/react, @astrojs/preact)."""
import glob, json, re
from lib import *
import lib

AREA = "build_frameworks"
SUSPECT = "cli/src/fwbundle.blood, cli/src/ssr.blood, cli/assets/ssr-worker.mjs"
DEPS = os.path.expanduser("~/.cache/bs-build/fw-deps/node_modules")     # react, react-dom, preact, preact-render-to-string, vue, solid-js
ASTRO_FW = os.path.expanduser("~/.cache/bs-build/astro-fw")
FW_PKGS = ["react", "react-dom", "preact", "preact-render-to-string", "vue", "solid-js@1"]
TWIN_PKGS = ["astro@7.5.3", "@astrojs/react", "@astrojs/preact", "react", "react-dom", "preact"]
PY = "/home/ubuntu/dev/bloodstro/islands/.venv/bin/python"

REACT = '''import { useState } from "react";
export default function Counter({ start = 0 }: { start?: number }) {
  const [n, setN] = useState(start);
  return <button id={"r" + start} onClick={() => setN(n + 1)}>react {n}</button>;
}
'''
PREACT = '''import { useState } from "preact/hooks";
export default function PCounter({ start = 0 }) {
  const [n, setN] = useState(start);
  return <button id="p" onClick={() => setN(n + 1)}>preact {n}</button>;
}
'''
VUE = '''import { defineComponent, h, ref } from "vue";
export default defineComponent({ props: { start: { type: Number, default: 0 } }, setup(props) {
  const n = ref(props.start);
  return () => h("button", { id: "v", onClick: () => n.value++ }, "vue " + n.value);
} });
'''
SOLID = '''import { createSignal, createEffect } from "solid-js";
export default function SCounter(props) {
  const [n, setN] = createSignal(props.start ?? 0);
  const b = document.createElement("button"); b.id = "s";
  b.onclick = () => setN(n() + 1);
  createEffect(() => { b.textContent = "solid " + n(); });
  return b;
}
'''


def island(fw, comp, src, client, props):
    return '<bloodstro-island client="%s" framework="%s" component="%s" data-bs-ssr="%s" props="%s"></bloodstro-island>' % (
        client, fw, comp, src, json.dumps(props).replace('"', "&quot;"))


LOADER = ('<script is:inline type="module">for (const el of document.querySelectorAll("bloodstro-island[framework]")) '
          'import(el.getAttribute("component-url")).then(m => { m.default(el, JSON.parse(el.getAttribute("props") || "{}")); el.setAttribute("hydrated", ""); });</script>')
PAGE = ("<html><head><title>fw</title></head><body>" +
        island("react", "Counter", "src/components/react/Counter.tsx", "load", {"start": 3}) +
        island("preact", "PCounter", "src/components/preact/PCounter.jsx", "load", {"start": 5}) +
        island("react", "Counter", "src/components/react/Counter.tsx", "only", {"start": 7}) +
        island("vue", "VCounter", "src/components/VCounter.js", "only", {"start": 2}) +
        island("solid", "SCounter", "src/components/SCounter.js", "only", {"start": 4}) +
        LOADER + "</body></html>\n")
ASTRO_PAGE = '''---
import Counter from "../components/react/Counter.tsx";
import PCounter from "../components/preact/PCounter.jsx";
---
<html><head><title>fw</title></head><body><Counter client:load start={3} /><PCounter client:load start={5} /><Counter client:only="react" start={7} /></body></html>
'''

BROWSER = r'''
import json, sys
from playwright.sync_api import sync_playwright
base = sys.argv[1]; res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto(base + "/")
    res["before_js"] = pg.evaluate("[...document.querySelectorAll('bloodstro-island')].map(e => e.textContent)")
    pg.wait_for_function("document.querySelectorAll('bloodstro-island[hydrated]').length === 5", timeout=15000)
    pg.wait_for_timeout(300)
    for i in ["r3", "p", "r7", "v", "s"]:
        pg.click("#" + i); pg.wait_for_timeout(150); res[i] = pg.inner_text("#" + i)
    res["errors"] = errs; b.close()
print(json.dumps(res))
'''



JSDOM_DIR = os.environ.get("JSDOM_DIR") or os.path.expanduser("~/.cache/bs-platform/fw-node")
MOUNT_TEST = os.path.abspath(os.path.join(os.path.dirname(lib.__file__), "..", "islands", "test", "node", "framework_mount.mjs"))
VUE_ASTRO_NM = os.path.expanduser("~/.cache/bs-platform/astro-fw-vue/node_modules")

REAL_PAGE = """---
import Counter from "../components/react/Counter.tsx"
import PCounter from "../components/preact/PCounter.jsx"
import VCounter from "../components/VCounter.js"
import SCounter from "../components/SCounter.js"
---
<html><head><title>fw</title></head><body>
<Counter client:load start={3} />
<PCounter client:load start={5} />
<Counter client:only="react" start={7} />
<VCounter client:only="vue" start={2} />
<SCounter client:only="solid" start={4} />
</body></html>
"""

VCARD = """import { defineComponent, h, ref } from "vue";
export default defineComponent({
  props: { title: { type: String, default: "" } },
  setup(props, { slots }) {
    const n = ref(1);
    return () => h("div", { class: "card" }, [
      h("h2", props.title),
      h("button", { id: "vc-" + props.title, onClick: () => n.value++ }, "n" + n.value),
      slots.default ? slots.default() : null,
      slots.footer ? slots.footer() : null,
    ]);
  }
});
"""
PCARD = """import { h } from "preact";
export default function PCard(props) {
  return h("div", { class: "pcard" }, [h("h3", null, props.title), props.children, props.footer]);
}
"""
SLOTS_B_PAGE = ('---\nimport VCard from "../components/VCard.js";\nimport PCard from "../components/PCard.jsx";\n---\n'
                '<html><head><title>slots</title></head><body>'
                '<VCard client:load title="Hi"><p>kid</p><i slot="footer">f</i><u slot="side">s</u></VCard>'
                '<VCard client:only="vue" title="Only"><b>only</b><em slot="footer">x</em></VCard>'
                '<PCard client:load title="P"><span>pkid</span><i slot="footer">pf</i></PCard>'
                '</body></html>')
SLOTS_A_PAGE = "---\nimport VCard from \"../components/VCard.js\";\nimport PCard from \"../components/PCard.jsx\";\n---\n" + SLOTS_B_PAGE
SLOTS_CFG = "namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n        output: .Static\n    }\n}\n"

def _npm_install(root, pkgs, probe):
    if os.path.isdir(os.path.join(root, "node_modules", probe)):
        return
    os.makedirs(root, exist_ok=True)
    open(os.path.join(root, "package.json"), "w").write('{"name":"bs-fw-deps","private":true}\n')
    r = subprocess.run(["npm", "install", "--no-audit", "--no-fund", "--loglevel=error"] + pkgs, cwd=root, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError("npm install %s in %s failed: %s" % (" ".join(pkgs), root, r.stderr[-400:]))


def ensure_deps(twin=False):
    """Installs the framework packages (and the Astro twin) once into ~/.cache/bs-build; later runs reuse them."""
    _npm_install(os.path.dirname(DEPS), FW_PKGS, "vue")
    if twin:
        _npm_install(ASTRO_FW, TWIN_PKGS, os.path.join("@astrojs", "react"))


def island_inner(html):
    return [(m.group(2), ' ssr' in m.group(1), re.search(r'client="(\w+)"', m.group(1)).group(1))
            for m in re.finditer(r'<(?:astro|bloodstro)-island([^>]*)>(.*?)</(?:astro|bloodstro)-island>', html)]


def astro_twin():
    ensure_deps(True)
    nm = os.path.join(ASTRO_FW, "node_modules")
    if not os.path.isdir(os.path.join(nm, "@astrojs", "react")):
        raise RuntimeError("Astro twin missing: %s needs astro 7.5.3, @astrojs/react, @astrojs/preact (npm install)" % ASTRO_FW)
    d = os.path.join(TMP, "build-frameworks-astro")
    shutil.rmtree(d, ignore_errors=True)
    for sub in ("src/pages", "src/components/react", "src/components/preact"):
        os.makedirs(os.path.join(d, sub))
    link_node_modules(nm, os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"fw-twin","type":"module","private":true}\n')
    open(os.path.join(d, "astro.config.mjs"), "w").write('import { defineConfig } from "astro/config";\nimport react from "@astrojs/react";\nimport preact from "@astrojs/preact";\n'
                                                         'export default defineConfig({ integrations: [react({ include: ["**/react/*"] }), preact({ include: ["**/preact/*"] })] });\n')
    open(os.path.join(d, "src/components/react/Counter.tsx"), "w").write(REACT)
    open(os.path.join(d, "src/components/preact/PCounter.jsx"), "w").write(PREACT)
    open(os.path.join(d, "src/pages/index.astro"), "w").write(ASTRO_PAGE)
    r = subprocess.run([os.path.join(nm, ".bin", "astro"), "build"], cwd=d, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError("astro build failed: " + r.stderr[-400:])
    html = open(os.path.join(d, "dist/index.html")).read()
    shutil.rmtree(d, ignore_errors=True)
    return html


def esbuild():
    if os.environ.get("ESBUILD"):
        return os.environ["ESBUILD"]
    c = glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/esbuild/bin/esbuild"))
    return c[0] if c else "esbuild"


class FwSuite:
    def __init__(self):
        files = {"src/components/react/Counter.tsx": REACT, "src/components/preact/PCounter.jsx": PREACT,
                 "src/components/VCounter.js": VUE, "src/components/SCounter.js": SOLID, "src/pages/index.bstro": PAGE}
        self.site = Site("build-frameworks", files, output="static")
        self.mode = "preview"

    def run(self):
        s = self.site
        ensure_deps()
        s.generate()
        d = s.dir
        link_node_modules(DEPS, os.path.join(d, "node_modules"))
        env = dict(ENV, ESBUILD=esbuild())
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
            ours = island_inner(html)
            theirs = [(h.replace("<!--astro:end-->", ""), ssr, c) for h, ssr, c in island_inner(astro_twin())]
            # inner HTML must match; `ssr` here means "hydrate this HTML" (Astro also marks client:only islands ssr)
            ok = ([x[0] for x in ours[:3]] == [x[0] for x in theirs] and [x[2] for x in ours[:3]] == [x[2] for x in theirs]
                  and ours[0][1] and ours[1][1] and all(x[0] == "" and not x[1] for x in ours[2:]))
            return ok, "ours %r / astro %r" % (ours, theirs)
        t("server HTML of react and preact islands equals Astro's; client:only renders nothing", "@astrojs/react renderToString / @astrojs/preact render inside <astro-island ssr>; client:only islands are empty",
          "island inner HTML equal to the Astro twin's (minus <!--astro:end-->), ssr attribute on rendered ones, client:only empty", ssr_html)

        def browser():
            if r.returncode != 0:
                return False, tail(r.stderr, 300)
            port = next_port()
            p = subprocess.Popen([BIN, "preview", "--ignore-lock", "--port", str(port)], cwd=d, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            try:
                for _ in range(100):
                    try:
                        socket.create_connection(("127.0.0.1", port), timeout=0.2).close(); break
                    except OSError:
                        time.sleep(0.1)
                b = subprocess.run([PY, "-c", BROWSER, "http://127.0.0.1:%d" % port], capture_output=True, text=True, timeout=120)
                if b.returncode != 0:
                    return False, b.stderr[-400:]
                res = json.loads(b.stdout.strip().splitlines()[-1])
            finally:
                try:
                    os.killpg(p.pid, signal.SIGTERM); p.wait(5)
                except Exception:
                    pass
            want = {"r3": "react 4", "p": "preact 6", "r7": "react 8", "v": "vue 3", "s": "solid 5"}
            ok = all(res.get(k) == v for k, v in want.items()) and not res["errors"] and res["before_js"][:2] == ["react 3", "preact 5"]
            return ok, res
        if lib.browser_ready():  # browser case: visual phase only (BS_VISUAL=1 and Playwright Chromium)
          t("islands hydrate (react, preact) or mount (client:only react, vue, solid) and respond in Chromium", "client:load hydrates the server HTML (hydrateRoot / hydrate); client:only mounts on the client",
          "server text visible before JS, no hydration or page errors, each counter increments once per click", browser)
        else:
            lib.skip(AREA, "islands hydrate (react, preact) or mount (client:only react, vue, solid) and respond in Chromium")

        def no_node():
            e = dict(env, NODE="/nonexistent/node")
            e["PATH"] = ":".join(x for x in e["PATH"].split(":") if not os.path.exists(os.path.join(x, "node")))
            rr = subprocess.run([BIN, "build"], cwd=d, env=e, capture_output=True, text=True, timeout=900)
            ok = rr.returncode != 0 and "Counter (src/components/react/Counter.tsx, client:load)" in rr.stderr and "client:only" in rr.stderr
            return ok, "rc=%d %s" % (rr.returncode, rr.stderr[-300:])
        t("without node, server rendering fails naming the component", "a renderer that cannot run fails the build; Bloodstro names the island and suggests client:only",
          "non-zero exit, message names Counter, its file and directive, and client:only", no_node)

        def no_esbuild():
            e = dict(ENV, ESBUILD="/nonexistent/esbuild")
            rr = subprocess.run([BIN, "island-bundle", "src/components/react/Counter.tsx", "--framework", "react"], cwd=d, env=e, capture_output=True, text=True, timeout=120)
            ok = rr.returncode != 0 and "needs esbuild" in rr.stderr and "ESBUILD" in rr.stderr
            return ok, "rc=%d %s" % (rr.returncode, rr.stderr[-200:])
        t("without esbuild, bundling names the tool", "Bloodstro shells out to esbuild (round 5 rule: optional tools fail clearly)",
          "non-zero exit naming esbuild and the ESBUILD variable", no_esbuild)


        def jsdom_mount():
            """The browser case without a browser: real `<C client:load />` / `client:only="fw"` syntax, the built page's own loader
            in jsdom (islands/test/node/framework_mount.mjs)."""
            if not os.path.isdir(os.path.join(JSDOM_DIR, "node_modules", "jsdom")):
                os.makedirs(JSDOM_DIR, exist_ok=True)
                subprocess.run("npm init -y >/dev/null && npm i --silent jsdom >/dev/null", shell=True, cwd=JSDOM_DIR, timeout=600)
            rd = os.path.join(TMP, "build-frameworks-real")
            shutil.rmtree(rd, ignore_errors=True)
            for rel, text in {"bloodstro.config.blood": "namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n        output: .Static\n    }\n}\n",
                              "src/components/react/Counter.tsx": REACT, "src/components/preact/PCounter.jsx": PREACT, "src/components/VCounter.js": VUE,
                              "src/components/SCounter.js": SOLID, "src/pages/index.bstro": REAL_PAGE}.items():
                os.makedirs(os.path.dirname(os.path.join(rd, rel)), exist_ok=True)
                open(os.path.join(rd, rel), "w").write(text)
            link_node_modules(DEPS, os.path.join(rd, "node_modules"))
            rr = subprocess.run([BIN, "build"], cwd=rd, env=env, capture_output=True, text=True, timeout=900)
            if rr.returncode != 0:
                return False, "build rc=%d %s" % (rr.returncode, tail(rr.stderr, 400))
            exp = {"count": 5, "only": ["r7", "v", "s"], "ids": {"r3": ["react 3", "react 4"], "p": ["preact 5", "preact 6"], "r7": ["react 7", "react 8"],
                                                                  "v": ["vue 2", "vue 3"], "s": ["solid 4", "solid 5"]}}
            ef = os.path.join(rd, "expected.json")
            json.dump(exp, open(ef, "w"))
            nr = subprocess.run(["node", MOUNT_TEST, os.path.join(rd, "dist"), ef], env=dict(os.environ, JSDOM_DIR=JSDOM_DIR), capture_output=True, text=True, timeout=120)
            ok = nr.returncode == 0
            if ok:
                shutil.rmtree(rd, ignore_errors=True)
            return ok, (nr.stdout + nr.stderr)[-900:]
        t("islands hydrate (react, preact) or mount (client:only react, vue, solid) and respond, driven by the built page's loader in jsdom", "client:load hydrates the server HTML; client:only mounts on the client; clicking increments (no browser needed)",
          "server text visible before JS for client:load only, every island hydrated or mounted, each counter increments once per click, no errors", jsdom_mount)

        def slots_frameworks():
            """Vue (render-function component) and Preact default/named/unrendered slots in real `.bstro` syntax: SSR inner HTML
            byte-equal to the Astro 7.5.3 (@astrojs/vue + @astrojs/preact) twin, then client hydration and client:only mount in
            jsdom render the same slots and respond to clicks with no hydration warnings/errors."""
            if not os.path.isdir(os.path.join(VUE_ASTRO_NM, "@astrojs", "vue")):
                return False, "Astro vue twin not installed at %s" % VUE_ASTRO_NM
            ad = os.path.join(TMP, "build-frameworks-slots-astro")
            bd = os.path.join(TMP, "build-frameworks-slots-blood")
            for base in (ad, bd):
                shutil.rmtree(base, ignore_errors=True)
            for sub in ("src/pages", "src/components"):
                os.makedirs(os.path.join(ad, sub), exist_ok=True)
                os.makedirs(os.path.join(bd, sub), exist_ok=True)
            open(os.path.join(ad, "package.json"), "w").write('{"name":"slots-twin","type":"module","private":true}\n')
            open(os.path.join(ad, "astro.config.mjs"), "w").write(
                'import vue from "@astrojs/vue";\nimport preact from "@astrojs/preact";\n'
                'export default { devToolbar: { enabled: false }, integrations: [vue(), preact()] };\n')
            open(os.path.join(ad, "src/components/VCard.js"), "w").write(VCARD)
            open(os.path.join(ad, "src/components/PCard.jsx"), "w").write(PCARD)
            open(os.path.join(ad, "src/pages/index.astro"), "w").write(SLOTS_A_PAGE)
            link_node_modules(VUE_ASTRO_NM, os.path.join(ad, "node_modules"))
            ar = subprocess.run([os.path.join(VUE_ASTRO_NM, ".bin", "astro"), "build"], cwd=ad, env=ENV, capture_output=True, text=True, timeout=600)
            for rel, text in {"bloodstro.config.blood": SLOTS_CFG, "src/components/VCard.js": VCARD, "src/components/PCard.jsx": PCARD, "src/pages/index.bstro": SLOTS_B_PAGE}.items():
                open(os.path.join(bd, rel), "w").write(text)
            link_node_modules(DEPS, os.path.join(bd, "node_modules"))
            br = subprocess.run([BIN, "build"], cwd=bd, env=dict(env), capture_output=True, text=True, timeout=900)
            if ar.returncode != 0 or br.returncode != 0:
                return False, "astro rc=%d %s | blood rc=%d %s" % (ar.returncode, tail(ar.stderr, 300), br.returncode, tail(br.stderr, 400))
            a = [m.group(2).replace("<!--astro:end-->", "") for m in re.finditer(r"<astro-island([^>]*)>(.*?)</astro-island>", open(os.path.join(ad, "dist/index.html")).read(), re.S)]
            b = [m.group(2) for m in re.finditer(r"<bloodstro-island([^>]*)>(.*?)</bloodstro-island>", open(os.path.join(bd, "dist/index.html")).read(), re.S)]
            if len(a) != 3 or len(b) != 3:
                return False, "island count astro=%d ours=%d" % (len(a), len(b))
            # client:load Vue and Preact inner HTML byte-equal; client:only Vue keeps the slot templates
            ssr_ok = a[0] == b[0] and a[2] == b[2] and b[1] == a[1]
            if not ssr_ok:
                return False, "SSR mismatch:\nA0=%r\nB0=%r\nA2=%r\nB2=%r\nA1=%r\nB1=%r" % (a[0][0], b[0][0], a[2][0], b[2][0], a[1], b[1])
            ef = os.path.join(bd, "expected.json")
            exp = {"count": 3, "only": ["vc-Only"], "before": {"vc-Hi": "Hin1kidf"}, "ids": {"vc-Hi": ["n1", "n2"], "vc-Only": ["n1", "n2"]},
                   "slots": {".card p": "kid", ".card i": "f", ".pcard span": "pkid", ".pcard i": "pf"}}
            json.dump(exp, open(ef, "w"))
            nr = subprocess.run(["node", MOUNT_TEST, os.path.join(bd, "dist"), ef], env=dict(os.environ, JSDOM_DIR=JSDOM_DIR), capture_output=True, text=True, timeout=120)
            ok = nr.returncode == 0
            detail = (nr.stdout + nr.stderr)[-1200:]
            if ok:
                shutil.rmtree(ad, ignore_errors=True)
                shutil.rmtree(bd, ignore_errors=True)
            return ok, detail or "SSR byte-equal + jsdom mount/hydrate ok"
        t("framework slots: Vue and Preact default/named slots render in SSR like Astro and hydrate/mount on the client", "@astrojs/vue and @astrojs/preact render default + named <astro-slot> wrappers (unrendered slots stay templates); client:load hydrates, client:only mounts with slots",
          "island inner HTML byte-equal to the Astro twin; slots visible after jsdom hydration/mount; counters increment; no hydration warnings or errors", slots_frameworks)

        lib._cleanup(s, AREA, names)


def suites():
    return [FwSuite()]
