# Content collections

A Markdown collection is a directory under `src/content/` of Markdown (`.md`, `.markdown`), MDX and Markdoc (`.mdoc`) files
with YAML (`---`) or TOML (`+++`) frontmatter. The frontmatter schema is a Blood struct with
`@derive(std.Json)`: it plays the role of Astro's Zod schema in `src/content.config.ts`, and there is no
config file to write. JSON, YAML and TOML data collections also work (`data_collection`, `file_collection`,
or custom `RawEntry` loaders — see [Rules](#rules)).

```md file=src/content/blog/first-post.md group=blog
---
title: First post
pubDate: 2025-01-10
tags: [intro, news]
---
# Hello

The **first** post.
```

```md file=src/content/blog/second-post.md group=blog
---
title: Second post
pubDate: 2025-02-01
tags: [news]
description: The newer one
---
## Part one

Text.

## Part two

More text.
```

```md file=src/content/blog/_draft-notes.md group=blog
---
title: Ignored because the name starts with _
pubDate: 2025-03-01
---
x
```

```md file=src/content/blog/wip.md group=blog
---
title: Work in progress
pubDate: 2025-04-01
draft: true
---
Drafts are skipped.
```

## Querying a collection

`bloodstro.content.collection<T>(dir)` returns `Vec<bloodstro.content.Entry<T>>`, sorted by path.
`sort_by_date(mut entries, newest_first)` orders by the `date`, `pubDate` or `publishDate` key.

```bstro file=src/pages/blog/index.bstro group=blog
---
import Layout from "../../layouts/Base.bstro"
@derive(std.Json)
pub struct Post { title: str, pubDate: str, tags: Vec<str> = [], @std.Json(default: true) description: Option<str> }
let posts: Vec<bloodstro.content.Entry<Post>> = bloodstro.content.collection<Post>("src/content/blog")?
bloodstro.content.sort_by_date(mut posts, true)
---
<Layout title="Blog">
  <ul>{posts.map { p => <li><a href={"/blog/${p.slug}"}>{p.data.title}</a> ({p.reading_minutes} min)</li> }}</ul>
</Layout>
```

```bstro file=src/pages/blog/[slug].bstro group=blog
---
import Layout from "../../layouts/Base.bstro"
@derive(std.Json)
pub struct Post { title: str, pubDate: str, tags: Vec<str> = [] }
pub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> needs { std.sys.Fs } fails { bloodstro.content.ContentError, std.sys.IoError } {
    let posts: Vec<bloodstro.content.Entry<Post>> = bloodstro.content.collection<Post>("src/content/blog")?
    let out: Vec<bloodstro.rt.StaticPath> = []
    for p in posts { out.push(bloodstro.rt.StaticPath.of("slug", p.slug)) }
    out
}
let slug = ctx.param("slug")
let all: Vec<bloodstro.content.Entry<Post>> = bloodstro.content.collection<Post>("src/content/blog")?
let found: Vec<bloodstro.content.Entry<Post>> = []
for p in all { if p.slug == slug { found.push(p.clone()) } }
---
{found.map { p =>
  <Layout title={p.data.title}>
    <nav><ul>{p.headings.map { h => <li><a href={"#${h.slug}"}>{h.text}</a></li> }}</ul></nav>
    <article set:html={p.body_html}></article>
    <p>{p.data.tags.map { t => <span class="tag">{t}</span> }}</p>
  </Layout>
}}
```

```expect
FILE dist/blog/index.html
contains: <li><a href="/blog/second-post">Second post</a> (1 min)</li><li><a href="/blog/first-post">First post</a>
lacks: Work in progress
lacks: Ignored

FILE dist/blog/second-post/index.html
contains: <li><a href="#part-one">Part one</a></li><li><a href="#part-two">Part two</a></li>
contains: <h2 id="part-one">Part one</h2>
contains: <span class="tag">news</span>

FILE dist/blog/first-post/index.html
contains: <p>The <strong>first</strong> post.</p>
```

The pattern is the one Astro uses with `getStaticPaths` + `getCollection`. A static path can also
carry the entry itself via `.with_prop("entry", entry)` and the page reads `ctx.prop("entry")`, or the page
looks the entry up again by `slug` as above. The generated content store holds rendered Markdown
and default Markdoc HTML. When a project has a Markdoc config, the generated site renders
its Markdoc entries from stored source so it can call your components.

## The `Entry` type

| Field | Meaning (Astro equivalent) |
|---|---|
| `id`, `slug` | path without extension, each segment slugified, trailing `/index` dropped; a frontmatter `slug:` replaces both (`entry.id`) |
| `data: T` | the decoded frontmatter (`entry.data`) |
| `body_html` | rendered HTML (`render(entry)` → `<Content />`) |
| `headings: Vec<Heading>` | `{ depth, slug, text }` (`render(entry).headings`) |
| `raw` | the source text (`entry.body` is the body only in Astro) |
| `path`, `mtime`, `size`, `date`, `draft` | file path, modification time (ns), size, date string, draft flag |
| `words`, `reading_minutes`, `excerpt` | word count, words/200 rounded up, plain text of the first paragraph |

## Markdoc components

A `.mdoc` collection entry has `kind == "mdoc"`. For example, a callout can render a
Markdoc tag using a pure Bloodstro template. Create `markdoc.config.blood` at the project
root and register the component by its generated name.

```blood file=markdoc.config.blood group=markdoc
namespace site.markdoc

pub fn config() -> bloodstro.content.MarkdocConfig {
    bloodstro.content.MarkdocConfig {
        tags: [
            bloodstro.content.MarkdocTag {
                name: "callout"
                attrs: [bloodstro.content.MarkdocAttr { name: "kind", default: "note" }]
                component: .Some(site.c.markdoc__Callout.component)
            },
        ]
    }
}
```

```bstro file=src/markdoc/Callout.bstro group=markdoc
---
let kind = props.value("kind")
---
<aside data-kind={kind}><slot /></aside>
```

```md file=src/content/notes/intro.mdoc group=markdoc
---
title: Release notes
---
{% callout %}
Welcome to **Markdoc**.
{% /callout %}
```

```bstro file=src/pages/notes.bstro group=markdoc
---
@derive(std.Json)
pub struct Note { title: str }
let notes = bloodstro.content.collection<Note>("src/content/notes")?
---
{notes.map { note => <article set:html={note.body_html}></article> }}
```

```expect group=markdoc
FILE dist/notes/index.html
contains: <aside data-kind="note"><p>Welcome to <strong>Markdoc</strong>.</p></aside>
```

When this config file exists, templates under `src/markdoc/` receive
`bloodstro.content.MarkdocProps` automatically. Use `props.value("kind")` in template
expressions, where Bloodstro escapes the value. The default slot contains rendered child HTML.
These templates run without request context, component imports, scripts, scoped styles or islands.
The dev server watches the config and templates.

You can also supply a Blood function taking `bloodstro.content.MarkdocProps` and returning
trusted HTML. In a function, `props.attr("kind")` escapes text for HTML or a double-quoted
attribute, and `props.children` already contains rendered HTML. Only attributes declared in
`attrs` reach either form of component. Collection entries omit the outer Markdoc
`<article>` wrapper. To use the config with an explicit loader, set `loader.markdoc` to
the result of `site.markdoc.config()` before calling `collection_with`.

## Rules

- Files and directories whose names start with `_` or `.` are skipped.
- `draft: true` entries are dropped.
- Raw HTML in collection Markdown is **escaped** by default (Astro passes it through).
- Frontmatter can be YAML (`---`) or TOML (`+++`).
- Data collections: JSON, YAML and
  TOML files in a directory load with `bloodstro.content.data_collection<T>(dir)?` (glob), a single JSON/YAML/TOML
  file with `file_collection<T>(path)?` (Astro's `file()` loader), or your own function returning
  `Vec<bloodstro.content.RawEntry>` passed to `collection_from<T>(raw)?` (custom loader). Schema references to
  another collection are typed `bloodstro.content.Ref` (a string id in frontmatter, resolved with
  `resolve_reference<Other>(raw, entry.data.ref, path, "field")?` and `reference_exists`), and image schema
  helpers are typed `bloodstro.content.ImageRef` (resolved and checked with `resolve_image`). Typed
  `DataEntry<T>` lists also support `find_entry`, `get_entries`, `filter_entries` and `in_collection`.

## Schema errors

A frontmatter value that does not fit the struct fails the build with the file and line
(`error: content error in src/content/blog/bad.md:2: expected str, found Token.Number`):

```md file=src/content/blog/bad.md group=bad
---
title: 42
pubDate: 2025-01-10
---
x
```

```bstro file=src/pages/bad.bstro group=bad build fails="src/content/blog/bad.md:2: expected str, found Token.Number"
---
@derive(std.Json)
pub struct Post { title: str, pubDate: str }
let posts: Vec<bloodstro.content.Entry<Post>> = bloodstro.content.collection<Post>("src/content/blog")?
---
<p>{posts.len()}</p>
```

## RSS and sitemaps

`bloodstro.content.rss(site, items)` and `bloodstro.content.sitemap(site, urls)` build the XML; serve it from
an [endpoint](endpoints.md):

```blood file=src/pages/rss.xml.blood group=rss
namespace site.rss

@derive(std.Json)
pub struct Post { title: str, pubDate: str }

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Fs } {
    let posts = try { bloodstro.content.collection<Post>("src/content/blog")? } catch { _ => return http.Response.text(500, "content error") }
    let items: Vec<bloodstro.content.RssItem> = []
    for p in posts {
        items.push(bloodstro.content.RssItem { title: p.data.title.clone(), link: "/blog/${p.slug}", pub_date: p.data.pubDate.clone() })
    }
    let site = bloodstro.content.Site { title: "My blog", description: "Notes", url: ctx.site.clone() }
    let xml = try { bloodstro.content.rss(site, items)? } catch { _ => return http.Response.text(500, "feed error") }
    http.Response.text(200, xml).with_content_type("application/xml")
}
```

```md file=src/content/blog/hello.md group=rss
---
title: Hello & welcome
pubDate: 2025-01-10
---
Hi.
```

```expect
FILE dist/rss.xml
contains: <title>Hello &amp; welcome</title>
contains: <link>https://example.com/blog/hello/</link>
contains: <pubDate>Fri, 10 Jan 2025 00:00:00 GMT</pubDate>
```
