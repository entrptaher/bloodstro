"""Build: Tailwind CSS 4 like Astro 7.5.3 + @tailwindcss/vite (docs.astro.build/en/guides/styling/#tailwind). A stylesheet
with `@import "tailwindcss"` imported by a page is compiled by the standalone tailwindcss binary (TAILWINDCSS env or
PATH). Oracle: an Astro twin built with @tailwindcss/vite (same Tailwind version) in a private dir."""
import glob, json, re
from lib import *
import lib

AREA = "build_tailwind"
SUSPECT = "cli/src/tailwind.blood (css_source), cli/src/gen.blood (side_effect_imports hook), cli/src/main.blood (prune_stale_assets)"
TW = os.environ.get("TAILWINDCSS", os.path.expanduser("~/.cache/bs-build/bin/tailwindcss"))
LC = os.environ.get("LIGHTNINGCSS", os.path.expanduser("~/.cache/bs-build/lcss/node_modules/lightningcss-cli/lightningcss"))  # npm lightningcss-cli
ASTRO_TW = os.path.expanduser("~/.cache/bs-build/astro-tw")   # node_modules: astro 7.5.3, @tailwindcss/vite, tailwindcss
CSS = '@import "tailwindcss";\n'
PAGE_BODY = '<h1 class="text-3xl font-bold underline">Hi</h1><p class="mt-4 text-sky-500 hover:text-sky-700 md:flex">x</p>'
BS_PAGE = '---\nimport "../styles/global.css"\n---\n<html><head><title>t</title></head><body>%s</body></html>\n' % PAGE_BODY
ASTRO_PAGE = BS_PAGE.replace("<html>", "<html>")


def _npm_install(root, pkgs, probe):
    if os.path.exists(os.path.join(root, "node_modules", probe)):
        return
    os.makedirs(root, exist_ok=True)
    open(os.path.join(root, "package.json"), "w").write('{"name":"bs-tw-deps","private":true}\n')
    r = subprocess.run(["npm", "install", "--no-audit", "--no-fund", "--loglevel=error"] + pkgs, cwd=root, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError("npm install %s in %s failed: %s" % (" ".join(pkgs), root, r.stderr[-400:]))


def ensure_deps():
    """Installs what the area needs into ~/.cache/bs-build once (later runs reuse it): the standalone tailwindcss binary
    (same version as the twin's tailwindcss), lightningcss-cli, and the Astro twin packages."""
    _npm_install(ASTRO_TW, ["astro@7.5.3", "@tailwindcss/vite@^4", "tailwindcss@^4"], os.path.join("@tailwindcss", "vite"))
    _npm_install(os.path.dirname(os.path.dirname(os.path.dirname(LC))), ["lightningcss-cli"], os.path.join("lightningcss-cli", "lightningcss"))
    if not os.path.exists(TW):
        ver = json.load(open(os.path.join(ASTRO_TW, "node_modules", "tailwindcss", "package.json")))["version"]
        arch = {"x86_64": "x64", "aarch64": "arm64"}.get(os.uname().machine, "x64")
        url = "https://github.com/tailwindlabs/tailwindcss/releases/download/v%s/tailwindcss-linux-%s" % (ver, arch)
        os.makedirs(os.path.dirname(TW), exist_ok=True)
        tmp = TW + ".part"
        r = subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", tmp, url], capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            raise RuntimeError("download %s failed: %s" % (url, r.stderr[-300:]))
        os.chmod(tmp, 0o755)
        os.replace(tmp, TW)


def rules(css):
    """{selector: body} for top-level and @media/@layer-nested simple rules (minified CSS)."""
    out = {}
    for m in re.finditer(r'([^{}@;]+)\{([^{}]*)\}', css):
        out[m.group(1).strip()] = m.group(2)
    return out


def utility_selectors(css):
    return sorted(set(s for s in rules(css) if s.startswith(".")))


def astro_twin():
    """Builds the Astro twin once; returns its CSS text or raises with the setup hint."""
    nm = os.path.join(ASTRO_TW, "node_modules")
    if not os.path.isdir(os.path.join(nm, "@tailwindcss", "vite")):
        raise RuntimeError("Astro twin missing: create %s with package.json {astro 7.5.3, @tailwindcss/vite ^4, tailwindcss ^4} and run npm install" % ASTRO_TW)
    d = os.path.join(TMP, "build-tailwind-astro")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "src/pages"))
    os.makedirs(os.path.join(d, "src/styles"))
    link_node_modules(nm, os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"tw-twin","type":"module","private":true}\n')
    open(os.path.join(d, "astro.config.mjs"), "w").write('import { defineConfig } from "astro/config";\nimport tailwindcss from "@tailwindcss/vite";\nexport default defineConfig({ vite: { plugins: [tailwindcss()] } });\n')
    open(os.path.join(d, "src/styles/global.css"), "w").write(CSS)
    open(os.path.join(d, "src/pages/index.astro"), "w").write(ASTRO_PAGE)
    r = subprocess.run([os.path.join(nm, ".bin", "astro"), "build"], cwd=d, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError("astro build failed: " + r.stderr[-400:])
    css = open(glob.glob(os.path.join(d, "dist/_astro/*.css"))[0]).read()
    shutil.rmtree(d, ignore_errors=True)
    return css


class TwSuite:
    def __init__(self):
        self.site = Site("build-tailwind", {"src/styles/global.css": CSS, "src/pages/index.bstro": BS_PAGE}, output="static")
        self.mode = "preview"

    def run(self):
        ensure_deps()
        s = self.site
        s.generate()
        d = s.dir
        env = dict(ENV, TAILWINDCSS=TW)
        names = []

        def t(name, astro, expected, fn):
            names.append(name)
            try:
                ok, actual = fn()
            except Exception as e:  # noqa
                ok, actual = False, "exception: %r" % (e,)
            record(AREA, name, astro, expected, ok, actual, "fixture %s" % d, SUSPECT)

        def build(e=env):
            return subprocess.run([BIN, "build"], cwd=d, env=e, capture_output=True, text=True, timeout=900)

        def page_css():
            html = open(os.path.join(d, "dist", "index.html")).read()
            hrefs = re.findall(r'<link rel="stylesheet" href="(/_bs/[^"]+\.css)"', html)
            return hrefs, "".join(open(os.path.join(d, "dist", h.lstrip("/"))).read() for h in hrefs)

        cache = {}

        def against_astro():
            r = build()
            if r.returncode != 0:
                return False, tail(r.stderr, 400)
            hrefs, css = page_css()
            a = astro_twin()
            cache["first"] = css
            used = [".text-3xl", ".font-bold", ".underline", ".mt-4", ".text-sky-500", ".hover\\:text-sky-700:hover", ".md\\:flex"]
            ra, rb = rules(a), rules(css)
            bad = [u for u in used if ra.get(u) is None or ra.get(u) != rb.get(u)]
            # every utility we emit is one Astro emits too (Astro may find a few more words in files it scans)
            extra = sorted(set(utility_selectors(css)) - set(utility_selectors(a)))
            ok = len(hrefs) == 1 and not bad and not extra and "@layer theme" in css and "@layer base" in css
            return ok, "hrefs=%s differing=%s (astro %r / ours %r) extra=%s" % (hrefs, bad, [ra.get(u) for u in bad][:2], [rb.get(u) for u in bad][:2], extra[:10])
        t("utilities used by the page match Astro + @tailwindcss/vite", "Astro 7.5.3 + @tailwindcss/vite: the imported stylesheet becomes one /_astro/*.css with theme, base and the used utilities",
          "one linked stylesheet; rules for text-3xl, font-bold, underline, mt-4, text-sky-500, hover:, md: equal Astro's; no utility Astro lacks", against_astro)

        def stable():
            r = build()
            _, css = page_css()
            return r.returncode == 0 and css == cache.get("first"), "rebuild same css=%s rc=%d len %d/%d" % (css == cache.get("first"), r.returncode, len(css), len(cache.get("first", "")))
        t("a rebuild does not scan its own output or generated code", "Tailwind source detection sees the project, not build output",
          "second build gives the same CSS bytes (dist/ and .bloodstro are excluded from the scan)", stable)

        def class_change():
            p = os.path.join(d, "src/pages/index.bstro")
            open(p, "w").write(BS_PAGE.replace("text-3xl", "text-5xl"))
            r = build()
            open(p, "w").write(BS_PAGE)
            _, css = page_css()
            files = sorted(os.path.basename(f) for f in glob.glob(os.path.join(d, "dist/_bs/*.css")))
            ok = r.returncode == 0 and ".text-5xl" in rules(css) and ".text-3xl" not in rules(css) and len(files) == 1
            return ok, "rc=%d text-5xl=%s text-3xl=%s css files=%s" % (r.returncode, ".text-5xl" in rules(css), ".text-3xl" in rules(css), files)
        t("a changed class list changes the CSS; dist has only the current stylesheet", "Astro rebuilds the stylesheet for the classes in use; dist/_astro holds only current assets",
          ".text-5xl present, .text-3xl gone, exactly one .css in dist/_bs", class_change)

        def exact():
            if not os.path.exists(LC):
                return False, "lightningcss binary missing: %s (npm install lightningcss-cli, or set LIGHTNINGCSS)" % LC
            r = build(dict(env, LIGHTNINGCSS=LC))
            if r.returncode != 0:
                return False, tail(r.stderr, 400)
            hrefs, css = page_css()
            a = astro_twin()
            # Astro's source detection scans more files (more candidates), so the files differ in length and in the
            # custom-property lists (theme variables, @property fallbacks); every other rule both have must be written
            # the same (prefixed copies, media ranges). minify_css drops the space after commas in values (compiler
            # side, also normalized by demo_frameworks), so that is normalized here too.
            norm = lambda x: re.sub(r",\s+", ",", x)
            ra, rb = rules(a), rules(css)
            common = sorted(k for k in set(ra) & set(rb) if not ra[k].startswith("--"))
            bad = [k for k in common if norm(ra[k]) != norm(rb[k])]
            ok = (len(hrefs) == 1 and len(common) > 40 and not bad and "(min-width:" not in css and "(width>=48rem)" in css
                  and "abbr:where([title]){text-decoration:underline dotted}" in css)
            return ok, "%d common rules, differing %s (astro %r / ours %r)" % (len(common), bad[:3], [ra[k] for k in bad[:2]], [rb[k] for k in bad[:2]])
        t("with the lightningcss binary every rule is written like Astro's", "Vite minifies Astro's CSS with Lightning CSS and no browser targets: no `-webkit-text-decoration` copy, `(width>=48rem)` ranges",
          "LIGHTNINGCSS set: each rule present in both stylesheets has the same body as in Astro's /_astro/*.css, media ranges as (width>=48rem)", exact)

        def missing():
            e = dict(ENV)
            e.pop("TAILWINDCSS", None)
            e["PATH"] = ":".join(p for p in e["PATH"].split(":") if not os.path.exists(os.path.join(p, "tailwindcss")))
            r = build(e)
            ok = r.returncode != 0 and "src/styles/global.css" in r.stderr and "TAILWINDCSS" in r.stderr and "github.com/tailwindlabs/tailwindcss/releases" in r.stderr
            return ok, "rc=%d %s" % (r.returncode, r.stderr[-300:])
        t("without the tailwindcss binary the build fails with an install hint", "Bloodstro shells out to the standalone binary (round 5 rule: optional tools fail clearly)",
          "non-zero exit naming src/styles/global.css, the TAILWINDCSS variable and the release URL", missing)

        lib._cleanup(s, AREA, names)


def suites():
    return [TwSuite()]
