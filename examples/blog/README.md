# Blog

A static blog: Markdown posts in a content collection, one page per post, an RSS endpoint and a sitemap.
The build writes every page to `dist/`, so the site can be hosted on any static file server.

## Commands

Run these from inside this directory, with `bloodstro` on `PATH`.

| Command | Action |
| :------ | :----- |
| `bloodstro dev` | Start the dev server with live reload |
| `bloodstro build` | Build the static site into `dist/` |
| `bloodstro preview` | Serve the built site locally |
| `bloodstro check` | Type-check pages, components and content types without building |

## Project structure

```text
/
├── bloodstro.config.blood
├── public/
│   └── favicon.svg
└── src/
    ├── components/
    │   └── PostCard.bstro
    ├── content/
    │   └── blog/
    │       ├── first-post.md
    │       └── second-post.md
    ├── layouts/
    │   └── Base.bstro
    ├── lib/
    │   └── posts.blood
    ├── pages/
    │   ├── blog/
    │   │   └── [slug].bstro
    │   ├── index.bstro
    │   └── rss.xml.blood
    └── styles/
        └── global.css
```

## What this demonstrates

- [Content collections](../../docs/guides/content-collections.md#querying-a-collection): every file in
  `src/content/blog` is loaded and sorted by date in `src/lib/posts.blood`.
- [A typed frontmatter schema](../../docs/guides/content-collections.md): the `Post` struct is the schema;
  a post that does not fit it fails the build with the file and line.
- [Dynamic routes](../../docs/guides/routing.md#dynamic-routes-and-get_static_paths): `blog/[slug].bstro`
  lists one static path per post in `get_static_paths`.
- [Rendering Markdown into a page](../../docs/guides/components.md#template-expressions): the post body
  arrives as `entry.body_html` and is written with `<Fragment set:html={...} />`.
- [Endpoints](../../docs/guides/endpoints.md): `src/pages/rss.xml.blood` answers `/rss.xml` with
  [`bloodstro.content.rss`](../../docs/guides/content-collections.md#rss-and-sitemaps).
- [A sitemap](../../docs/guides/configuration.md): the `sitemap` setting writes `sitemap-index.xml` and
  `sitemap-0.xml` from the prerendered paths.

## Adding a post

Create a Markdown file in `src/content/blog` with `title`, `pubDate` and `description` in its frontmatter,
then run `bloodstro build`. The list page, the post page, the feed and the sitemap pick it up.
