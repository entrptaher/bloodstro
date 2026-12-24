"""rt: static redirect pages (build output) byte for byte against an Astro 7.5.3 static build of the same routes:
a dynamic redirect expands over the target route's getStaticPaths only (not over static pages it matches); the page has
Astro's absolute canonical (site), 0 s refresh for 301/308 and 2 s for 302, and compressHTML's form."""
import os, shutil, subprocess
from lib import *

DOC = "docs.astro.build/en/guides/routing/#configured-redirects + astro/dist/core/routing/3xx.js redirectTemplate"
SITE = "https://fieldnotes.example"

ASTRO_SLUG = """---
export function getStaticPaths() { return [{ params: { slug: 'alpha' } }, { params: { slug: 'beta' } }]; }
---
<p>{Astro.params.slug}</p>
"""
BLOOD_SLUG = """---
pub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> {
    [bloodstro.rt.StaticPath.of("slug", "alpha"), bloodstro.rt.StaticPath.of("slug", "beta")]
}
---
<p>{ctx.param("slug")}</p>
"""
MD = "---\ntitle: Intro\n---\n\n# Intro\n"
ABOUT_A = "<p>about</p>\n"


def build_astro(d):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "src", "pages", "blog"))
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
    open(os.path.join(d, "astro.config.mjs"), "w").write(
        "export default { site: '%s', redirects: { '/posts/[slug]': '/blog/[slug]', '/old': { status: 302, destination: '/about' }, '/gone': '/about' } };\n" % SITE)
    open(os.path.join(d, "src", "pages", "blog", "[slug].astro"), "w").write(ASTRO_SLUG)
    open(os.path.join(d, "src", "pages", "blog", "intro.md"), "w").write(MD)
    open(os.path.join(d, "src", "pages", "about.astro"), "w").write(ABOUT_A)
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=600)
    return r.returncode == 0, r.stdout + r.stderr


class RedirectSuite:
    def __init__(self):
        files = {"src/pages/blog/[slug].bstro": BLOOD_SLUG, "src/pages/blog/intro.md": MD, "src/pages/about.bstro": ABOUT_A,
                 "bloodstro.config.blood": (
                     "namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n"
                     "        site: \"%s\"\n        output: .Static\n"
                     "        redirects: [bloodstro.rt.Redirect { from: \"/posts/[slug]\", to: \"/blog/[slug]\" }, "
                     "bloodstro.rt.Redirect { from: \"/old\", to: \"/about\", status: 302 }, bloodstro.rt.Redirect { from: \"/gone\", to: \"/about\" }]\n"
                     "    }\n}\n" % SITE)}
        self.site = Site("rt-redirect-pages", files, output="static")
        self.adir = os.path.join(TMP, "astro-rt-redirect-pages")

    def run(self):
        s = self.site
        a_ok, alog = build_astro(self.adir)
        b_ok = s.build()
        try:
            def ls(root):
                p = os.path.join(root, "posts")
                return sorted(os.listdir(p)) if os.path.isdir(p) else []
            ad, bd = os.path.join(self.adir, "dist"), os.path.join(s.dir, "dist")
            if not (a_ok and b_ok):
                record("rt_redirect_pages", "builds", DOC, "both build", False, "astro %s | blood %s" % (tail(alog, 200), tail(s.build_log, 400)))
                return
            la, lb = ls(ad), ls(bd)
            record("rt_redirect_pages", "/posts/* pages: one per target getStaticPaths path; a static page the pattern matches (blog/intro.md) gets none, as in Astro", DOC,
                   str(la), la == lb, str(lb), s.dir, "rt/patches/06-gen-redirect-pages.py, rt/src/prerender.blood redirect_from_static")
            for rel in ["posts/alpha/index.html", "posts/beta/index.html", "old/index.html", "gone/index.html"]:
                fa, fb = os.path.join(ad, rel), os.path.join(bd, rel)
                ta = open(fa, "rb").read() if os.path.exists(fa) else None
                tb = open(fb, "rb").read() if os.path.exists(fb) else None
                record("rt_redirect_pages", "redirect page bytes equal Astro's: " + rel, DOC, repr(ta)[:300], ta is not None and ta == tb,
                       repr(tb)[:300], s.dir, "rt/src/prerender.blood redirect_page")
        finally:
            if not os.environ.get("KEEP_FIXTURES"):
                shutil.rmtree(self.adir, ignore_errors=True)


def suites():
    return [RedirectSuite()]
