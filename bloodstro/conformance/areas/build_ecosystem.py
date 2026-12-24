"""Build/ecosystem: Astro integrations that ship static files and scripts, run against real Astro builds with the same
config: Partytown (`@astrojs/partytown` 2.1.9, `@qwik.dev/partytown` 1.0.6). The Astro twin gets its packages from a
node_modules directory in ~/.cache/bs-platform/ptn-nm (astro-compare's modules plus the integration, fetched with `npm pack`
once)."""
import filecmp, json
from lib import *
HERE_AREAS = os.path.dirname(os.path.abspath(__file__))
# Browser checks (Chromium) run only in the final visual phase: BS_VISUAL=1 (RESUME.md PHASES); without it they are not registered.
VISUAL = os.environ.get("BS_VISUAL") == "1"
import lib

SUSPECT = "islands/src/partytown.blood, islands/src/integration.blood (copy_vendor, vendor_text), cli/src/integrations.blood"
AREA = "build_ecosystem"
NM_DIR = os.path.expanduser("~/.cache/bs-platform/ptn-nm")

PAGE_BODY = ('<html><head><title>T</title></head><body><p>HOME</p>\n'
             '<script type="text/partytown">dataLayer.push({ event: "hello" })</script>\n</body></html>\n')


def ensure_nm():
    """node_modules for the Astro twin: astro-compare's modules plus @astrojs/partytown and @qwik.dev/partytown."""
    nm = os.path.join(NM_DIR, "node_modules")
    if os.path.exists(os.path.join(nm, "@astrojs", "partytown", "package.json")):
        return nm
    shutil.rmtree(NM_DIR, ignore_errors=True)
    os.makedirs(os.path.join(nm, "@astrojs"))
    os.makedirs(os.path.join(nm, "@qwik.dev"))
    src = ASTRO_DIR + "/node_modules"
    for e in os.listdir(src):
        if e != "@astrojs":
            os.symlink(os.path.join(src, e), os.path.join(nm, e))
    for e in os.listdir(os.path.join(src, "@astrojs")):
        os.symlink(os.path.join(src, "@astrojs", e), os.path.join(nm, "@astrojs", e))
    tmp = os.path.join(NM_DIR, "pack")
    os.makedirs(tmp)
    for pkg, dest in (("@astrojs/partytown@2.1.9", "@astrojs/partytown"), ("@qwik.dev/partytown@1.0.6", "@qwik.dev/partytown")):
        subprocess.run(["npm", "pack", pkg], cwd=tmp, capture_output=True, check=True, timeout=120)
        tgz = [f for f in os.listdir(tmp) if f.endswith(".tgz")][0]
        subprocess.run(["tar", "xzf", tgz], cwd=tmp, check=True)
        shutil.move(os.path.join(tmp, "package"), os.path.join(nm, dest))
        os.remove(os.path.join(tmp, tgz))
    shutil.rmtree(tmp, ignore_errors=True)
    return nm


def write_files(d, files):
    shutil.rmtree(d, ignore_errors=True)
    for rel, text in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)


def read(d, rel):
    p = os.path.join(d, rel)
    return open(p, errors="replace").read() if os.path.exists(p) else None


def tree(d):
    out = []
    for root, _, files in os.walk(d):
        for f in files:
            out.append(os.path.relpath(os.path.join(root, f), d))
    return sorted(out)


def head_inline(html):
    """Inline <head> scripts, router event names made equal (`astro:before-swap` / `bs:before-swap`, `newDocument`)."""
    head = re.search(r"<head>(.*?)</head>", html or "", re.S)
    out = []
    for m in re.finditer(r"<script>(.*?)</script>", head.group(1) if head else "", re.S):
        out.append(m.group(1).replace("astro:before-swap", "EV:before-swap").replace("bs:before-swap", "EV:before-swap")
                   .replace("e.newDocument", "e.NEWDOC").replace("e.detail.newDocument", "e.NEWDOC"))
    return out


BLOOD_CONFIG = """namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://fixture.test"
        output: .Static
        integrations: ["site.integrations.partytown"]
    }
}
"""

BLOOD_PARTYTOWN = """namespace site.integrations.partytown

pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) needs { std.sys.Fs } fails { std.sys.IoError, std.Malformed } {
    bloodstro.islands.partytown_setup(mut api, ["dataLayer.push"])?
}
"""

ASTRO_CONFIG = """import partytown from '@astrojs/partytown';
export default { devToolbar: { enabled: false }, integrations: [partytown({ config: { forward: ['dataLayer.push'] } })] };
"""


class EcosystemSuite:
    def __init__(self):
        self.site = Site("build-ecosystem", {}, output="static")
        self.mode = "preview"

    def rec(self, name, astro, expected, fn):
        try:
            ok, actual = fn()
        except Exception as e:  # noqa
            ok, actual = False, "exception: %r" % (e,)
        record(AREA, name, astro, expected, ok, actual, "fixture %s" % os.path.join(TMP, "be-*"), SUSPECT)

    def run(self):
        names = []

        def t(name, astro, expected, fn):
            names.append(name)
            self.rec(name, astro, expected, fn)

        # ---- Partytown
        nm = ensure_nm()
        ad = os.path.join(TMP, "be-astro-ptn")
        write_files(ad, {"astro.config.mjs": ASTRO_CONFIG, "package.json": '{"name":"twin","type":"module"}',
                         "src/pages/index.astro": "---\n---\n" + PAGE_BODY})
        os.symlink(nm, os.path.join(ad, "node_modules"))
        ar = subprocess.run(["node_modules/.bin/astro", "build"], cwd=ad, env=ENV, capture_output=True, text=True, timeout=300)
        bd = os.path.join(TMP, "be-blood-ptn")
        write_files(bd, {"bloodstro.config.blood": BLOOD_CONFIG, "integrations/partytown.blood": BLOOD_PARTYTOWN, "src/pages/index.bstro": PAGE_BODY})
        br = None
        for attempt in range(6):
            if attempt:
                time.sleep(4)
            br = subprocess.run([BIN, "build"], cwd=bd, env=ENV, capture_output=True, text=True, timeout=900)
            if br.returncode == 0 or "superseded" not in (br.stdout + br.stderr):
                break

        def built():
            return ar.returncode == 0 and br.returncode == 0, "astro rc=%d %s | ours rc=%d %s" % (ar.returncode, tail(ar.stderr, 200), br.returncode, tail(br.stdout + br.stderr, 400))

        def snippet():
            a, b = head_inline(read(ad, "dist/index.html")), head_inline(read(bd, "dist/index.html"))
            return built()[0] and len(a) == 1 and a == b, "astro=%d chars ours=%d chars; first diff at %s" % (
                len(a[0]) if a else -1, len(b[0]) if b else -1,
                next((i for i, (x, y) in enumerate(zip(a[0], b[0])) if x != y), "-") if a and b else "-")
        t("partytown: the head snippet carries the forward list and the vendored loader", "`@astrojs/partytown`: injectScript('head-inline', partytownSnippet({ lib, forward, debug }))",
          "one inline head script equal to Astro's (router event name aside)", snippet)

        def files():
            a = tree(os.path.join(ad, "dist", "~partytown"))
            b = [f for f in tree(os.path.join(bd, "dist", "~partytown")) if not f.endswith((".br", ".gz"))]  # precompressed copies are ours
            same = all(filecmp.cmp(os.path.join(ad, "dist/~partytown", f), os.path.join(bd, "dist/~partytown", f), shallow=False) for f in a if f in b)
            return built()[0] and a and a == b and same and "partytown.js" in a, "astro=%r ours=%r" % (a, b)
        t("partytown: the worker files are copied to /~partytown/ byte for byte", "`astro:build:done`: copyLibFiles into dist/~partytown",
          "the same file list and bytes as Astro's dist/~partytown", files)

        def userscript():
            a, b = read(ad, "dist/index.html") or "", read(bd, "dist/index.html") or ""
            tag = '<script type="text/partytown">dataLayer.push({ event: "hello" })</script>'
            return tag in a and tag in b, "astro=%s ours=%s" % (tag in a, tag in b)
        t("partytown: `<script type=\"text/partytown\">` is left as written", "Partytown runs scripts of that type in the worker; Astro does not rewrite them",
          "the tag appears verbatim in both pages", userscript)

        # ---- Alpine
        A_CFG = BLOOD_CONFIG.replace("site.integrations.partytown", "site.integrations.alpine").replace("output: .Static", "output: .Static\n        view_transitions: true")
        A_PAGE = ('<html><head><title>%s</title></head><body><nav><a href="%s">go</a></nav>\n'
                  '<div id="%s" x-data="{ n: %s }" x-bind:class="n > 0 ? \'on\' : \'off\'"><button x-on:click="n++">+</button><span x-text="n"></span></div></body></html>\n')
        ad2 = os.path.join(TMP, "be-blood-alpine")
        write_files(ad2, {"bloodstro.config.blood": A_CFG, "integrations/alpine.blood": "namespace site.integrations.alpine\n\npub fn config_setup(mut api: bloodstro.islands.IntegrationApi) needs { std.sys.Fs } fails { std.sys.IoError, std.Malformed } {\n    bloodstro.islands.alpine_setup(mut api)?\n}\n",
                          "src/pages/index.bstro": A_PAGE % ("one", "/two", "c1", "0"), "src/pages/two.bstro": A_PAGE % ("two", "/", "c2", "5")})
        abr = None
        for attempt in range(6):
            if attempt:
                time.sleep(4)
            abr = subprocess.run([BIN, "build"], cwd=ad2, env=ENV, capture_output=True, text=True, timeout=900)
            if abr.returncode == 0 or "superseded" not in (abr.stdout + abr.stderr):
                break

        def alpine_pages():
            h = read(ad2, "dist/index.html") or ""
            keep = 'x-data="{ n: 0 }"' in h and 'x-bind:class="n > 0 ? \'on\' : \'off\'"' in h.replace("&#39;", "\'") and 'x-on:click="n++"' in h
            src = re.findall(r'<script type="module" src="(/_bs/alpine\.[0-9a-f]+\.js)"></script>', h)
            vend = open("/home/ubuntu/dev/bloodstro/islands/vendor/alpine.min.js", "rb").read()
            same = bool(src) and os.path.exists(os.path.join(ad2, "dist", src[0].lstrip("/"))) and open(os.path.join(ad2, "dist", src[0].lstrip("/")), "rb").read() == vend
            return abr.returncode == 0 and keep and same, "rc=%d attrs verbatim=%s script=%s identical to alpinejs 3.17.6 cdn build=%s %s" % (abr.returncode, keep, src, same, tail(abr.stderr, 200))
        t("alpine: x-data attributes reach the page unchanged and the Alpine build is loaded as one module script", "@astrojs/alpinejs: attributes untouched, Alpine bundled into a page script",
          "the x-* attributes appear verbatim and /_bs/alpine.<hash>.js is the vendored alpinejs file", alpine_pages)

        def alpine_browser():
            if abr.returncode != 0:
                return False, "build failed: " + tail(abr.stderr, 300)
            port = next_port()
            f = open(os.path.join(ad2, "preview.log"), "w")
            p = subprocess.Popen([BIN, "preview", "--port", str(port)], cwd=ad2, env=ENV, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                for _ in range(100):
                    try:
                        socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                        break
                    except OSError:
                        time.sleep(0.1)
                py = os.path.join(HERE_AREAS, "..", "..", "islands", ".venv", "bin", "python")
                if not os.path.exists(py):
                    py = "/home/ubuntu/dev/bloodstro/islands/.venv/bin/python"
                r = subprocess.run([py, os.path.join(HERE_AREAS, "_alpine_browser.py"), "http://127.0.0.1:%d" % port], capture_output=True, text=True, timeout=120)
                out = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
            finally:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                    p.wait(8)
                except Exception:  # noqa
                    pass
            ok = out.get("first") == "1" and out.get("second") == "6" and out.get("class") == "on" and out.get("back") == "1" and out.get("errors") == []
            return ok, json.dumps(out)[:500]
        if VISUAL: t("alpine: x-data counters work on the first page, after a router navigation and after Back", "@astrojs/alpinejs: Alpine starts on every page of a view-transition site",
          "+1 on /, `x-text` 5 -> 6 and x-bind:class `on` on /two, +1 again on / after Back, no console errors", alpine_browser)
        # ---- extended hooks and the dev toolbar (one project with an island)
        DEMO_ISL = "/home/ubuntu/dev/bloodstro-demo/src/islands/"
        EXT_CFG = """namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://fixture.test"
        output: .Static
        integrations: ["site.integrations.ext"]
    }
}
"""
        EXT_MOD = """namespace site.integrations.ext

pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) {
    api.add_client_directive("ping", "integrations/ping.js")
    api.update_config("prefetch", "\\"hover\\"")
    api.add_dev_toolbar_app("hello", "Hello", "integrations/hello_app.js")
}
"""
        EXT_PAGE = ('---\nimport Counter from "../islands/Counter.bstro"\n---\n<html><head><title>T</title></head><body><h1>Ext</h1><img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=">\n'
                    '<Counter client:ping start={3} /></body></html>\n')
        ext_files = {"bloodstro.config.blood": EXT_CFG, "integrations/ext.blood": EXT_MOD,
                     "integrations/ping.js": "export default (start, options, element) => { element.setAttribute('data-pinged', '1'); start() }\n",
                     "integrations/hello_app.js": "const reg = () => window.bsToolbar.addApp({ id: 'hello', name: 'Hello', render(panel) { panel.textContent = 'hello from an integration' } });\nwindow.bsToolbar ? reg() : window.addEventListener('bs:toolbar-ready', reg);\n",
                     "src/pages/index.bstro": EXT_PAGE, "src/islands/Counter.bstro": open(DEMO_ISL + "Counter.bstro").read(),
                     "src/islands/Counter.island.blood": open(DEMO_ISL + "Counter.island.blood").read(), "src/styles/demo.css": ""}
        xd = os.path.join(TMP, "be-blood-ext")
        write_files(xd, ext_files)
        xr = None
        for attempt in range(6):
            if attempt:
                time.sleep(4)
            xr = subprocess.run([BIN, "build"], cwd=xd, env=ENV, capture_output=True, text=True, timeout=900)
            if xr.returncode == 0 or "superseded" not in (xr.stdout + xr.stderr):
                break

        def ext_hooks():
            h = read(xd, "dist/index.html") or ""
            dirs = [f for f in os.listdir(os.path.join(xd, "dist/_bs"))] if os.path.isdir(os.path.join(xd, "dist/_bs")) else []
            dj = [f for f in dirs if f.startswith("dir-ping.") and f.endswith(".js")]
            body = open(os.path.join(xd, "dist/_bs", dj[0])).read() if dj else ""
            ok = (xr.returncode == 0 and bool(dj) and "data-pinged" in body and "client:ping" in h and '<meta name="bs-prefetch" content="hover">' in h
                  and "bs-toolbar" not in h)
            return ok, "rc=%d directive files=%s client:ping in loader=%s prefetch meta=%s toolbar absent from the build=%s %s" % (
                xr.returncode, dj, "client:ping" in h, '<meta name="bs-prefetch" content="hover">' in h, "bs-toolbar" not in h, tail(xr.stderr, 300))
        t("hooks: add_client_directive and update_config show up in the build, the toolbar app does not", "`addClientDirective`, `updateConfig` in astro:config:setup; dev toolbar apps are dev only",
          "dist/_bs/dir-ping.<hash>.js exists and is listed in the island loader, `prefetch: hover` from update_config adds the prefetch meta, nothing of the toolbar in a build", ext_hooks)

        def page_ssr():
            d = os.path.join(TMP, "be-blood-ssr")
            write_files(d, {"bloodstro.config.blood": EXT_CFG.replace("ext", "ssr"), "src/pages/index.bstro": "<html><head><title>T</title></head><body><p>x</p></body></html>\n",
                            "integrations/ssr.css": "p { color: tomato }\n",
                            "integrations/ssr.blood": "namespace site.integrations.ssr\n\npub fn config_setup(mut api: bloodstro.islands.IntegrationApi) {\n    api.inject_script(.PageSsr, \"import \\\"./integrations/ssr.css\\\";\")\n}\n"})
            r = subprocess.run([BIN, "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            h = read(d, "dist/index.html") or ""
            m = re.search(r'<link rel="stylesheet" href="(/_bs/ssr\.[0-9a-f]+\.css)">', h)
            css = read(d, "dist" + m.group(1)) if m else ""
            ok = r.returncode == 0 and m is not None and "tomato" in (css or "") and "import" not in h
            if ok:
                shutil.rmtree(d, ignore_errors=True)
            return ok, "rc=%d link=%s css=%r %s" % (r.returncode, bool(m), (css or "")[:40], tail(r.stdout + r.stderr, 300))
        t("hooks: inject_script page-ssr stylesheet imports reach every page", "`injectScript('page-ssr', 'import \"./x.css\"')`: Astro imports it in every page; integrations use it for global stylesheets",
          "the page links the imported stylesheet; the import statement is not shipped to the browser", page_ssr)

        def toolbar():
            if xr.returncode != 0:
                return False, "build failed"
            port = next_port()
            f = open(os.path.join(xd, "dev.log"), "w")
            p = subprocess.Popen([BIN, "dev", "--port", str(port)], cwd=xd, env=ENV, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                up = False
                for _ in range(1500):
                    try:
                        socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                        up = True
                        break
                    except OSError:
                        time.sleep(0.2)
                py = os.path.join(HERE_AREAS, "..", "..", "islands", ".venv", "bin", "python")
                if not os.path.exists(py):
                    py = "/home/ubuntu/dev/bloodstro/islands/.venv/bin/python"
                r = subprocess.run([py, os.path.join(HERE_AREAS, "_toolbar_browser.py"), "http://127.0.0.1:%d" % port], capture_output=True, text=True, timeout=180)
                out = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
            finally:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                    p.wait(10)
                except Exception:  # noqa
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except Exception:
                        pass
            ok = (out.get("buttons") == ["inspect", "audit", "settings", "hello"] and out.get("islands") == ["Counter:true"]
                  and any("images without an alt" in a for a in out.get("audit", [])) and out.get("app") == "hello from an integration" and out.get("errors") == [])
            return ok, json.dumps(out)[:600]
        if VISUAL: t("dev toolbar: Inspect lists the islands, Audit flags an image without alt, an integration's app is added", "Astro dev toolbar: Inspect, Audit, Settings apps; `addDevToolbarApp` adds one",
          "buttons inspect/audit/settings/hello, the Counter island hydrated in Inspect, an `images without an alt` audit row, the app panel text, no console errors", toolbar)
        if os.path.exists(xd) and all(r["ok"] for r in RESULTS if r["area"] == AREA and r["name"].startswith(("hooks:", "dev toolbar"))):
            shutil.rmtree(xd, ignore_errors=True)

        # ---- Tailwind (Astro 7: @tailwindcss/vite; Bloodstro: the Tailwind CLI from the project's node_modules)
        def tailwind():
            tw_nm = os.path.expanduser("~/.cache/bs-platform/tw/node_modules")
            if not os.path.exists(os.path.join(tw_nm, "tailwindcss")):
                os.makedirs(os.path.dirname(tw_nm), exist_ok=True)
                open(os.path.join(os.path.dirname(tw_nm), "package.json"), "w").write('{"name":"tw","private":true,"type":"module"}')
                subprocess.run(["npm", "install", "@tailwindcss/cli@4", "tailwindcss@4", "@tailwindcss/vite@4", "--no-audit", "--no-fund"], cwd=os.path.dirname(tw_nm), capture_output=True, timeout=600)
            # Astro twin: astro-compare's node_modules plus the Tailwind packages
            anm = os.path.join(TMP, "be-tw-nm", "node_modules")
            if not os.path.exists(anm):
                os.makedirs(anm)
                for base in (ASTRO_DIR + "/node_modules", tw_nm):
                    for e in os.listdir(base):
                        if e.startswith("@"):
                            os.makedirs(os.path.join(anm, e), exist_ok=True)
                            for f in os.listdir(os.path.join(base, e)):
                                if not os.path.exists(os.path.join(anm, e, f)):
                                    os.symlink(os.path.join(base, e, f), os.path.join(anm, e, f))
                        elif not os.path.exists(os.path.join(anm, e)):
                            os.symlink(os.path.join(base, e), os.path.join(anm, e))
            page = '<html><head><title>T</title></head><body><p class="p-4 text-red-500">x</p></body></html>\n'
            ad = os.path.join(TMP, "be-astro-tw")
            write_files(ad, {"package.json": '{"name":"twin","type":"module"}',
                             "astro.config.mjs": "import tailwindcss from '@tailwindcss/vite';\nexport default { devToolbar: { enabled: false }, build: { inlineStylesheets: 'never' }, vite: { plugins: [tailwindcss()] } };\n",
                             "src/styles/global.css": '@import "tailwindcss";\n',
                             "src/pages/index.astro": '---\nimport "../styles/global.css";\n---\n' + page})
            os.symlink(anm, os.path.join(ad, "node_modules"))
            ar = subprocess.run(["node_modules/.bin/astro", "build"], cwd=ad, env=ENV, capture_output=True, text=True, timeout=300)
            bd = os.path.join(TMP, "be-blood-tw")
            write_files(bd, {"bloodstro.config.blood": BLOOD_CONFIG.replace("site.integrations.partytown", "site.integrations.tailwind"), "src/pages/index.bstro": '---\nimport "../styles/tailwind.out.css"\n---\n' + page})
            os.symlink(tw_nm, os.path.join(bd, "node_modules"))
            ra = subprocess.run([BIN, "add", "tailwind"], cwd=bd, env=ENV, capture_output=True, text=True, timeout=120)
            br = subprocess.run([BIN, "build"], cwd=bd, env=ENV, capture_output=True, text=True, timeout=900)

            def css_of(dist, html):
                css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
                for href in re.findall(r'<link rel="stylesheet" href="([^"]+)"', html):
                    css += read(dist, href.lstrip("/")) or ""
                return css

            def rule(css, cls):
                m = re.search(r"\." + re.escape(cls) + r"\{([^}]*)\}", css)
                return m.group(1) if m else None
            acss = css_of(os.path.join(ad, "dist"), read(ad, "dist/index.html") or "")
            bcss = css_of(os.path.join(bd, "dist"), read(bd, "dist/index.html") or "")
            ra_ok = ra.returncode == 0 and os.path.exists(os.path.join(bd, "integrations/tailwind.blood"))
            same = [(c, rule(acss, c), rule(bcss, c)) for c in ("p-4", "text-red-500")]
            ok = ar.returncode == 0 and br.returncode == 0 and ra_ok and all(a and a == b for _, a, b in same)
            if ok:
                shutil.rmtree(ad, ignore_errors=True)
                shutil.rmtree(bd, ignore_errors=True)
            return ok, "add rc=%d astro rc=%d ours rc=%d rules=%r %s %s" % (ra.returncode, ar.returncode, br.returncode, same, tail(ar.stderr, 150), tail(br.stdout + br.stderr, 300))
        t("tailwind: add tailwind, build, and the used utilities equal Astro's @tailwindcss/vite output", "`astro add tailwind`: @tailwindcss/vite compiles `@import \"tailwindcss\"` with the classes the pages use",
          "the .p-4 and .text-red-500 rules equal the Astro build's", tailwind)

        if all(r["ok"] for r in RESULTS if r["area"] == AREA and r["name"] in names):
            for dd in (ad, bd):
                shutil.rmtree(dd, ignore_errors=True)
        lib._cleanup(self.site, AREA, names)


def suites():
    return [EcosystemSuite()]
