# bloodstro.content

Markdown, frontmatter, content collections, MDX conversion, RSS and sitemap for Bloodstro.
Package `bloodstro.content`, namespace `bloodstro.content`. Deps: `md`, `yaml`, `syntax` (all pure
Blood, no capabilities). Test dep: `xml`. Collections need `std.sys.Fs`.

## Testing

```text
bash bloodstro/content/scripts/standalone.sh test   # blood test in a private copy of the package
bash bloodstro/content/scripts/parity.sh            # markdown output against Astro 7.5.3's processor
bash bloodstro/content/scripts/xmllint_feeds.sh     # xmllint --noout on generated feeds and sitemaps
```

`standalone.sh` copies the package to a scratch workspace (`$BS_CONTENT_WS`, default `/tmp/bs-content-ws`) so it
runs without the sibling workspace members; `blood test` from the workspace works too. `parity.sh` compares the
Markdown of a directory (default: the Astro twin's blog content) with Astro 7's processor and needs Node;
`xmllint_feeds.sh` needs `libxml2-utils`.

## API

Markdown (`markdown.blood`)
- `render_markdown(src, MarkdownOptions) -> Rendered { html, headings, words, reading_minutes, excerpt }`
- `markdown_to_html(src) -> str`
- `MarkdownOptions { smartypants, highlight, heading_ids, footnotes, external_links, allow_html }`
  (defaults: true, true, true, true, **false**, **false**)
- `render_markdown_shared(src, opts, mut Slugger)`: unique heading ids across several calls
- `Heading { depth, slug, text }` (same shape as Astro's `headings`), `heading_slug(text)`, `Slugger`
- `make_excerpt(inner_html)`

Highlighting (`highlight.blood`)
- `highlight_block(code, lang) -> str`, `highlight_into(mut Bytes, code, lang)`, `highlight_css() -> str`,
  `is_known_language(name)`, `tone_class(Tone)`

Frontmatter (`frontmatter.blood`)
- `split_frontmatter(path, src) -> Split { yaml, body, body_line, has_frontmatter }`
- `yaml_to_json(path, yaml_text, first_line) -> str`
- `decode_frontmatter<T>(path, json)`, `decode_frontmatter_at<T>(path, json, yaml, first_line)`,
  `parse_document<T>(path, src) -> (T, Split)`, `frontmatter_info(json)`
- `ContentError { path, field, line, message }` with `.format()`

Collections (`collection.blood`)
- `collection<T>(dir) -> Vec<Entry<T>>`, `collection_with<T>(dir, mut Loader)`,
  `get_entry<T>(dir, id, mut Loader) -> Option<Entry<T>>`, `load_entry<T>`,
  `list_content_files(dir)`, `sort_by_date(mut entries, newest_first)`, `entry_id(rel_path)`
- `Entry<T> { id, slug, path, data, body_html, bstro, headings, raw, mtime, size, draft, date, words,
  reading_minutes, excerpt, kind, rendered_fresh }`
- `Loader { opts, include_drafts, cache }`, `Cache.memory()`, `Cache.on_disk(dir)`, `cache.save()`,
  `cache.is_fresh(path, mtime, size)`, counters `hits`, `misses`, `discarded`
- `content_hash(text, salt)`

MDX (`mdx.blood`)
- `mdx_to_bstro(src) -> str fails { ContentError }`
- `mdx_compile(path, src, opts) -> MdxResult { bstro, headings, frontmatter_json, layout, words, reading_minutes }`

Feeds (`feeds.blood`)
- `rss(Site, Vec<RssItem>) -> str fails { ContentError }`, `rss_with_path(site, items, feed_path)`
- `sitemap(Site, Vec<SitemapUrl>) -> str fails { ContentError }`
- `iso_to_rfc822(iso)`, `iso_to_epoch(iso)`, `absolute_url(site_url, link)`, `encode_url`, `cdata`

All of these `fails { ContentError }` helpers are intended to be called with `?` from generated code.

Other modules:

- `loader.blood`: the Content Layer loader API (`LoaderContext`, `ctx.store`, `ctx.log`). The store persists
  between builds and keeps a digest per entry, so `store.set` reports whether an entry really changed.
- `live.blood`: live collections (`LiveLoad`, `get_live_collection<T>`, `get_live_entry`): entries fetched at
  request time, validated against `T`, returned in Astro's result shapes with `error` instead of a throw.
- `sanitize.blood`: an HTML sanitiser with `sanitize-html`'s defaults, for RSS `content`.
- `mdoc.blood`: Markdoc (`.mdoc`): tags, variables, `if`/`else`, annotations and partials, with tags mapped to
  HTML elements by `MarkdocConfig`.
- `satteri.blood`: renders a non-default `markdown()` config through Astro's own processor in node at build
  time, with a disk cache keyed by content and options.

## Markdown behavior

`pkg/md` (GFM flavor) parses and renders; `markdown.blood` then makes one pass over the HTML.
Output was compared byte for byte with Astro 7.5.3's own processor (satteri) on the 12 demo
posts and on stress documents (nested lists, quotes, apostrophes, tables, footnotes, reference
links, entities): `scripts/parity.sh` reports SAME for all, with code blocks and `<img>` masked
because highlighter markup and image handling differ by design.

| Feature | Notes |
|---|---|
| CommonMark + GFM | tables (`style="text-align: x"`), `<del>`, task lists (`contains-task-list`, `task-list-item`), extended autolinks |
| Heading ids and TOC | GitHub slugger rules (`-1`, `-2` suffixes), `Rendered.headings` |
| Smartypants | curly quotes, `--` en dash, `---` em dash, `...` ellipsis, elisions (`'tis`, `'90s`). Code is untouched. Same output as Astro's default |
| Footnotes | `[^id]` / `[^id]: text` rendered like `remark-gfm` (`user-content-fn-*`, backrefs, `section.footnotes`); added to `headings` as `footnote-label`, as Astro does |
| External links | `external_links: true` adds `target="_blank" rel="noopener noreferrer"` to absolute http(s) links. Off by default (Astro has no such default) |
| Raw HTML | **Escaped by default.** Astro passes raw HTML through. Set `allow_html: true` to match Astro for trusted content. Dangerous URL schemes (`javascript:`) are refused in both modes by `pkg/md` unless `allow_html` |
| Void tags | `<br>`, `<hr>`, `<img ...>` (HTML5, like Astro) |
| Reading time | words / 200 rounded up, at least 1 (words include code) |
| Excerpt | plain text of the first paragraph, cut at a word boundary near 160 characters |

## Syntax highlighting

Fenced code is lexed at build time. `pkg/syntax` lexes Blood, Rust, JS/TS/JSX/TSX, Python, shell, JSON,
C/C++, SQL and diff; `lex.blood` adds CSS/SCSS/Less, HTML/XML (with embedded `<script>` and `<style>`),
YAML, TOML/INI, Markdown, Go, Java, C#, Kotlin and Swift. Names and aliases: `highlight_languages()`.
Unknown languages render as plain lines. Output mirrors Shiki's shape (`<span class="line">` per line)
in three styles chosen by `MarkdownOptions.theme` (or `highlight_block_themed(code, lang, theme)`):

| `theme` | Output |
|---|---|
| `THEME_CLASSES` (default) | `<pre class="bs-code" data-language="rust" tabindex="0"><code><span class="line"><span class="tok-keyword">fn</span>...` styled by `highlight_css()` |
| `THEME_CSS_VARIABLES` (`theme_id("css-variables")`) | exactly Astro's `css-variables` markup: `<pre class="astro-code css-variables" style="background-color:var(--astro-code-background);color:var(--astro-code-foreground); overflow-x: auto;" ...>` and `<span style="color:var(--astro-code-token-keyword)">`. Variable names are Shiki's css-variables theme with Astro's prefix: `foreground background token-constant token-string token-comment token-keyword token-parameter token-function token-string-expression token-punctuation token-link token-inserted token-deleted` |
| `github-dark`, `github-light`, `dracula`, `nord`, `one-dark-pro`, `vitesse-dark`, `monokai` | inline hex colors from the theme palette, `<pre class="astro-code github-dark" style="background-color:#24292e;color:#e1e4e8; overflow-x: auto;">` |

Themes are swappable: `theme_vars_css("nord", ":root")` returns the variable rule for a palette and
`css_variables_css()` a ready stylesheet (GitHub light, dark under `prefers-color-scheme` or
`[data-theme=dark]`). The same markup works with any palette, so a site can switch themes without
re-rendering. Token to color mapping follows the scope groups of Shiki's css-variables theme (keywords and
operators, string and tag, comment, constant/number, function/type/attribute, parameter, link).

Accuracy: these are line lexers, not TextMate grammars. Against Astro 7.5.3 (`shikiConfig.theme: "css-variables"`)
the JSON output is byte-identical (tested), JS/TS/Rust/Python/Bash agree on keywords, strings, comments and
numbers but not on binding names and type names that a TextMate grammar scopes by context
(`conformance/areas/content_highlight.py` checks the code text of 18 languages against Astro and that each is tokenized).

Class output: `tok-keyword tok-string tok-comment tok-number tok-type tok-function tok-property tok-parameter
tok-variable tok-constant tok-operator tok-punctuation tok-addition tok-deletion tok-info tok-tag tok-attr tok-key
tok-link tok-heading`. `highlight_css()` returns the class stylesheet: GitHub light by default, dark via
`prefers-color-scheme` or `[data-theme=dark]`, every color a `--bs-*` custom property.

## Frontmatter

YAML via `pkg/yaml`, converted to JSON and decoded by `@derive(std.Json)` into the user's struct:

```blood
@derive(std.Json)
pub struct Post { title: str, pubDate: str, tags: Vec<str> = [], @std.Json(default: true) description: Option<str> }
let posts: Vec<bloodstro.content.Entry<Post>> = bloodstro.content.collection<Post>("src/content/blog")?
```

Schema errors name file, field and line, for example
`content/blog/x.md:1: frontmatter field `title`: required field is missing (expected str)` and
`p.md:3: frontmatter field `views`: expected u64, found Token.Str`. Invalid YAML reports the file line.
`std.Json` supplies the schema: field defaults, `Option`, `@std.Json(rename: ..)`.

## Collections

- Files: `.md`, `.mdx`, `.markdown` under the directory, recursive, sorted by path. Names starting
  with `_` or `.` are skipped (also directories), like the usual Astro glob `**/[^_]*.{md,mdx}`.
- `id` and `slug`: path without extension, each segment slugged with the heading slugger, trailing
  `/index` dropped (`guides/Getting Started.md` becomes `guides/getting-started`,
  `guides/index.md` becomes `guides`). A frontmatter `slug:` replaces both.
- Drafts (`draft: true`) are dropped unless `loader.include_drafts`.
- `date` is read from `date`, `pubDate` or `publishDate`; `sort_by_date` sorts ISO strings, ties by id.
- `get_entry` tries `id.md`, `id.mdx`, `id/index.md`, `id/index.mdx`, then scans for a `slug`.
- `Entry.mtime` (ns since epoch) and `Entry.size` come from `stat`.

### Incremental builds and the cache

Every file is read, then the body is hashed (two seeded xxh64 passes, 128 bits) together with the
render options. A record with the same hash supplies `body_html`, `headings`, `words`, `excerpt` and
the converted `.bstro`, so nothing is re-rendered (`Entry.rendered_fresh == false`,
`cache.hits += 1`). Changing any render option invalidates everything. `Cache.on_disk(dir)` loads
`dir/content-cache.json` and `cache.save()` writes it; a corrupt or old-version file is discarded
(`cache.discarded`). `cache.is_fresh(path, mtime, size)` lets a build tool skip whole pages whose
source did not change without reading them. Frontmatter is always re-parsed and re-validated
(cheap, and the schema may have changed).

## Watching loader inputs during development

A loader can register files anywhere it reads them, including paths outside `src/`.
Call `watcher.add` before reading a custom input. `file_loader` automatically registers
its input even when the file contains zero entries.

```blood
pub fn load_people() -> bloodstro.content.LoadReport needs { std.sys.Fs } fails { bloodstro.content.ContentError } {
    let c = bloodstro.content.LoaderContext.open("people", ".bloodstro/data-store")
    bloodstro.content.file_loader(mut c, "feed/people.json")?
    c.watcher.add("feed/label.txt")
    c.log(std.sys.Fs.read_text("feed/label.txt") ?? "no label")
    c.finish()?
}
```

`finish()` saves changed data and registers the collection's current inputs for the
running `bloodstro dev` session. Use project-relative or absolute file paths. The dev
server polls file size and modification time. Creating, editing or deleting a watched
file triggers a full reload. Watching begins when the loader runs, typically on the
first request to the page. These registrations cover individual files, without globs
or recursive directory scans.

## Data collections (`data.blood`, `toml.blood`, `imginfo.blood`)

JSON, YAML and TOML data, validated against a `@derive(std.Json)` struct. Every loader produces
`RawEntry { id, json, path }` values and `decode_entries<T>` checks them, so a schema failure names the file,
the field and the entry id (`src/data/authors/bad.json: entry `bad`, field `born`: expected u64, found Token.Str`).

| Astro | Bloodstro |
|---|---|
| `glob({ pattern: "**/*.{json,yaml,toml}", base })` | `data_collection<T>(dir) -> Vec<DataEntry<T>>`; id = path without extension, slugged, `_`/`.` names skipped |
| `file("src/data/x.json")` | `file_collection<T>(path)`: a top-level array (each element has an `id` string or number) or object (keys are ids); `.json`, `.yaml`/`.yml`, `.toml` |
| custom loader function | any function returning `Vec<RawEntry>` (`RawEntry.new(id, json, label)`), validated with `collection_from<T>(raw)` |
| `reference("authors")` | field type `bloodstro.content.Ref` (a plain id string in the data); `resolve_reference<T>(glob_raw(dir)?, ref, path, field)?` fails with `reference `x` does not exist` |
| `image()` | field type `bloodstro.content.ImageRef` (path relative to the data/content file); `resolve_image(file, ref, field)?` returns `ImageInfo { width, height, format }` or fails when the file is missing or is not an image |

`DataEntry<T> { id, path, data, mtime, size }`, `find_entry<T>(entries, id)`, `glob_raw(dir)`, `file_raw(path)`,
`image_info(bytes)` (PNG, JPEG, GIF, WebP VP8/VP8L/VP8X, BMP and SVG sizes from the header).
TOML is converted by `toml_to_json(path, text, first_line)` (own parser: tables, arrays of tables, dotted and
inline tables, all string forms, hex/octal/binary ints, date-times as strings, `inf`/`nan` as strings; errors name file and line).
Not supported: Astro's `{ collection, id }` object form of `reference()` (use the id string), `parser` option of `file()` (the extension picks the parser).

### TOML frontmatter

`+++` fences work like `---`: `split_frontmatter` converts the TOML block to YAML flow lines (`key: <json>`) in
`Split.yaml` (`Split.format == "toml"`), so decoding, `fm_*` variables in MDX and drafts/dates behave the same.
Line numbers in schema errors count lines of the converted block.

## MDX to .bstro

`mdx_to_bstro(src)` returns `.bstro` source:

- `import X from '../x.astro'` lines move to the `.bstro` frontmatter block (quotes normalized,
  `.astro` becomes `.bstro`). `export const a = 1` lines become `let a = 1` (the expression must
  be Blood).
- The frontmatter block gets `let frontmatter_json: str = r#"{...}"#` and one `let fm_<key>` per
  scalar key (`fm_title: str`, `fm_views: i64`, `fm_draft: bool`).
- A `layout: ../layouts/Post.astro` key adds `import MdLayout from "../layouts/Post.bstro"` and wraps
  the body in `<MdLayout frontmatter_json={frontmatter_json} title={fm_title} description={fm_description}>`
  (`title` and `description` only when present).
- Markdown is rendered to HTML at conversion time. Component tags (capitalized or dotted names, props
  with strings, `{expr}`, multi-line tags) pass through verbatim, with their markdown children
  rendered between them. `<Callout kind="x">Short *inline*</Callout>` on one line keeps its child inline.
  `{expr}` in prose and inline `<Badge/>` tags pass through verbatim; `\{` gives a literal brace.
- Literal `{` and `}` in generated HTML (including code blocks) are emitted as `{"{"}` and `{"}"}` so the
  `.bstro` parser keeps them as text.
- Fixture: `fixtures/Callout.bstro` and `fixtures/post.mdx`; the conversion is tested in `src/mdx_tests.blood`.

The satteri MDX engine in Astro 7 also wraps nested markdown children in `<p>` when they sit on
their own lines; this converter does the same.

## RSS and sitemap

`rss` writes RSS 2.0 with `atom:link rel=self`, `guid isPermaLink`, `pubDate` in RFC 822 GMT (offsets
applied), categories and `content:encoded` in CDATA (`]]>` split safely). `sitemap` writes a `urlset`
0.9 with `lastmod`, `changefreq` and `priority` validated. Text is XML-escaped and control
characters are dropped. URLs are resolved against `Site.url` and percent-encoded. Invalid dates fail with
`ContentError` naming the item. Validation: the tests scan the XML with `pkg/xml`;
`scripts/xmllint_feeds.sh` also runs `xmllint --noout` (install `libxml2-utils`) on generated files.

## Benchmark

1,000 synthetic posts, 3.6 MB of markdown (3.6 KB each: 4 sections with lists, tasks, footnotes,
autolinks and smart punctuation, a table, three highlighted code blocks, a quote), 493,000 words,
10.7 MB of HTML out. Machine: Intel Core (Haswell, no TSX) 6 vCPU, 11 GB RAM, Linux, blood 0.0.19
native release build, single thread. Median of five runs, ranges in parentheses:

| Stage | Time |
|---|---|
| `pkg/md` only (read + split frontmatter + GFM to HTML) | 21 ms (18-47) |
| Full cold pipeline (frontmatter YAML + JSON decode, md, heading ids, smartypants, footnotes, highlighting, hash) | **121 ms** (104-164) |
| Warm, same process (1000 cache hits) | 16 ms (15-22) |
| Warm, new process, loading the 1000-record disk cache | 43 ms (41-44) |
| One file edited, rest cached | 25 ms (24-30) |

That is about 0.12 ms per file cold. For reference, Astro 7.5.3's markdown processor
(`@astrojs/markdown-satteri` with Shiki, node 26, same 1,000 bodies, render only, grammars warmed, init 70 ms
excluded) took 2,284 ms (2,222-2,588), producing 10.78 MB of HTML. The comparison is not like for like:
Shiki is a TextMate engine with inline-colored output, `pkg/syntax` is a line lexer with CSS classes.

Reproduce: `bloodstro/content/bench/run.sh` (builds the benchmark in a throwaway workspace, `$BS_BENCH_WS`, and runs it), then
`node bloodstro/content/bench/astro_md.mjs` for the Astro number (reads the posts directory the benchmark wrote, by default
`/tmp/bs-bench-posts`; pass a directory to change it).

## Known limits

See [../GAPS.md](../GAPS.md). The highlighter is a line lexer, not a TextMate engine; MDX
expressions are Blood, not JavaScript; `mdx_to_bstro` has no JS `export function` support.
