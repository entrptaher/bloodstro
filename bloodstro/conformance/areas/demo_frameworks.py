"""Demo: framework shell-outs. `/react` mounts a React counter (`RCounter.tsx`) with `client:only="react"` (bundled by
esbuild from the project's node_modules); `/tailwind` imports a stylesheet with `@import "tailwindcss"` (compiled by the
standalone tailwindcss binary). The pages live in bloodstro-demo/frameworks/ and are copied into a separate workspace
(~/.cache/bs-demo/demo-fw), so the main demo build needs neither node_modules nor the binary. The twin is a separate Astro
7.5.3 project (~/.cache/bs-demo/astro-fw: @astrojs/react, @tailwindcss/vite, astro-compare/frameworks-twin/setup.sh) whose
node_modules (the same react) and tailwindcss version (the binary's) the Bloodstro side uses too.
Compared without a browser: page text and head, the client:only island (empty, react, props), the shipped React bundle, and
the Tailwind CSS rule for rule (tailwindcss + lightningcss on both sides). In Chromium (BS_VISUAL=1): the counter mounts at 3 and counts, the utilities' computed styles."""
import glob, html, json, os, re, shutil, subprocess
import lib
from lib import *
import _demo

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC_ONLY = "docs.astro.build/en/reference/directives-reference/#clientonly"
DOC_TW = "docs.astro.build/en/guides/styling/#tailwind"
TWIN = os.path.join(_demo.WS, "astro-fw")
FW = os.path.join(_demo.DEV, "bloodstro-demo", "frameworks")
TW_BIN = os.environ.get("TAILWINDCSS") or os.path.join(_demo.WS, "bin", "tailwindcss")
lib.ENV["TAILWINDCSS"] = TW_BIN
# Tailwind's output through lightningcss like Vite's CSS minify in the Astro build (cli/src/tailwind.blood, 8fa74e5)
LCSS = os.environ.get("LIGHTNINGCSS") or os.path.join(_demo.WS, "lcss", "node_modules", "lightningcss-cli", "lightningcss")
lib.ENV["LIGHTNINGCSS"] = LCSS
SETUP = "run astro-compare/frameworks-twin/setup.sh"


class FrameworksDemo(_demo.DemoSite):
    """The demo plus bloodstro-demo/frameworks/{pages,components,styles}, with the twin's node_modules."""
    def __init__(self):
        super().__init__("demo-fw")

    def generate(self):
        super().generate()
        for d in ("pages", "components", "styles"):
            subprocess.run(["rsync", "-a", os.path.join(self.dir, "frameworks", d) + "/", os.path.join(self.dir, "src", d) + "/"], check=True)
        nm = os.path.join(self.dir, "node_modules")
        if not os.path.lexists(nm):
            os.symlink(os.path.join(TWIN, "node_modules"), nm)

    def build(self):
        if not os.path.exists(os.path.join(TWIN, "node_modules", "react")) or not os.access(TW_BIN, os.X_OK) or not os.access(LCSS, os.X_OK):
            self.build_ok, self.build_log = False, "missing %s/node_modules/react, %s or %s: %s" % (TWIN, TW_BIN, LCSS, SETUP)
            return False
        return super().build()


class FrameworksTwin:
    """The React + Tailwind Astro project; layout, components, styles and public are refreshed from astro-compare."""
    def __init__(self):
        self.built, self.log = None, ""
        self.dist = os.path.join(TWIN, "dist")

    def build(self):
        if self.built is not None:
            return self.built
        if not os.path.exists(os.path.join(TWIN, "node_modules", "@astrojs", "react")):
            self.built, self.log = False, "missing %s: %s" % (TWIN, SETUP)
            return False
        src = _demo.DEV + "/astro-compare"
        for d in ("layouts", "components", "styles", "data"):
            subprocess.run(["rsync", "-a", "%s/src/%s/" % (src, d), os.path.join(TWIN, "src", d) + "/"], check=True)
        subprocess.run(["rsync", "-a", "--delete", src + "/public/", os.path.join(TWIN, "public") + "/"], check=True)
        subprocess.run(["rsync", "-a", src + "/frameworks-twin/astro.config.mjs", TWIN + "/"], check=True)
        subprocess.run(["rsync", "-a", src + "/frameworks-twin/src/", os.path.join(TWIN, "src") + "/"], check=True)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=TWIN, env=ENV, capture_output=True, text=True, timeout=600)
        self.log, self.built = r.stdout + r.stderr, r.returncode == 0
        return self.built

    def page(self, path):
        p = os.path.join(self.dist, path.strip("/"), "index.html")
        return open(p).read() if os.path.exists(p) else None


def island(h, tag):
    """The first island element in <main>: (attributes, inner HTML)."""
    m = re.search(r"<%s\b([^>]*)>(.*?)</%s>" % (tag, tag), re.search(r"<main[^>]*>(.*)</main>", h, re.S).group(1), re.S)
    return (dict((k, html.unescape(v)) for k, v in re.findall(r'([\w-]+)="([^"]*)"', m.group(1))), m.group(2)) if m else ({}, None)


def astro_props(s):
    """Astro's island props encoding: {"k": [0, value]} for plain values."""
    return {k: v[1] if isinstance(v, list) and len(v) == 2 and v[0] == 0 else v for k, v in json.loads(s).items()}


def css_rules(css):
    """Leaf rules as (enclosing at-rules + selector, declarations), comments dropped: `@layer x{@media y{.a{..}}}` gives
    ("@layer x / @media y / .a", ".."). Statements without a block (`@layer a,b;`) count as rules with no body."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, stack, buf = [], [], ""
    for ch in css:
        if ch == "{":
            stack.append(buf.strip()); buf = ""
        elif ch == "}":
            if stack:
                pre = stack.pop()
                if buf.strip() or not pre.startswith("@"):
                    out.append((" / ".join(stack + [pre]), buf.strip()))
            buf = ""
        elif ch == ";" and buf.strip().startswith("@"):
            out.append((" / ".join(stack + [buf.strip()]), "")); buf = ""
        else:
            buf += ch
    return out


def tw_norm(css):
    """Our page CSS minifier (minify_css) drops the spaces after commas in values (`a, b` -> `a,b`); Tailwind's output
    through lightningcss keeps them. That is the only normalization: every rule, at-rule and declaration must be equal."""
    return re.sub(r",\s+", ",", css).strip()


def brotli_len(path):
    r = subprocess.run(["brotli", "-c", path], capture_output=True)
    return len(r.stdout) if r.returncode == 0 else os.path.getsize(path)


def suites():
    s = FrameworksDemo()
    tw = FrameworksTwin()
    su = Suite(s, "demo_frameworks", "bloodstro-demo/frameworks, cli/src/fwbundle.blood (esbuild), cli/src/tailwind.blood, islands loader")

    def twin(path):
        return tw.page(path) if tw.build() else None

    def texts(path):
        def f(site):
            a, b = site.get(path).text, twin(path)
            if b is None:
                return False, "frameworks twin did not build: " + tail(tw.log)
            ta, tb = _demo.main_text(a), _demo.main_text(b)
            return ta == tb and _demo.head_fields(a) == _demo.head_fields(b), "ours=%r | astro=%r" % (ta[:200], tb[:200])
        return f
    su.t("/react: page text and head fields equal Astro's", DOC_ONLY, "equal <main> text, title, description, canonical", texts("/react"))

    def only(site):
        b = twin("/react")
        if b is None:
            return False, "frameworks twin did not build"
        (ea, ia), (eb, ib) = island(site.get("/react").text, "bloodstro-island"), island(b, "astro-island")
        pa = json.loads(ea.get("props", "{}"))
        pb = astro_props(eb.get("props", "{}"))
        opts = json.loads(eb.get("opts", "{}"))
        ok = ia == "" and ib == "" and ea.get("client") == eb.get("client") == "only" and ea.get("framework") == opts.get("value") == "react" \
            and pa == pb == {"start": 3} and ea.get("component-url", "").endswith(".js")
        return ok, "ours=%r inner=%r | astro=%r inner=%r" % (ea, ia, eb, ib)
    su.t("client:only=\"react\": an empty island with framework react and props {start: 3}, like <astro-island client=\"only\">", DOC_ONLY,
         "no server markup inside the island on both; same props", only)

    def bundle(site):
        ea, _ = island(site.get("/react").text, "bloodstro-island")
        url = ea.get("component-url", "")
        r = site.get(url) if url else None
        if r is None or r.status != 200:
            return False, "component-url %r not served" % url
        js = r.text
        # a production React (no development warnings) with the component's markup and a default export (the mount entry)
        ok = "react.transitional.element" in js and "Increment" in js and re.search(r"export\s*\{[^}]*\bas default\b|export default", js) is not None \
            and "development" not in js
        ours = brotli_len(os.path.join(s.dir, "dist", url.lstrip("/")))
        theirs = sum(brotli_len(f) for f in glob.glob(os.path.join(tw.dist, "_astro", "*.js")) if "ClientRouter" not in os.path.basename(f)) if tw.build() else -1
        return ok, "bundle %s: %d B br, react production=%s; Astro component+renderer+react chunks %d B br" % (url, ours, ok, theirs)
    su.t("the React bundle is served from component-url: production React, the component, a default export", DOC_ONLY,
         "200; react.transitional.element present; no development build; default export", bundle)

    su.t("/tailwind: page text and head fields equal Astro's", DOC_TW, "equal <main> text, title, description, canonical", texts("/tailwind"))

    def tw_css(site):
        b = twin("/tailwind")
        if b is None:
            return False, "frameworks twin did not build"
        sheets = lambda h: re.findall(r'<link rel="stylesheet" href="([^"]+)"', h)
        ours = "".join(site.get(u).text for u in sheets(site.get("/tailwind").text))
        tcss = next((c for c in (open(os.path.join(tw.dist, u.lstrip("/"))).read() for u in sheets(b)) if "/*! tailwindcss v" in c), "")
        if not tcss:
            return False, "no Tailwind stylesheet on Astro's /tailwind"
        # the page bundle is global.css + Tailwind + demo.css minified together (the banner comment is dropped): Astro's
        # Tailwind rules must appear in it as one run, in order
        ra, rb = css_rules(tw_norm(ours)), css_rules(tw_norm(tcss))
        n, i = len(rb), next((k for k in range(len(ra)) if ra[k:k + 1] == rb[:1]), -1)
        run = ra[i:i + n] if i >= 0 else []
        sel = lambda rs: sorted(p.split(" / ")[-1] for p, _ in rs if p.split(" / ")[-1].startswith("."))
        on_react = any("@layer utilities" in site.get(u).text for u in sheets(site.get("/react").text))
        want = [".text-3xl", ".font-bold", ".rounded-lg", ".sm\\:grid-cols-3", ".hover\\:bg-red-900\\/40"]
        miss = [w for w in want if not any(p == w or p.startswith(w + ":") for p in sel(run))]
        ok = n > 0 and run == rb and not miss and not on_react
        diff = [x for x in run if x not in rb][:3] + [("ASTRO",)] + [x for x in rb if x not in run][:3]
        return ok, "Astro %d Tailwind rules, found as a run in ours=%s (at rule %d), utilities %d, missing %s, Tailwind on /react=%s, diff %r" % (
            n, run == rb, i, len(sel(run)), miss, on_react, diff)
    su.t("the Tailwind CSS equals @tailwindcss/vite's rule for rule (same tailwindcss version), only on /tailwind", DOC_TW,
         "same rules and utilities (.text-3xl, .font-bold, .sm:grid-cols-3, hover:); no Tailwind CSS on /react", tw_css)

    def same_component(site):
        a = open(os.path.join(FW, "components", "RCounter.tsx")).read()
        b = open(os.path.join(_demo.DEV, "astro-compare", "frameworks-twin", "src", "components", "RCounter.tsx")).read()
        return a == b, "RCounter.tsx equal on both sides: %s" % (a == b)
    su.t("both twins use the same RCounter.tsx", "", "byte-equal component files", same_component)

    def browser(site):
        out = {}
        st = _demo.StaticServer(tw.dist, _demo.PORTS[1]) if tw.build() else None
        try:
            for name, url in (("bloodstro", "http://127.0.0.1:%d" % site.port), ("astro", "http://127.0.0.1:%d" % _demo.PORTS[1])):
                r = subprocess.run([PY, os.path.join(HERE, "_demo_frameworks_browser.py"), url], capture_output=True, text=True, timeout=180)
                out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        finally:
            if st:
                st.stop()
        a, b = out.get("bloodstro", {}), out.get("astro", {})
        ok = all((v.get("start"), v.get("after_inc"), v.get("after_dec")) == ("3", "5", "4") and not v.get("errors") for v in (a, b)) \
            and a.get("tailwind") and a.get("tailwind") == b.get("tailwind") and a["tailwind"]["cols"] == 3
        return ok, json.dumps(out)
    _demo.browser_t(su, "Chromium: the React counter mounts at 3 and counts; the Tailwind utilities compute the same styles as on Astro",
                    DOC_ONLY, "3 -> 5 -> 4 on both, no page errors; equal computed styles, 3 grid columns at 1280 px", browser)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
