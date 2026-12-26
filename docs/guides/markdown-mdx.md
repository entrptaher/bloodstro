# Markdown and MDX

Markdown is rendered at build time by `bloodstro.content` (GFM: tables, task lists, strikethrough,
autolinks) with Astro's defaults: smart punctuation, GitHub-style heading ids (`-1`, `-2` for
duplicates), footnotes, and syntax highlighting. The output was compared with Astro 7.5.3's processor on
the demo posts (see `bloodstro/content/README.md`).

## Markdown pages

A `.md` file in `src/pages` is a route. Its frontmatter may name a [layout](layouts.md). Raw HTML in
Markdown pages passes through, as in Astro.

```md file=src/pages/guide.md group=mdpage
---
title: Guide
---
# Install the "thing"

Run it -- then wait... Done.

| a | b |
|---|:-:|
| 1 | 2 |

- [x] task
- ~~gone~~

<span class="raw">inline html</span>

Footnote here.[^1]

[^1]: The note.

~~~js
const x = 1 // comment
~~~
```

```expect
FILE dist/guide/index.html
contains: <h1 id="install-the-thing">Install the “thing”</h1>
contains: Run it – then wait… Done.
contains: <th style="text-align: center">b</th>
contains: <li class="task-list-item"><input type="checkbox" checked disabled> task</li>
contains: <del>gone</del>
contains: <span class="raw">inline html</span>
contains: user-content-fn-1
contains: <pre class="astro-code github-dark"
contains: data-language="js"
```

A Markdown page without `layout:` renders only its body HTML, with no `<html>` shell.

### Syntax highlighting

By default, fenced code is highlighted like Shiki's `github-dark` theme into
`<pre class="astro-code github-dark" ...>` with inline token colors and `data-language` — no stylesheet is
needed. Tokenization is done by Bloodstro's native lexer (`bloodstro.content.highlight_languages()`:
Blood, Rust, JS/TS/JSX/TSX, JSON, shell, Python, C/C++, SQL, diff, CSS, HTML/XML, YAML, TOML, Markdown, Go,
Java, C#, Kotlin, Swift and aliases; others render as plain text), not TextMate grammars.

Markdown options are configured in `bloodstro.config.blood` with
`pub fn markdown() -> bloodstro.content.MarkdownConfig` (`gfm`, `smartypants`, `syntax_highlight` —
`"shiki"`, `"prism"` or `"false"` — and `shiki_config`, a JSON object string such as
`{"theme":"dracula"}` or `{"theme":"css-variables"}` or `{"theme":"classes"}`). Non-default `markdown()`
options are rendered through Astro's own installed Sätteri/Markdown processor in node at build time to
match its HTML byte for byte (cached on disk by content and options). Built-in theme ids in
`bloodstro.content` are `"classes"`, `"css-variables"`, `github-dark`, `github-light`, `dracula`, `nord`,
`one-dark-pro`, `vitesse-dark` and `monokai`.

With class-based highlighting (`"classes"`), blocks render `<pre class="bs-code" ...>` with `tok-*` classes,
styled by `bloodstro.content.highlight_css()` (GitHub light, dark with `prefers-color-scheme` or
`[data-theme=dark]`, colors as `--bs-*` custom properties). Put it in your global CSS once, for example from
a CSS endpoint:

```blood file=src/pages/code.css.blood group=hlcss
namespace site.codecss

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    http.Response.text(200, bloodstro.content.highlight_css()).with_content_type("text/css")
}
```

```expect
FILE dist/code.css
contains: .tok-keyword
```

## MDX

`.mdx` pages (and `.mdx` entries in collections) are converted to `.bstro` and compiled like any
component. Supported:

- `import X from "../components/X.bstro"` (an `.astro` path is read as `.bstro`);
- `export const name = value` (becomes a `let`, so the value must be a Blood expression);
- `{expr}` in prose; frontmatter scalars are available as `fm_<key>` (`fm_title`);
- component tags with Markdown children (blank lines around the children, as in MDX);
- `{items.map((x) => <li>{x}</li>)}` and `x => ...` closures, plus lowercase HTML elements.

```bstro file=src/components/Callout.bstro group=mdx
---
struct Props { kind: str = "note", title: str = "" }
let { kind, title } = props
---
<aside class={"callout callout-$kind"}><strong>{title}</strong><div><slot /></div></aside>
```

```mdx file=src/pages/post.mdx group=mdx
---
title: "MDX with a Callout"
---
import Callout from '../components/Callout.astro'

export const answer: i64 = 41 + 1
export const items = ["alpha", "beta"]

# About this post

This post is called {fm_title}.

<Callout kind="warning" title="Heads up">

This is **markdown** inside a component.

</Callout>

The answer is {answer}.

<ul class="list">
  {items.map((item) => <li>{item}</li>)}
</ul>
```

```expect
FILE dist/post/index.html
contains: <p>This post is called MDX with a Callout.</p>
contains: <aside class="callout callout-warning"><strong>Heads up</strong><div><p>This is <strong>markdown</strong> inside a component.</p>
contains: <p>The answer is 42.</p>
contains: <li>alpha</li><li>beta</li>
```

An expression inside a heading (`# {fm_title}`) renders the value but derives the heading id from the
source text (`id="{fm_title}"`); keep expressions out of headings for now.

Element overrides are supported by exporting `export const components = { h1: H1, a: L }` at the top
level of an `.mdx` file (with `H1` and `L` imported components); `content_mdx` diffs this against
`@astrojs/mdx` for custom `h1`/`a`. Passing `components={...}` at a `<Content />` use site is not
expressible in `.bstro` (row 92). Other JavaScript beyond Blood expressions and `export const` bindings
(`export function`, `await`, ...) is not supported.
