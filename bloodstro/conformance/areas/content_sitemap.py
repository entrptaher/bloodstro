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
pub fn files() -> Vec<(str, str)> {
    let pages: Vec<str> = [%s]
    let o = bloodstro.content.SitemapOptions { default_locale: "en", locales: [("en", "en-US"), ("fr", "fr-FR")], lastmod: "2024-05-01T00:00:00Z", changefreq: "weekly", priority: 0.7 }
    try { bloodstro.content.sitemap_files("https://example.com", pages, o)? } catch { _ => [] }
}
let fs = files()
---
<pre id="a">{fs[0].1}</pre><pre id="b">{fs[1].1}</pre>
""" % ", ".join('"%s"' % url_of(p) for p in PAGES)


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

    def part(pid, fname):
        def fn(s):
            t = s.get("/sm").text
            m = re.search(r'<pre id="%s">(.*?)</pre>' % pid, t, re.S)
            ours = H.unescape(m.group(1)) if m else None
            theirs = rd(fname)
            if theirs is None:
                return False, "Astro twin has no %s: %s" % (fname, tail(r.stdout + r.stderr, 500))
            return ours == theirs, "ours=%s\nastro=%s" % (ours, theirs)
        return fn
    su.t("sitemap-index.xml equals @astrojs/sitemap's", "astro/packages/sitemap (SitemapAndIndexStream)", "identical bytes", part("a", "sitemap-index.xml"))
    su.t("sitemap-0.xml: sort order, i18n alternates, lastmod/changefreq/priority equal @astrojs/sitemap's", "astro/packages/sitemap generate-sitemap.js", "identical bytes", part("b", "sitemap-0.xml"))
    return [su]
