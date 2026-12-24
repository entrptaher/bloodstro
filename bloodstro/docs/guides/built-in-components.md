# Built-in components

`<Code>`, `<Image>` and `<Picture>` are available in every `.bstro` file without an import, like
Astro's `astro:components` and `astro:assets`. They run at build time (or per request in on-demand pages)
and emit plain HTML.

## `<Code>`

Highlights a string with the same lexer as Markdown code fences.

| Prop | Default | |
|---|---|---|
| `code` | required | source text |
| `lang` | `"plaintext"` | `rust`, `blood`, `js`, `ts`, `python`, `sh`, `json`, `c`, `sql`, `diff` (others render unclassed) |
| `inline` | `false` | a `<code>` element instead of a `<pre>` block |
| `wrap` | `false` | wrap long lines |
| `line_numbers` | `false` | show line numbers |
| `mark` | `""` | lines to highlight, e.g. `"2,4-6"` |
| `title` | `""` | caption above the block, e.g. a file name |

```bstro file=src/pages/code.bstro group=code
---
import Layout from "../layouts/Base.bstro"
let snippet = "fn main() {\n    let x = 1\n}\n"
---
<Layout title="Code">
  <Code code={snippet} lang="rust" line_numbers mark="2" title="main.rs" />
  <p>Inline: <Code code="let a = 1" lang="rust" inline /></p>
</Layout>
```

```expect
FILE dist/code/index.html
contains: data-language="rust"
contains: main.rs
contains: <span class="tok-keyword">fn</span>
contains: <code class="bs-code-inline" data-language="rust">
```

The token classes need a stylesheet: `bloodstro.content.highlight_css()` (see
[Markdown and MDX](markdown-mdx.md#syntax-highlighting)).

## `<Image>`

Resizes and re-encodes a local image at build time, writes the variants to `/_bs/img/` with a content
hash in the name, and emits an `<img>` with `width`, `height` (no layout shift) and `srcset`. Re-encodes
are cached in `.bloodstro/cache/img`. `src` is a path relative to the project root.

```text file=src/assets/hero.png from=assets/hero.png group=image
(a 96x64 PNG; any PNG, JPEG, GIF, WebP, BMP or QOI works)
```

```bstro file=src/pages/image.bstro group=image
---
import Layout from "../layouts/Base.bstro"
---
<Layout title="Image">
  <Image src="src/assets/hero.png" alt="Hero" widths={[48, 96]} format="png" />
  <Picture src="src/assets/hero.png" alt="Hero" widths={[48]} formats="webp" fallback="png" />
</Layout>
```

```expect
FILE dist/image/index.html
contains: srcset="/_bs/img/hero-
contains: 48w, /_bs/img/hero-
contains: alt="Hero" width="96" height="64" loading="lazy" decoding="async"
contains: <picture><source type="image/webp" srcset="/_bs/img/hero-

EXISTS dist/_bs/img/hero-*-48x32.png

EXISTS dist/_bs/img/hero-*-48x32.webp
```

| Prop | Default | |
|---|---|---|
| `src` | required | image file, relative to the project root |
| `alt` | `""` | alt text |
| `width`, `height` | source size | output size (never upscaled) |
| `widths` | `[]` | widths for `srcset` |
| `densities` | `[]` | pixel densities for `srcset` (`[1, 2]`) |
| `format` | `"auto"` | `jpeg`, `png`, `webp` (lossless only), `qoi`, or `auto` (smallest) |
| `quality` | `80` | JPEG quality |
| `fit` | `"cover"` | `cover`, `contain`, `fill`, `inside` |
| `sizes`, `class` | `""` | written through |
| `loading`, `decoding` | `"lazy"`, `"async"` | |
| `priority` | `false` | `loading="eager"` and `fetchpriority="high"` |

`<Picture>` takes the same props plus `formats` (the `<source>` formats, default `"webp"`) and `fallback`
(the `<img>` format, default `"jpeg"`).

Limits: no AVIF, WebP is lossless only (often larger than JPEG for photos), EXIF rotation is not
applied, remote URLs are not fetched, and images in Markdown (`![](./x.png)`) are not processed.
