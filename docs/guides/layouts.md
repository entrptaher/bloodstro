# Layouts

A layout is an ordinary component that renders the page shell and puts the page content where its
`<slot />` is. By convention layouts live in `src/layouts/`. The starter project has one:

```bstro file=src/layouts/Base.bstro group=layout
---
import "../styles/global.css"
struct Props { title: str, description: str = "A Bloodstro site" }
let { title, description } = props
---
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{title}</title>
    <meta name="description" content={description}>
    <link rel="canonical" href={ctx.absolute_url(ctx.path)}>
    <meta property="og:title" content={title}>
  </head>
  <body>
    <header><slot name="header"><a href="/">Home</a></slot></header>
    <main><slot /></main>
  </body>
</html>
```

```bstro file=src/pages/index.bstro group=layout
---
import Layout from "../layouts/Base.bstro"
---
<Layout title="Home" description="Welcome">
  <h1>Hello</h1>
  <style is:global>h1 { color: red }</style>
</Layout>
```

```expect
FILE dist/index.html
contains: <!DOCTYPE html><html lang="en">
contains: <title>Home</title>
contains: <meta name="description" content="Welcome">
contains: <link rel="canonical" href="https://example.com/">
contains: <header><a href="/">Home</a></header>
contains: <main><h1>Hello</h1></main>
contains: <style
```

Styles (inlined in `<style>` when small, or linked `/_bs/p.<hash>.css` stylesheets when larger) and any
hoisted `<script type="module">` are inserted into `<head>` for you. A page whose root element is not
`<html>` gets no `<!DOCTYPE>` and no `<head>` wrapper.

## Nesting layouts

Layouts can wrap other layouts. Pass props through and forward the slot:

```bstro file=src/layouts/Post.bstro group=layout
---
import Base from "./Base.bstro"
struct Props { title: str, date: str }
let { title, date } = props
---
<Base title={title}>
  <article><h1>{title}</h1><time datetime={date}>{date}</time><slot /></article>
</Base>
```

```bstro file=src/pages/first-post.bstro group=layout
---
import Post from "../layouts/Post.bstro"
---
<Post title="First post" date="2025-01-02"><p>Body text.</p></Post>
```

```expect
FILE dist/first-post/index.html
contains: <title>First post</title>
contains: <article><h1>First post</h1><time datetime="2025-01-02">2025-01-02</time><p>Body text.</p></article>
```

## Markdown layouts

A Markdown or MDX page selects a layout with a `layout:` frontmatter key. The layout receives the
props `title` and `description` (when present in the frontmatter) and `frontmatter_json`, the whole
frontmatter as a JSON string, so it must declare them with defaults:

```bstro file=src/layouts/Md.bstro group=mdlayout
---
struct Props { frontmatter_json: str = "", title: str = "", description: str = "" }
let { title, description } = props
---
<html lang="en"><head><title>{title}</title><meta name="description" content={description}></head>
<body><article><slot /></article></body></html>
```

```md file=src/pages/note.md group=mdlayout
---
layout: ../layouts/Md.bstro
title: A note
description: Short
---
# Heading

Text.
```

```expect
FILE dist/note/index.html
contains: <title>A note</title>
contains: <article><h1 id="heading">Heading</h1><p>Text.</p></article>
```

A layout path written as `.astro` is read as `.bstro`, so content copied from an Astro project works
unchanged. More in [Markdown and MDX](markdown-mdx.md).
