"""Direct Markdown routes and the layout metadata supplied by Blood config hooks."""
from lib import Site, Suite

AREA = "content_page_hooks"
SUSPECT = "cli/src/gen.blood (md_hooked_page_bstro), content/src/satteri.blood"
DOC = "docs/guides/configuration.md (markdown_hooks), docs.astro.build/en/guides/markdown-content/#frontmatter-layout"

CONFIG = '''namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Static }
}
'''
HOOKS = r'''
pub fn loud(t: str) -> str { t.replace("SHOUT", "LOUD") }
pub fn wrap(h: str) -> str { h.replace("<p>", "<p class=\"wrapped\">") }
pub fn custom_id(t: str, d: u64) -> str { "h${d}-${bloodstro.content.heading_slug(t)}" }

pub fn annotate(body: str, json: str) -> str {
    let source = if body.contains("SHOUT") && !body.contains("layout:") { "body" } else { "wrong source" }
    bloodstro.content.json_set(json, "origin", std.json.encode(source))
}

pub fn rename(_body: str, json: str) -> str {
    let origin = bloodstro.content.json_str(json, "origin")
    let title = bloodstro.content.json_str(json, "title")
    let changed = bloodstro.content.json_set(json, "title", std.json.encode("Edited $title"))
    bloodstro.content.json_set(changed, "description", std.json.encode("From $origin"))
}

pub fn markdown_hooks () -> bloodstro.content.MarkdownHooks {
    bloodstro.content.MarkdownHooks {
        source: [loud]
        html: [wrap]
        heading_id: .Some(custom_id)
        frontmatter: [annotate, rename]
    }
}
'''
LAYOUT = '''---
struct Props { frontmatter_json: str, title: str, description: str }
let origin = bloodstro.content.json_str(props.frontmatter_json, "origin")
let kept = bloodstro.content.json_str(props.frontmatter_json, "other")
---
<header>{props.title} | {props.description} | {origin} | {kept}</header><main><slot /></main>
'''
ARTICLE = '''---
layout: ../layouts/Article.bstro
title: News
description: Original
other: preserved
---
# SHOUT

SHOUT here

# SHOUT
'''


def suites():
    site = Site("content-page-hooks", {
        "bloodstro.config.blood": CONFIG + HOOKS,
        "src/layouts/Article.bstro": LAYOUT,
        "src/pages/article.md": ARTICLE,
        "src/pages/plain.md": "# SHOUT\n\nSHOUT here\n",
    }, output="static")
    hooks = Suite(site, AREA, SUSPECT)

    def verify(path, expected):
        def check(s):
            r = s.get(path)
            return r.status == 200 and all(x in r.text for x in expected), "%s %s" % (r.status, r.text[:600])
        return check

    hooks.t("direct .md layout receives chained frontmatter hooks and preserves unrelated fields",
            DOC, "new title, description and origin from the original Markdown body, untouched other key",
            verify("/article", ["Edited News | From body | body | preserved"]))
    hooks.t("direct .md runs source, heading-id and HTML hooks with a layout",
            DOC, "two distinct custom heading ids and rewritten paragraph",
            verify("/article", ['<h1 id="h1-loud">LOUD</h1>', '<h1 id="h1-loud-1">LOUD</h1>',
                                '<p class="wrapped">LOUD here</p>']))
    hooks.t("direct .md without a layout runs the same rendering hooks",
            DOC, "custom heading and rewritten paragraph",
            verify("/plain", ['<h1 id="h1-loud">LOUD</h1>', '<p class="wrapped">LOUD here</p>']))

    ordinary = Suite(Site("content-page-no-hooks", {
        "bloodstro.config.blood": CONFIG + '// pub fn markdown_hooks() is optional\n'
                                  'pub const EXAMPLE: str = "fn markdown()"\n',
        "src/pages/plain.md": "# SHOUT\n\nSHOUT here\n",
    }, output="static"), AREA, SUSPECT)
    ordinary.t("comments and strings in config do not enable Markdown hooks",
               DOC, "ordinary compiled Markdown page without config functions",
               verify("/plain", ['<h1 id="shout">SHOUT</h1>', "<p>SHOUT here</p>"]))
    return [hooks, ordinary]
