"""Compiler: `build.inlineStylesheets` always | auto | never (docs/PARITY_PLAN.md L136), diffed against real Astro 7.5.3 builds of
the same project. Per page we compare the form of the stylesheet: inlined `<style>` or linked `<link rel=stylesheet>`.
`auto` decides per stylesheet by size (assetsInlineLimit 4096 B). Astro measures the whole imported file, Bloodstro the
rules a page can match (pruned), so a big sheet of which a page uses a few rules is the one documented difference
(Bloodstro inlines the small pruned remainder: fewer bytes and requests; SCOREBOARD rows 8-10)."""
import os, re, shutil, types
from lib import *
from _twin import astro_project, astro_build

SUSPECT = "cli/src/gen.blood css_inline, cssout.blood, project.blood inline_stylesheets"
DOCS = "docs.astro.build/en/reference/configuration-reference/#buildinlinestylesheets"

SMALL = ".sm{color:red}.sm:hover{color:blue}\n"
BIGFULL = "".join(".f%d{margin:%dpx;padding:%dpx;color:#%03x}\n" % (i, i, i + 1, i) for i in range(150))
BIGPART = "".join(".p%d{margin:%dpx;padding:%dpx;color:#%03x}\n" % (i, i, i + 1, i) for i in range(150))
FULL_CLASSES = " ".join("f%d" % i for i in range(150))

CARD_A = '<p class="card">card</p>\n<style>.card{border:1px solid red}</style>\n'
ASTRO = {
    "src/styles/small.css": SMALL, "src/styles/bigfull.css": BIGFULL, "src/styles/bigpart.css": BIGPART,
    "src/components/Card.astro": CARD_A,
    "src/pages/small.astro": '---\nimport "../styles/small.css"\n---\n<html><head><title>s</title></head><body><p class="sm">s</p></body></html>\n',
    "src/pages/bigfull.astro": '---\nimport "../styles/bigfull.css"\n---\n<html><head><title>b</title></head><body><p class="%s">b</p></body></html>\n' % FULL_CLASSES,
    "src/pages/bigpart.astro": '---\nimport "../styles/bigpart.css"\n---\n<html><head><title>b</title></head><body><p class="p3">b</p></body></html>\n',
    "src/pages/scoped.astro": '---\nimport Card from "../components/Card.astro"\n---\n<html><head><title>c</title></head><body><Card /></body></html>\n',
}
BLOOD = {
    "src/styles/small.css": SMALL, "src/styles/bigfull.css": BIGFULL, "src/styles/bigpart.css": BIGPART,
    "src/components/Card.bstro": CARD_A,
    "src/pages/small.bstro": '---\nimport "../styles/small.css"\n---\n<html><head><title>s</title></head><body><p class="sm">s</p></body></html>\n',
    "src/pages/bigfull.bstro": '---\nimport "../styles/bigfull.css"\n---\n<html><head><title>b</title></head><body><p class="%s">b</p></body></html>\n' % FULL_CLASSES,
    "src/pages/bigpart.bstro": '---\nimport "../styles/bigpart.css"\n---\n<html><head><title>b</title></head><body><p class="p3">b</p></body></html>\n',
    "src/pages/scoped.bstro": '---\nimport Card from "../components/Card.bstro"\n---\n<html><head><title>c</title></head><body><Card /></body></html>\n',
}
PAGES = ["small", "bigfull", "bigpart", "scoped"]
# page -> mode -> form that Bloodstro intentionally differs in (see the module docstring)
KNOWN = {("bigpart", "auto"): "Bloodstro inlines the pruned rules (smaller than 4096 B) where Astro links the whole sheet"}


def form(html):
    styles = len(re.findall(r"<style[ >]", html))
    links = len(re.findall(r'<link[^>]*rel="stylesheet"', html))
    return "style" if styles and not links else "link" if links and not styles else "mixed" if styles else "none"


class Inline:
    def __init__(self):
        self.site = types.SimpleNamespace(mode="preview")
        self.modes = ["always", "auto", "never"]

    def run(self):
        area = "compiler_inline"
        for mode in self.modes:
            ad = astro_project("cinl-" + mode, ASTRO, "export default { devToolbar: { enabled: false }, build: { inlineStylesheets: '%s' } };\n" % mode)
            rc, log = astro_build(ad)
            s = Site("cinl-" + mode, BLOOD, output="static", config_extra='        inline_stylesheets: "%s"' % mode)
            ok = s.build()
            if rc != 0 or not ok:
                record(area, "inlineStylesheets %s: both build" % mode, DOCS, "both build", False,
                       "astro rc=%d %s | bloodstro %s %s" % (rc, tail(log, 300), ok, tail(s.build_log, 400)), "", SUSPECT)
                continue
            for pg in PAGES:
                fa = form(open(os.path.join(ad, "dist", pg, "index.html")).read())
                fb = form(open(os.path.join(s.dir, "dist", pg, "index.html")).read())
                known = KNOWN.get((pg, mode))
                if known:
                    record(area, "inlineStylesheets %s, %s: documented difference holds (Astro %s)" % (mode, pg, fa), DOCS + " (" + known + ")",
                           "Astro link, Bloodstro style", fa == "link" and fb == "style", "astro %s | bloodstro %s" % (fa, fb), "", SUSPECT)
                else:
                    record(area, "inlineStylesheets %s, %s: same form as Astro (%s)" % (mode, pg, fa), DOCS, "Astro %s" % fa, fa == fb,
                           "astro %s | bloodstro %s" % (fa, fb), "", SUSPECT)
            if not os.environ.get("KEEP_FIXTURES"):
                shutil.rmtree(s.dir, ignore_errors=True)
                shutil.rmtree(ad, ignore_errors=True)


def suites():
    return [Inline()]
