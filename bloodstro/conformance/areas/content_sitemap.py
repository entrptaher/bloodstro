"""@astrojs/sitemap parity: sitemap-index.xml and sitemap-0.xml byte for byte (page sort order, i18n xhtml:link
alternates, global lastmod/changefreq/priority). Astro twin: the real integration on the same pages."""
from lib import *
import html as H

SUSPECT = "content/src/feeds.blood (sitemap_files)"
PAGES = ["index", "hello", "about", "fr/hello", "fr/about", "p10", "p2", "p1", "blog-post", "Blog", "a_b", "docs/guide"]

ASTRO_CONFIG = """
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
export default defineConfig({ site: 'https://example.com', devToolbar: { enabled: false }, integrations: [sitemap({ i18n: { defaultLocale: 'en', locales: { en: 'en-US', fr: 'fr-FR' } }, lastmod: new Date('2024-05-01T00:00:00Z'), changefreq: 'weekly', priority: 0.7 })] });
"""


def url_of(p):
    return "https://example.com/" + ("" if p == "index" else p + "/")


BLOOD_PAGE = """---
export prerender = true
pub fn keep_page(u: str) -> bool { !u.contains("/fr/") && !u.ends_with("/p10/") && !u.ends_with("/Blog/") }
pub fn files() -> (Vec<(str, str)>, Vec<(str, str)>) {
    let pages: Vec<str> = [%s]
    let o = bloodstro.content.SitemapOptions { default_locale: "en", locales: [("en", "en-US"), ("fr", "fr-FR")], lastmod: "2024-05-01T00:00:00Z", changefreq: "weekly", priority: 0.7 }
    let all = try { bloodstro.content.sitemap_files("https://example.com", pages, o)? } catch { _ => [] }
    let kept: Vec<str> = []
    for u in pages { if keep_page(u) { kept.push(u.clone()) } }
    let some = try { bloodstro.content.sitemap_files("https://example.com", kept, o)? } catch { _ => [] }
    (all, some)
}
let fs = files()
let allf = fs.0
let somef = fs.1
---
<pre id="a">{allf[0].1}</pre><pre id="b">{allf[1].1}</pre><pre id="c">{somef[0].1}</pre><pre id="d">{somef[1].1}</pre>
""" % ", ".join('"%s"' % url_of(p) for p in PAGES)

KEEP_PAGES = [p for p in PAGES if not p.startswith("fr/") and p not in ("p10", "Blog")]


def suites():
    tw = Twin("csitemap")
    tw.build({"../astro.config.mjs": ASTRO_CONFIG}, {"p%d" % i: ".astro" and (".astro", "<h1>x</h1>") for i in range(0)})
    pages_dir = os.path.join(tw.dir, "src", "pages")
    for p in PAGES:
        fp = os.path.join(pages_dir, p + ".astro")
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        open(fp, "w").write("<h1>x</h1>\n")
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw.dir, env=ENV, capture_output=True, text=True, timeout=300)
    def rd(n):
        p = os.path.join(tw.dir, "dist", n)
        return open(p).read() if os.path.exists(p) else None
    su = Suite(Site("content-sitemap", {"src/pages/sm.bstro": BLOOD_PAGE}, output="static"), "content_sitemap", SUSPECT)

    twk = Twin("csitemap-caller-filtered")
    twk.build({"../astro.config.mjs": ASTRO_CONFIG}, {})
    kdir = os.path.join(twk.dir, "src", "pages")
    for p in KEEP_PAGES:
        fp = os.path.join(kdir, p + ".astro")
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        open(fp, "w").write("<h1>x</h1>\n")
    rk = subprocess.run(["node_modules/.bin/astro", "build"], cwd=twk.dir, env=ENV, capture_output=True, text=True, timeout=300)

    def rd_in(d, fname):
        p = os.path.join(d, "dist", fname)
        return open(p).read() if os.path.exists(p) else None

    def part(pid, fname, from_kept=False):
        def fn(s):
            t = s.get("/sm").text
            m = re.search(r'<pre id="%s">(.*?)</pre>' % pid, t, re.S)
            ours = H.unescape(m.group(1)) if m else None
            theirs = rd_in(twk.dir if from_kept else tw.dir, fname)
            if theirs is None:
                log = rk.stdout + rk.stderr if from_kept else r.stdout + r.stderr
                return False, "Astro twin has no %s: %s" % (fname, tail(log, 500))
            return ours == theirs, "ours=%s\nastro=%s" % (ours, theirs)
        return fn
    su.t("sitemap-index.xml equals @astrojs/sitemap's", "astro/packages/sitemap (SitemapAndIndexStream)", "identical bytes", part("a", "sitemap-index.xml"))
    su.t("sitemap-0.xml: sort order, i18n alternates, lastmod/changefreq/priority equal @astrojs/sitemap's", "astro/packages/sitemap generate-sitemap.js", "identical bytes", part("b", "sitemap-0.xml"))
    su.t("caller-filtered page list yields sitemap-index.xml byte-equal to @astrojs/sitemap on the kept pages", "astro/packages/sitemap (page list passed to sitemap)", "identical bytes after caller keep_page filter (drops /fr/*, /p10/, /Blog/)", part("c", "sitemap-index.xml", True))
    su.t("caller-filtered page list yields sitemap-0.xml byte-equal to @astrojs/sitemap on the kept pages", "astro/packages/sitemap generate-sitemap.js", "identical bytes after caller keep_page filter (kept urls subset, no dropped urls)", part("d", "sitemap-0.xml", True))
    return [su]
