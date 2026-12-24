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


ASTRO_C = """import rss, { pagesGlobToRssItems } from '@astrojs/rss';
export async function GET() {
  const items = await pagesGlobToRssItems(import.meta.glob('./blog/*.md'));
  items.sort((a, b) => a.link < b.link ? -1 : 1);
  return rss({ title: 'G', description: 'D', site: 'https://example.com', stylesheet: '/rss/styles.xsl', items });
}
"""
BLOG = {"blog/a.md": "---\ntitle: A\npubDate: 2024-03-05\ndescription: first\n---\nbody\n",
        "blog/b.md": "---\ntitle: B & co\npubDate: 2024-03-06T10:00:00Z\n---\nbody\n"}
SANITIZED = '<p>Hi <b>bold</b> <a>j</a></p>'
CONTENT_HTML = '<p>Hi <script>alert(1)</script><b onclick="x()">bold</b> <a href="javascript:x">j</a></p>'
ASTRO_D = """import rss from '@astrojs/rss';
export async function GET() {
  // SANITIZED = sanitizeHtml(CONTENT_HTML, { allowedTags: sanitizeHtml.defaults.allowedTags.concat(['img']) }) from
  // sanitize-html 2.x (not installed in astro-compare; recorded here, see goldens/sanitize-gen.mjs)
  return rss({ title: 'S', description: 'D', site: 'https://example.com', items: [{ title: 'P', link: '/p', content: %r }] });
}
""" % SANITIZED
PAGE_C = """---
export prerender = true
pub fn c() -> str needs { std.sys.Fs } {
    let items: Vec<bloodstro.content.RssFeedItem> = try { bloodstro.content.pages_to_rss_items("src/pages", "blog")? } catch { _ => [] }
    let o = bloodstro.content.RssOptions { title: "G", description: "D", site: "https://example.com", stylesheet: "/rss/styles.xsl" }
    try { bloodstro.content.astro_rss(o, items)? } catch { _ => "error" }
}
pub fn d() -> str {
    let html = bloodstro.content.sanitize_html("@HTML@", bloodstro.content.SanitizeOptions {})
    let o = bloodstro.content.RssOptions { title: "S", description: "D", site: "https://example.com" }
    try { bloodstro.content.astro_rss(o, [bloodstro.content.RssFeedItem { title: "P", link: "/p", content: html }])? } catch { _ => "error" }
}
let fc = c()
let fd = d()
---
<pre id="c">{fc}</pre><pre id="d">{fd}</pre>
""".replace("@HTML@", CONTENT_HTML.replace('"', '\\"'))


ASTRO_E = """import rss from '@astrojs/rss';
export async function GET(context) {
  return rss({ title: 'Field Notes', description: 'Short essays.', site: context.site,
    items: [{ title: 'One & two', description: 'First <post>', pubDate: new Date('2024-03-05'), link: '/blog/one' },
            { title: 'Two', description: 'Second', pubDate: new Date('2024-02-01T10:30:00Z'), link: '/blog/two' }] });
}
"""
PAGE_E = """namespace site.rssdemo

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let items: Vec<bloodstro.content.RssItem> = [
        bloodstro.content.RssItem { title: "One & two", link: "/blog/one", description: "First <post>", pub_date: "2024-03-05" },
        bloodstro.content.RssItem { title: "Two", link: "/blog/two", description: "Second", pub_date: "2024-02-01T10:30:00Z" }]
    let site = bloodstro.content.Site { title: "Field Notes", description: "Short essays.", url: ctx.site.clone() }
    let xml = try { bloodstro.content.rss(site, items)? } catch { _ => return http.Response.text(500, "feed error") }
    http.Response.text(200, xml).with_content_type("application/xml")
}
"""


def suites():
    tw = Twin("crss")
    tw.build({}, {})
    for rel, txt in BLOG.items():
        p = os.path.join(tw.dir, "src", "pages", rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(txt)
    for n, src in (("a", ASTRO_A), ("b", ASTRO_B), ("c", ASTRO_C), ("d", ASTRO_D), ("e", ASTRO_E)):
        open(os.path.join(tw.dir, "src", "pages", "rss-%s.xml.js" % n), "w").write(src)
    open(os.path.join(tw.dir, "astro.config.mjs"), "w").write("export default { site: 'https://fixture.test', devToolbar: { enabled: false } }\n")
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw.dir, env=ENV, capture_output=True, text=True, timeout=300)

    def rd(n):
        p = os.path.join(tw.dir, "dist", "rss-%s.xml" % n)
        return open(p).read() if os.path.exists(p) else None
    su = Suite(Site("content-rss", {"src/pages/rss.bstro": PAGE}, output="static"), "content_rss", SUSPECT)
    files_c = {"src/pages/rssc.bstro": PAGE_C}
    files_c.update({"src/pages/" + k: v for k, v in BLOG.items()})
    su_c = Suite(Site("content-rss-c", files_c, output="static"), "content_rss", SUSPECT)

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
    def part2(n):
        def fn(s):
            t = s.get("/rssc").text
            m = re.search(r'<pre id="%s">(.*?)</pre>' % n, t, re.S)
            ours = H.unescape(m.group(1)) if m else None
            theirs = rd(n)
            if theirs is None:
                return False, "Astro twin has no rss-%s.xml: %s" % (n, tail(r.stdout + r.stderr, 500))
            return ours == theirs, "ours=%s\nastro=%s" % (ours, theirs)
        return fn
    su_c.t("rss: pagesGlobToRssItems items and XSL stylesheet equal @astrojs/rss", "@astrojs/rss pagesGlobToRssItems", "identical bytes", part2("c"))
    su_c.t("rss: content sanitised like sanitize-html (script removed) equals @astrojs/rss + sanitize-html", "docs.astro.build/en/recipes/rss/#including-full-post-content", "identical bytes; no <script>", part2("d"))
    su.t("rss: trailingSlash false, index.html links, css stylesheet, description-only item equal @astrojs/rss", "@astrojs/rss getRssString", "identical bytes", part("b"))
    su_e = Suite(Site("content-rss-e", {"src/pages/rss-e.xml.blood": PAGE_E}, output="static"), "content_rss", SUSPECT)

    def demo_shape(s):
        r2 = s.get("/rss-e.xml")
        theirs = rd("e")
        return r2.body.decode() == theirs, "ours=%s\nastro=%s" % (r2.body.decode(), theirs)
    su_e.t("rss: bloodstro.content.rss(Site, items) from an endpoint (the demo's shape, site from ctx.site) equals @astrojs/rss byte for byte",
           "@astrojs/rss with site: context.site", "identical bytes", demo_shape)
    return [su, su_c, su_e]
