"""RSS output compared byte for byte with @astrojs/rss's getRssString: stylesheet, customData, trailingSlash,
content:encoded, categories, author, comments, source, enclosure, xmlns."""
from lib import *
import html as H

SUSPECT = "content/src/feeds.blood (astro_rss)"

ASTRO_A = """import rss from '@astrojs/rss';
export async function GET() {
  return rss({ title: `It's "q" & <x>`, description: 'D', site: 'https://example.com/sub/', stylesheet: '/pretty.xsl', customData: '<language>en-us</language>', xmlns: { atom: 'http://www.w3.org/2005/Atom' },
    items: [
      { title: 'A <b>', link: '/blog/a', pubDate: new Date('2024-03-05T10:00:00+02:00'), description: 'desc', content: '<p>Hi &amp; <b>x</b></p>', categories: ['x', 'y'], author: 'a@b.c', commentsUrl: '/c', source: { url: 'https://s.com', title: 'S' }, enclosure: { url: '/f.mp3', length: 5, type: 'audio/mpeg' }, customData: '<x:y>1</x:y>' },
      { title: 'B', link: 'https://other.com/b/', pubDate: new Date('2024-03-06T00:00:00Z') },
      { title: 'C', link: '/page.html' },
    ] });
}
"""
ASTRO_B = """import rss from '@astrojs/rss';
export async function GET() {
  return rss({ title: 'T', description: 'D', site: 'https://example.com', trailingSlash: false, stylesheet: '/s.css',
    items: [{ title: 'A', link: '/blog/a/index.html', pubDate: new Date('2024-03-05T10:00:00Z') }, { link: '/z/', description: 'only desc' }] });
}
"""

PAGE = """---
export prerender = true
pub fn a() -> str {
    let o = bloodstro.content.RssOptions { title: "It's \\"q\\" & <x>", description: "D", site: "https://example.com/sub/", stylesheet: "/pretty.xsl", custom_data: "<language>en-us</language>", xmlns: [("atom", "http://www.w3.org/2005/Atom")] }
    let items: Vec<bloodstro.content.RssFeedItem> = [
        bloodstro.content.RssFeedItem { title: "A <b>", link: "/blog/a", pub_date: "2024-03-05T10:00:00+02:00", description: "desc", content: "<p>Hi &amp; <b>x</b></p>", categories: ["x", "y"], author: "a@b.c", comments_url: "/c", source_title: "S", source_url: "https://s.com", enclosure_url: "/f.mp3", enclosure_length: 5, enclosure_type: "audio/mpeg", custom_data: "<x:y>1</x:y>" },
        bloodstro.content.RssFeedItem { title: "B", link: "https://other.com/b/", pub_date: "2024-03-06T00:00:00Z" },
        bloodstro.content.RssFeedItem { title: "C", link: "/page.html" }]
    try { bloodstro.content.astro_rss(o, items)? } catch { _ => "error" }
}
pub fn b() -> str {
    let o = bloodstro.content.RssOptions { title: "T", description: "D", site: "https://example.com", trailing_slash: false, stylesheet: "/s.css" }
    let items: Vec<bloodstro.content.RssFeedItem> = [
        bloodstro.content.RssFeedItem { title: "A", link: "/blog/a/index.html", pub_date: "2024-03-05T10:00:00Z" },
        bloodstro.content.RssFeedItem { link: "/z/", description: "only desc" }]
    try { bloodstro.content.astro_rss(o, items)? } catch { _ => "error" }
}
let fa = a()
let fb = b()
---
<pre id="a">{fa}</pre><pre id="b">{fb}</pre>
"""


def suites():
    tw = Twin("crss")
    tw.build({}, {})
    for n, src in (("a", ASTRO_A), ("b", ASTRO_B)):
        open(os.path.join(tw.dir, "src", "pages", "rss-%s.xml.js" % n), "w").write(src)
    open(os.path.join(tw.dir, "astro.config.mjs"), "w").write("export default { devToolbar: { enabled: false } }\n")
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw.dir, env=ENV, capture_output=True, text=True, timeout=300)

    def rd(n):
        p = os.path.join(tw.dir, "dist", "rss-%s.xml" % n)
        return open(p).read() if os.path.exists(p) else None
    su = Suite(Site("content-rss", {"src/pages/rss.bstro": PAGE}, output="static"), "content_rss", SUSPECT)

    def part(n):
        def fn(s):
            t = s.get("/rss").text
            m = re.search(r'<pre id="%s">(.*?)</pre>' % n, t, re.S)
            ours = H.unescape(m.group(1)) if m else None
            theirs = rd(n)
            if theirs is None:
                return False, "Astro twin has no rss-%s.xml: %s" % (n, tail(r.stdout + r.stderr, 500))
            return ours == theirs, "ours=%s\nastro=%s" % (ours, theirs)
        return fn
    su.t("rss: stylesheet, customData, xmlns, content, categories, comments, source, enclosure, canonical links equal @astrojs/rss", "@astrojs/rss getRssString", "identical bytes", part("a"))
    su.t("rss: trailingSlash false, index.html links, css stylesheet, description-only item equal @astrojs/rss", "@astrojs/rss getRssString", "identical bytes", part("b"))
    return [su]
