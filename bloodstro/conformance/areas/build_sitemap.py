"""Build: @astrojs/sitemap wired into `bloodstro build` (Astro 7.5.3, docs.astro.build/en/guides/integrations-guide/sitemap/).
With `sitemap: .Some(bloodstro.rt.SitemapConfig { .. })` and `site` set, the build writes sitemap-index.xml and
sitemap-0.xml for the built pages (404 and filtered pages left out) at the end of the build, like the integration's
astro:build:done; without `site` it warns and skips. Astro twin: the real integration on the same pages with
`filter`, `changefreq`, `lastmod` and `priority`; both files must be identical bytes."""
from lib import *

AREA = "build_sitemap"
SUSPECT = "cli/src/sitemap.blood (config, call in cmd_build), content/src/feeds.blood (write_sitemap)"
PAGES = ["index", "about", "blog/one", "blog/two", "secret/hidden", "docs/guide", "404"]

ASTRO_CONFIG = """
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
export default defineConfig({ site: 'https://fixture.test', devToolbar: { enabled: false }, integrations: [sitemap({ filter: (page) => !page.startsWith('https://fixture.test/secret/'), changefreq: 'weekly', lastmod: new Date('2024-05-01T00:00:00Z'), priority: 0.7 })] });
"""

SITEMAP = ('        sitemap: .Some(bloodstro.rt.SitemapConfig { exclude: ["/secret/"], changefreq: "weekly", '
           'lastmod: "2024-05-01T00:00:00.000Z", priority: 0.7 })')

NO_SITE_CONFIG = """namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        output: .Static
        sitemap: .Some(bloodstro.rt.SitemapConfig {})
    }
}
"""


def pages_files():
    return {"src/pages/%s.bstro" % p: "<html><head><title>%s</title></head><body><h1>%s</h1></body></html>\n" % (p, p) for p in PAGES}


def astro_twin():
    d = os.path.join(TMP, "astro-build-sitemap")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "src", "pages"))
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
    open(os.path.join(d, "astro.config.mjs"), "w").write(ASTRO_CONFIG)
    for p in PAGES:
        fp = os.path.join(d, "src", "pages", p + ".astro")
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        open(fp, "w").write("<html><head><title>%s</title></head><body><h1>%s</h1></body></html>\n" % (p, p))
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
    return d, r.stdout + r.stderr


def suites():
    twin_dir, twin_log = astro_twin()

    def theirs(name):
        p = os.path.join(twin_dir, "dist", name)
        return open(p).read() if os.path.exists(p) else None

    su = Suite(Site("build-sitemap", pages_files(), output="static", config_extra=SITEMAP), AREA, SUSPECT)

    def same(name):
        def fn(s):
            a = theirs(name)
            if a is None:
                return False, "Astro twin wrote no %s: %s" % (name, tail(twin_log, 400))
            o = s.file("dist/" + name)
            ours = o.decode() if o is not None else None
            return ours == a, "ours=%s\nastro=%s" % (ours, a)
        return fn
    su.t("sitemap-index.xml equals @astrojs/sitemap's", "integrations: [sitemap()] with site set writes dist/sitemap-index.xml at astro:build:done",
         "identical bytes", same("sitemap-index.xml"))
    su.t("sitemap-0.xml equals @astrojs/sitemap's (filter, changefreq, lastmod, priority; no 404)",
         "@astrojs/sitemap lists the built pages except 404 and the ones `filter` rejects, sorted, with the global options",
         "identical bytes", same("sitemap-0.xml"))
    su.t("the build log names the sitemap like the integration", "[@astrojs/sitemap] `sitemap-index.xml` created at `dist`",
         "the line in the build output", lambda s: ("[@astrojs/sitemap] `sitemap-index.xml` created at `dist`" in s.build_log, tail(s.build_log, 300)))

    nosite = Suite(Site("build-sitemap-nosite", dict(pages_files(), **{"bloodstro.config.blood": NO_SITE_CONFIG}), output="static"), AREA, SUSPECT)
    nosite.t("without `site` the build warns and writes no sitemap", "The Sitemap integration requires the `site` astro.config option. Skipping.",
             "build succeeds, the warning is printed, no dist/sitemap-index.xml",
             lambda s: (s.build_ok and "requires the `site` astro.config option" in s.build_log and s.file("dist/sitemap-index.xml") is None,
                        tail(s.build_log, 300)))
    return [su, nosite]
