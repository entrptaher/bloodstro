"""Round 6 U19: @astrojs/sitemap options against the real integration (Astro 7.5.3, @astrojs/sitemap 3.7.8):
entryLimit chunking (and per-chunk lastmod in the index), filenameBase, customPages, customSitemaps, xslURL
(relative and absolute with entities, on chunks and index), namespaces flags (incl. xhtml:false with i18n links),
filter (module fn sitemap_filter), serialize (dropping, priority/changefreq/lastmod/url/links changes), filter/serialize
leaving zero pages (no files), canonicalURL with `site` set and canonicalURL alone without `site`.
Every emitted sitemap XML file is compared byte-for-byte and the set of XML filenames must match."""
import concurrent.futures
from lib import *

AREA = "build_r6_sitemap"
SUSPECT = "cli/src/sitemap.blood (sitemap_cfg, write_build_sitemap, callbacks), rt/src/config.blood (SitemapConfig)"

BASE_PAGES = ["index", "about", "blog/one", "blog/two", "blog/three", "item-2", "item-10", "item-1", "secret/hidden", "404"]
I18N_PAGES = ["index", "en/index", "en/guide", "fr/guide", "en/about", "404"]

SER_BLOOD_FN = """
pub fn sitemap_serialize(it: bloodstro.rt.SitemapItem) -> Option<bloodstro.rt.SitemapItem> {
    if it.url.contains("/secret/") { return .None }
    if it.url.contains("/about/") {
        let links: Vec<bloodstro.rt.SitemapLink> = [bloodstro.rt.SitemapLink { lang: "de", url: "https://fixture.test/de?a=1&b=2" }]
        return .Some(bloodstro.rt.SitemapItem { url: "/moved-url/", lastmod: "2024-06-15T12:00:00Z", changefreq: "monthly", priority: 0.8, links: links })
    }
    if it.url.contains("/item-") {
        return .Some(bloodstro.rt.SitemapItem { priority: 0.2, ..it.clone() })
    }
    .Some(it.clone())
}
"""

SER_ASTRO_JS = """(item) => {
    if (item.url.includes('/secret/')) return undefined;
    if (item.url.includes('/about/')) return { ...item, url: '/moved-url/', lastmod: '2024-06-15T12:00:00.000Z', changefreq: 'monthly', priority: 0.8, links: [{ lang: 'de', url: 'https://fixture.test/de?a=1&b=2' }] };
    if (item.url.includes('/item-')) return { ...item, priority: 0.2 };
    return item;
}"""


def blood_cfg(sitemap_lit, extra_fns="", site='"https://fixture.test"'):
    site_line = ("        site: %s\n" % site) if site else ""
    return ("namespace site.config\n\n%s\npub fn config() -> bloodstro.rt.Config {\n"
            "    bloodstro.rt.Config {\n%s        output: .Static\n"
            "        sitemap: .Some(bloodstro.rt.SitemapConfig { %s })\n    }\n}\n" % (extra_fns, site_line, sitemap_lit))


def astro_cfg(opts_js, site=True):
    site_line = "site: 'https://fixture.test', " if site else ""
    return ("import { defineConfig } from 'astro/config';\n"
            "import sitemap from '@astrojs/sitemap';\n"
            "export default defineConfig({ %sdevToolbar: { enabled: false }, integrations: [sitemap({ %s })] });\n" % (site_line, opts_js))


CASES = [
    dict(id="entrylimit2", pages=BASE_PAGES,
         astro="entryLimit: 2, lastmod: new Date('2024-05-01T00:00:00Z'), changefreq: 'weekly', priority: 0.4",
         sm='entry_limit: 2, lastmod: "2024-05-01T00:00:00Z", changefreq: "weekly", priority: 0.4',
         note="entryLimit: 2 splits the pages into sitemap-0..N.xml and index lists each chunk"),
    dict(id="entrylimit1_filename", pages=BASE_PAGES,
         astro="entryLimit: 1, filenameBase: 'map-custom'",
         sm='entry_limit: 1, filename_base: "map-custom"',
         note="entryLimit: 1 and filenameBase 'map-custom' write map-custom-0..N.xml and map-custom-index.xml"),
    dict(id="custom_pages_sitemaps", pages=BASE_PAGES,
         astro="customPages: ['https://fixture.test/extra-a/', 'https://fixture.test/about/', 'https://fixture.test/z-custom/'], customSitemaps: ['https://fixture.test/other-sitemap.xml', 'https://cdn.example.com/s2.xml'], filenameBase: 'site'",
         sm='custom_pages: ["https://fixture.test/extra-a/", "https://fixture.test/about/", "https://fixture.test/z-custom/"], custom_sitemaps: ["https://fixture.test/other-sitemap.xml", "https://cdn.example.com/s2.xml"], filename_base: "site"',
         note="customPages are deduped with page URLs, customSitemaps come first in the index, filenameBase applies"),
    dict(id="xsl_relative", pages=BASE_PAGES,
         astro="xslURL: '/sitemap.xsl'",
         sm='xsl_url: "/sitemap.xsl"',
         note="xslURL '/sitemap.xsl' adds the xml-stylesheet PI with resolved href to every chunk and the index"),
    dict(id="xsl_abs_query", pages=["index", "about"],
         astro="xslURL: 'https://cdn.example.com/style.xsl?a=1&b=2'",
         sm='xsl_url: "https://cdn.example.com/style.xsl?a=1&b=2"',
         note="xslURL with query & gets &amp; escaping in the xml-stylesheet PI"),
    dict(id="ns_xhtml_false_i18n", pages=I18N_PAGES,
         astro="namespaces: { news: false, xhtml: false, image: true, video: false }, i18n: { defaultLocale: 'en', locales: { en: 'en-US', fr: 'fr-FR' } }",
         sm='namespaces: bloodstro.rt.SitemapNamespaces { news: false, xhtml: false, image: true, video: false }, default_locale: "en", locales: [("en", "en-US"), ("fr", "fr-FR")]',
         note="namespaces flags omit only their xmlns declarations; i18n links still render"),
    dict(id="filter_named_fn", pages=BASE_PAGES,
         astro="filter: (page) => !page.includes('/secret/') && !page.includes('item-')",
         sm='',
         extra="pub fn sitemap_filter(u: str) -> bool { !u.contains(\"/secret/\") && !u.contains(\"item-\") }\n",
         note="filter callback drops matching full URLs before sitemap generation"),
    dict(id="filter_pred", pages=BASE_PAGES,
         astro="filter: (page) => page.includes('blog/') || page.endsWith('.test/')",
         sm='',
         extra='pub fn sitemap_filter(u: str) -> bool { u.contains("blog/") || u.ends_with(".test/") }\n',
         note="module sitemap_filter predicate with contains and ends_with matches JS filter"),
    dict(id="serialize_full", pages=BASE_PAGES,
         astro="serialize: %s, entryLimit: 2, lastmod: new Date('2024-05-01T00:00:00Z'), changefreq: 'weekly'" % SER_ASTRO_JS,
         sm='entry_limit: 2, lastmod: "2024-05-01T00:00:00Z", changefreq: "weekly"',
         extra=SER_BLOOD_FN,
         note="serialize drops pages and rewrites url, lastmod, changefreq, priority and links; chunk lastmod is the max in the chunk"),
    dict(id="serialize_empty", pages=BASE_PAGES,
         astro="serialize: () => undefined",
         sm='', extra='pub fn sitemap_serialize(it: bloodstro.rt.SitemapItem) -> Option<bloodstro.rt.SitemapItem> { if it.url.is_empty() { .Some(it.clone()) } else { .None } }\n',
         note="when serialize drops every item no sitemap files are written",
         expect_xml=False, log_need="No pages found!"),
    dict(id="filter_empty", pages=BASE_PAGES,
         astro="filter: () => false",
         sm='', extra='pub fn sitemap_filter(u: str) -> bool { u.starts_with("file:///never") }\n',
         note="when filter rejects every URL no sitemap files are written",
         expect_xml=False, log_need="No pages found!"),
    dict(id="canonical_with_site", pages=["index", "about"],
         astro="canonicalURL: 'https://cdn.example.com/canonical-base'",
         sm='canonical_url: "https://cdn.example.com/canonical-base"',
         note="canonicalURL with site set leaves sitemap URLs on config.site in @astrojs/sitemap 3.7.8"),
    dict(id="canonical_only_no_site", pages=["index", "about"],
         astro="canonicalURL: 'https://cdn.example.com/canonical-base'",
         sm='canonical_url: "https://cdn.example.com/canonical-base"',
         site=False,
         note="canonicalURL without site still hits the `site` check in astro:build:done and writes nothing",
         expect_xml=False, log_need="requires the `site` astro.config option"),
]


def page_files(pages, ext):
    out = {}
    for p in pages:
        body = "<html><head><title>%s</title></head><body><h1>%s</h1></body></html>\n" % (p, p)
        out["src/pages/%s.%s" % (p, ext)] = body
    return out


def build_astro_case(c):
    d = os.path.join(TMP, "astro-r6-sm-" + c["id"])
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "src", "pages"))
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
    open(os.path.join(d, "astro.config.mjs"), "w").write(astro_cfg(c["astro"], c.get("site", True)))
    for rel, txt in page_files(c["pages"], "astro").items():
        fp = os.path.join(d, rel)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        open(fp, "w").write(txt)
    try:
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
        log = (r.stdout or "") + (r.stderr or "")
        xml = {}
        dist = os.path.join(d, "dist")
        if os.path.isdir(dist):
            for fn in sorted(os.listdir(dist)):
                if fn.endswith(".xml"):
                    xml[fn] = open(os.path.join(dist, fn), "rb").read()
        return c["id"], (r.returncode, xml, log)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def dist_xmls(s):
    xml = {}
    dist = os.path.join(s.dir, "dist")
    if os.path.isdir(dist):
        for fn in sorted(os.listdir(dist)):
            if fn.endswith(".xml"):
                p = os.path.join(dist, fn)
                if os.path.isfile(p):
                    xml[fn] = open(p, "rb").read()
    return xml


def suites():
    astro_res = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for cid, res in ex.map(build_astro_case, CASES):
            astro_res[cid] = res

    out = []
    for c in CASES:
        cid = c["id"]
        files = page_files(c["pages"], "bstro")
        files["bloodstro.config.blood"] = blood_cfg(c["sm"], c.get("extra", ""), '"https://fixture.test"' if c.get("site", True) else "")
        site = Site("r6-sm-" + cid, files, output="static")
        su = Suite(site, AREA, SUSPECT)

        def check(s, c=c):
            rc, a_xml, a_log = astro_res[c["id"]]
            o_xml = dist_xmls(s)
            if c.get("expect_xml", True):
                ok = s.build_ok and rc == 0 and o_xml == a_xml and len(o_xml) > 0
            else:
                ok = s.build_ok and rc == 0 and o_xml == a_xml and o_xml == {}
            detail = ""
            if o_xml != a_xml:
                keys = sorted(set(o_xml) | set(a_xml))
                for k in keys:
                    if o_xml.get(k) != a_xml.get(k):
                        detail = "first diff %s:\nours=%s\nastro=%s\n(our keys=%r astro keys=%r)" % (
                            k, tail(o_xml.get(k, b"").decode("utf-8", "replace"), 700),
                            tail(a_xml.get(k, b"").decode("utf-8", "replace"), 700),
                            sorted(o_xml), sorted(a_xml))
                        break
            if detail:
                detail += "\nBloodstro build: " + tail(s.build_log, 1200) + "\nAstro build: " + tail(a_log, 500)
            else:
                detail = "files=%r build_ok=%s astro_rc=%s" % (sorted(o_xml), s.build_ok, rc)
                if "log_need" in c and c["log_need"] not in s.build_log:
                    ok = False
                    detail += " missing log %r: %s" % (c["log_need"], tail(s.build_log, 400))
            return ok, detail

        su.t("sitemap XML files and bytes equal @astrojs/sitemap: " + cid, c["note"],
             "identical XML file set and identical bytes", check)
        out.append(su)
    return out
