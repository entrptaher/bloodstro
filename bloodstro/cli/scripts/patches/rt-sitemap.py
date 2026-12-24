#!/usr/bin/env python3
"""rt Config field for @astrojs/sitemap (build-agent, content-agent's sitemap auto-wiring). Idempotent.
usage: rt-sitemap.py <rt/src dir>
config.blood: `pub sitemap: Option<SitemapConfig> = .None` in Config (`.Some(..)` is `integrations: [sitemap({..})]`)
              and the SitemapConfig struct (the integration's options). The site never reads it: `bloodstro build`
              parses it from the config file and calls bloodstro.content.write_sitemap (cli/src/main.blood)."""
import os, sys

p = os.path.join(sys.argv[1], "config.blood")
s = open(p).read()
if "pub struct SitemapConfig" in s:
    print("config.blood  already applied")
    sys.exit(0)

FIELD_OLD = '''    pub integrations: Vec<str> = []
}
'''
FIELD_NEW = '''    pub integrations: Vec<str> = []
    /// `@astrojs/sitemap`: `.Some(bloodstro.rt.SitemapConfig { .. })` makes `bloodstro build` write sitemap-index.xml and
    /// sitemap-0.xml for the built pages (needs `site`). Read by the CLI.
    pub sitemap: Option<SitemapConfig> = .None
}

/// Options of `@astrojs/sitemap` (docs.astro.build/en/guides/integrations-guide/sitemap/). `exclude` stands for
/// `filter`: pages whose path starts with one of these prefixes are left out (e.g. `["/secret/"]`).
pub struct SitemapConfig {
    pub exclude: Vec<str> = []
    /// `changefreq` (`"weekly"`), `lastmod` (ISO date), `priority` (0.0..1.0; negative = none).
    pub changefreq: str = ""
    pub lastmod: str = ""
    pub priority: f64 = -1.0
    /// `entryLimit`, `filenameBase`, `customSitemaps`.
    pub entry_limit: u64 = 45000
    pub filename_base: str = "sitemap"
    pub custom_sitemaps: Vec<str> = []
    /// `i18n`: default locale key and (locale key, hreflang) pairs, e.g. `[("en", "en-US"), ("fr", "fr-FR")]`.
    pub default_locale: str = ""
    pub locales: Vec<(str, str)> = []
}
'''
assert s.count(FIELD_OLD) == 1, "anchor not found: end of Config"
s = s.replace(FIELD_OLD, FIELD_NEW, 1)
open(p, "w").write(s)
print("config.blood  1 edit")
