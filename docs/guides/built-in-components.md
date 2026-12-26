# Built-in components

`<Code>`, `<Image>`, `<Picture>`, `<Debug>`, `<Font>`, `<ResponsiveImage>` and `<ResponsivePicture>`
are available in every `.bstro` file without an import, like Astro's `astro:components` and `astro:assets`.
They run at build time (or per request in on-demand pages) and emit plain HTML.

## `<Code>`

Highlights a string with the built-in lexer. By default it renders Shiki's `github-dark` theme with
inline token colors (`<pre class="... astro-code github-dark">`) and needs no stylesheet. `<Code>` has no
`theme` prop of its own (Markdown fence themes are set with `markdown()` — see
[Markdown](markdown-mdx.md#syntax-highlighting)). `<Code>`'s block extras (line numbers, `mark`, `wrap`)
use classes styled by `bloodstro.extras.code.extra_css()`.

| Prop | Default | |
|---|---|---|
| `code` | required | source text |
| `lang` | `"plaintext"` | any language in `bloodstro.content.highlight_languages()` — Blood, Rust, JS/TS/JSX/TSX, JSON, Python, shell, C/C++, SQL, diff, CSS, HTML, YAML, TOML, Go, Java and more (others render unclassed) |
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
contains: astro-code github-dark
contains: class="line highlighted"
contains: <code class="bs-code-inline" data-language="rust">
```

Inline `<Code>` emits `<code class="bs-code-inline" data-language="...">` with `tok-*` token classes, which
are colored by `bloodstro.content.highlight_css()` (see [Markdown and MDX](markdown-mdx.md#syntax-highlighting)).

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
| `format` | `""` | `jpeg`, `png`, `webp` (lossy with `quality` by default), `avif`, `qoi`, or `auto` | 
| `quality` | `80` | quality for lossy formats (JPEG, lossy WebP) |
| `fit` | `"cover"` | `cover`, `contain`, `fill`, `inside` |
| `layout` | `""` (or `image().layout`) | `"none"`, `"constrained"`, `"fixed"` or `"full-width"` — sets `widths`/`sizes` and layout CSS |
| `sizes`, `class` | `""` | written through |
| `loading`, `decoding` | `"lazy"`, `"async"` | |
| `priority` | `false` | `loading="eager"` and `fetchpriority="high"` |

`<Picture>` takes the same props plus `formats` (comma-separated `<source>` formats, default `"webp"`),
`fallbackFormat` and `fallback` (the `<img>` format). `objectFit`/`position` (and `object_fit` in
`image()` config) and `dangerously_process_svg` in `image()` config are also supported.

More than the basics above:

- **WebP and AVIF**: WebP re-encodes are lossy with `quality` unless lossless is requested; AVIF is encoded
  with `avifenc` (from `BLOODSTRO_AVIFENC` or PATH) and falls back to writing WebP with a warning on stderr
  when `avifenc` is not installed.
- **EXIF orientation** is applied to JPEG photos when rotating/resizing.
- **Markdown images** (`![pic](./x.png)` in `.md`/collections) are processed and emitted as fingerprinted
  assets (see `PARITY_PLAN.md` rows 35/217).
- **On-demand and remote images** are served by the image endpoint (`/_image` by default, set by
  `image().endpoint_route`) with remote hosts restricted by `image().domains` and `image().remote_patterns`.
  Custom image services implement the image service trait via `image().service`, and a `noop` passthrough
  service is included. `<Image src=...>` in templates reads a local project file path.
