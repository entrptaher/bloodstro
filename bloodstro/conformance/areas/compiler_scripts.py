"""Compiler: hoisted `<script>` bundling. Astro 7.5.3 bundles every page script with Vite: relative imports are resolved,
`lang="ts"` is compiled, `?raw`/`?url` imports work, modules shared by pages go to shared chunks, output is minified.
Oracle: the built scripts are run in node as ES modules and must print exactly what the unbundled sources print."""
import glob, json, os, re, shutil, subprocess, tempfile
from lib import *
import _cmp

SUSPECT = "cli/src/jsbundle.blood, jslex.blood, gen.blood (script pass)"

_es = shutil.which("esbuild") or next(iter(glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/esbuild/bin/esbuild"))), "")
if _es:
    os.environ["ESBUILD"] = _es
    ENV["ESBUILD"] = _es

LIB = 'export const n = 2\nexport function twice(x) { return x * n }\nexport default "D"\n'


def page(script, attrs=""):
    return "<html><head><title>t</title></head><body><p>x</p>\n<script%s>\n%s\n</script></body></html>\n" % (attrs, script)


FILES = {
    "src/scripts/lib.js": LIB,
    "src/scripts/t.txt": "hello\n",
    "src/scripts/i.svg": "<svg xmlns='http://www.w3.org/2000/svg'/>\n",
    "src/scripts/s.css": "body { color: red }\n",
    "src/scripts/inline.css": "/* c */\n.a { color: red; padding: 0 10px; }\n.b { margin: 1px 2px; }\n",
    "src/pages/a.bstro": page('import { twice } from "../scripts/lib.js"\n// comment\nconsole.log("a", twice(4))'),
    "src/pages/b.bstro": page('import lib, { n } from "../scripts/lib.js"\nconsole.log("b", lib, n)'),
    "src/pages/c.bstro": page('console.log("c")'),
    "src/pages/d.bstro": page('import { twice } from "../scripts/lib.js"\nconst x: number = twice(5)\nconsole.log("d", x)', ' lang="ts"'),
    "src/pages/e.bstro": page('import txt from "../scripts/t.txt?raw"\nimport u from "../scripts/i.svg?url"\nconsole.log("e", txt.trim(), u.startsWith("/_bs/i."))'),
    "src/pages/f.bstro": page('import "../scripts/s.css"\nconsole.log("f")'),
    "src/pages/g.bstro": page('import css from "../scripts/inline.css?inline"\nconsole.log("g", css)'),
}
EXPECT = {"a": "a 8", "b": "b D 2", "c": "c", "d": "d 10", "e": "e hello true", "f": "f", "g": "g .a{color:red;padding:0 10px}.b{margin:1px 2px}"}


def fetch_tree(site, html, root):
    """Download the page's module scripts and everything they import (relative) into root/_bs."""
    todo = re.findall(r'<script type="module" src="([^"]+)"', html)
    seen, entry = set(), todo[:]
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        r = site.get(u)
        if r.status != 200:
            raise RuntimeError("%s -> %d" % (u, r.status))
        p = os.path.join(root, u.lstrip("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(r.body)
        for m in re.findall(r'(?:from|import)\s*"(\./[^"]+)"', r.text):
            todo.append("/_bs/" + m[2:])
    return [os.path.join(root, e.lstrip("/")) for e in entry], seen


def run_page(site, name):
    html = site.get("/%s/" % name).text
    root = tempfile.mkdtemp(prefix="cscr")
    try:
        open(os.path.join(root, "package.json"), "w").write('{"type":"module"}')
        entries, seen = fetch_tree(site, html, root)
        out = ""
        for e in entries:
            r = subprocess.run(["node", e], capture_output=True, text=True, timeout=30)
            out += r.stdout + r.stderr
        return out.strip(), html, seen, root
    finally:
        shutil.rmtree(root, ignore_errors=True)


def suites():
    site = Site("cscripts", FILES, output="static")
    su = Suite(site, "compiler_scripts", SUSPECT)

    for name in "abcdefg":
        def fn(s, name=name):
            if name == "d" and not _es:
                return False, "esbuild not installed: cannot compile TypeScript"
            out, html, seen, _ = run_page(s, name)
            if name == "g" and re.search(r'<link[^>]+inline', html):
                return False, "?inline css leaked into a stylesheet link: " + html[:300]
            return out == EXPECT[name], out[:200]
        what = {"a": "relative import of a named export", "b": "default and named import", "c": "plain script",
                "d": 'lang="ts" with a relative import', "e": "?raw and ?url imports", "f": "css import from a script",
                "g": "?inline css import returns css text without a stylesheet link"}[name]
        su.t("script %s: %s" % (name, what), "docs.astro.build/en/guides/client-side-scripts#script-processing",
             "prints %r like the unbundled source" % EXPECT[name], fn)

    def shared(s):
        a = run_page(s, "a")
        b = run_page(s, "b")
        ha, hb = a[1], b[1]
        pre = re.findall(r'rel="modulepreload" href="([^"]+)"', ha)
        ok = len(pre) >= 2 and set(pre) & set(re.findall(r'rel="modulepreload" href="([^"]+)"', hb))
        # lib.js (`twice`) lives in exactly one chunk
        copies = 0
        for u in a[2] | b[2]:
            if "function twice" in s.get(u).text:
                copies += 1
        return bool(ok) and copies == 1, "preloads a=%s b=%s lib copies=%d" % (pre, re.findall(r'rel="modulepreload" href="([^"]+)"', hb), copies)
    su.t("modules shared by two pages go to one shared chunk (modulepreload)", "Vite/Rollup manualChunks shared chunks",
         "both pages preload the same chunk that holds lib.js once", shared)

    def css_import(s):
        h = s.get("/f/").text
        m = re.search(r'href="(/_bs/[^"]+\.css)"', h)
        css = s.get(m.group(1)).text if m else re.sub(r".*<style>(.*?)</style>.*", r"\1", h, flags=re.S)
        return "color:red" in css, css[:80]
    su.t("a stylesheet imported from a script reaches the page", "Vite: CSS imported from a hoisted script is emitted as a page stylesheet",
         "body{color:red} in the page CSS", css_import)

    def minified(s):
        r = s.get("/c/").text
        src = re.search(r'src="([^"]+\.js)"', r).group(1)
        t = s.get(src).text
        return t.strip() == 'console.log("c")', t[:100]
    su.t("script output is minified and has no module registry when it has no imports", "Vite build.minify",
         'console.log("c")', minified)

    return _cmp.pin_ports([su]) + [EnvClient("static"), EnvClient("server")]


ENV_CFG = ("        env_schema: [\n"
           "            bloodstro.rt.env.Field { name: \"SITE_NAME\", context: \"client\", default: .Some(\"Notes\") },\n"
           "            bloodstro.rt.env.Field { name: \"LIMIT\", kind: .Int, context: \"client\", default: .Some(\"7\") },\n"
           "            bloodstro.rt.env.Field { name: \"SECRET_KEY\", access: \"secret\", optional: true },\n"
           "        ]")


class EnvClient:
    """`import { SITE_NAME } from "astro:env/client"` in a bundled script gets the public client values (Astro
    astro:env/client); importing astro:env/server from a client script is a build error (Astro ServerOnlyModule)."""
    def __init__(self, output):
        self.output = output
        pg = page('import { SITE_NAME, LIMIT } from "astro:env/client"\nconsole.log("env", SITE_NAME, LIMIT + 1)')
        self.site = Site("cenv-" + output, {"src/pages/index.bstro": pg}, output=output, config_extra=ENV_CFG)
        bad = page('import { SECRET_KEY } from "astro:env/server"\nconsole.log(SECRET_KEY)')
        self.bad = Site("cenv-bad", {"src/pages/index.bstro": bad}, output="static", config_extra=ENV_CFG)

    def run(self):
        built = self.site.build()
        out = ""
        if built and self.site.start():
            try:
                h = self.site.get("/").text
                env_url = re.search(r'<script src="([^"]*env-client\.js)"></script>', h)
                env_js = self.site.get(env_url.group(1)).text if env_url else ""
                root = tempfile.mkdtemp(prefix="cenv")
                try:
                    open(os.path.join(root, "package.json"), "w").write('{"type":"module"}')
                    entries, _ = fetch_tree(self.site, h, root)
                    open(os.path.join(root, "env.cjs"), "w").write(env_js)
                    r = subprocess.run(["node", "-e", "require('./env.cjs'); import(%s)" % json.dumps(entries[0])], cwd=root, capture_output=True, text=True, timeout=30)
                    out = (r.stdout + r.stderr).strip()
                finally:
                    shutil.rmtree(root, ignore_errors=True)
            finally:
                self.site.stop()
        ok = built and out == "env Notes 8"
        record("compiler_scripts", "astro:env/client in a bundled script (%s output)" % self.output,
               "docs.astro.build/en/guides/environment-variables/#type-safe-environment-variables (client public fields)",
               "the script prints the public client values: env Notes 8", ok, "built=%s out=%r %s" % (built, out[:200], "" if built else tail(self.site.build_log, 300)), "", SUSPECT)
        bb = self.bad.build()
        ok2 = (not bb) and 'The "astro:env/server" module is only available server-side.' in self.bad.build_log
        record("compiler_scripts", "a client script importing astro:env/server fails the build", "Astro ServerOnlyModule error",
               "build fails with Astro's message", ok2, tail(self.bad.build_log, 300), "", SUSPECT)
