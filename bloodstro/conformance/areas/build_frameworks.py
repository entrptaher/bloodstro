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

        lib._cleanup(s, AREA, names)


def suites():
    return [FwSuite()]
