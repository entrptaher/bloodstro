# astro-compare

The Astro 7.5.3 twin of the Bloodstro demo in `../bloodstro-demo`: the same pages, URLs and text, built with Astro, MDX,
`@astrojs/sitemap`, `@astrojs/rss` and `@astrojs/node`. The two sites are compared page by page: rendered HTML and text,
behavior in Chromium, and benchmarks.

## What it contains

- The same 14 posts (`src/content/blog`: 12 Markdown, 2 MDX) and 6 docs pages (`src/content/docs`) as the demo
- A page for every feature the demo shows: content collections, dynamic and rest routes, pagination, islands and client
  directives, slots, scoped styles, data collections, fonts, Markdown hooks, i18n (`en` and `fr`), redirects, RSS and sitemaps
- `src/ondemand`: the pages that exist only in the server build (cookies, session, live collections, route cache rules,
  actions, a deferred island and the auth gate); `astro.config.mjs` injects their routes when `ASTRO_OUTPUT=server`
- `directives-twin/` and `frameworks-twin/`: separate Astro projects for the `/directives`, `/react` and `/tailwind`
  pages, so the shared `node_modules` stays unchanged
- `src/data/compare`: the source snapshot that the demo's `/compare` pages render

## Project structure

```text
astro.config.mjs           output from ASTRO_OUTPUT, MDX, sitemap, fonts, env, redirects, i18n, cache and CSP
src/
  middleware.ts            request id, timing and the auth gate
  content.config.ts        blog and docs collections
  live.config.ts           live collection for /live
  layouts/                 Base, Docs, Md
  components/              Header, Footer, PostCard, TagList, Callout, Aside, Tabs, Counter, ThemeToggle, Search, BenchCard, CopyCode
  lib/                     posts.ts, docs.ts
  content/blog/            14 posts (12 Markdown, 2 MDX)
  content/docs/            6 docs pages
  data/                    authors/, notes/, bench.json, palette.toml, tags.yaml, parity.json, compare/
  assets/                  fonts, gallery
  styles/                  global, demo, home, post, docs, cards, search, showcase, bench, notfound
  scripts/ink.ts           bundled TypeScript module
  ondemand/                server-only pages and actions
  pages/                   index, about, search, 404, showcase, data, fonts, directives, hooks, scripts, slots, hello,
                           blog/ (index, [slug], page/), tags/, paginate/, docs/ ([...slug], search.json), routes/,
                           gallery/, styles/, transitions/, fr/hello, api/, rss.xml, sitemap.xml, compare/
directives-twin/           /directives twin with Preact (directives-twin/README.md)
frameworks-twin/           /react and /tailwind twin (frameworks-twin/README.md)
public/                    favicons, icons, webmanifest, fonts
```

## Commands

All commands run from the root of this project.

```text
npm install                      # dependencies (Astro 7.5.3, MDX, sitemap, RSS, Node adapter)
npm run dev                      # dev server on localhost:4321
npm run build                    # static output in dist-static/
npm run preview                  # serve dist-static/
ASTRO_OUTPUT=server npm run build  # server output in dist-ssr/ (@astrojs/node, standalone)
node dist-ssr/server/entry.mjs     # run the server build (HOST, PORT)
```

`astro.config.mjs` reads `ASTRO_OUTPUT`: static (`dist-static/`) by default, server (`dist-ssr/`) with the Node adapter in
standalone mode. The server build also adds the on-demand routes, the route cache rules, the Content-Security-Policy and
the `fr` to `en` fallback.
