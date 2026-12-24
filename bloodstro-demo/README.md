# Field Notes: the Bloodstro demo

The same site as `../astro-compare` (URLs, text and equivalent HTML), built with Bloodstro. Content files in `src/content/blog` are copied unchanged
from the Astro twin. `FRAMEWORK_BUGS.md` lists every framework problem found while building it, `PROGRESS.md` the per-route proof commands.

```
bloodstro.config.blood      site, trailing_slash: .Never, redirect /posts/[slug] -> /blog/[slug]
src/lib/posts.blood         collection loading, sorting, tags, dates, reading time, TOC filter
src/layouts                 Base (head/SEO/OpenGraph), Post (MDX layout)
src/components              Header, Footer, PostCard, TagList, Callout, Article
src/islands                 Counter (client:visible), ThemeToggle (client:load), Search (client:idle): .bstro markup + .island.blood (wasm)
src/pages                   index, about, search, 404, blog/index, blog/[slug], blog/page/[page], tags/[tag], api/posts.json, rss.xml, sitemap.xml
src/middleware.blood        X-Powered-By: bloodstro, X-Request-Id
scripts/build.sh            static | server build (see below)
scripts/sync-mdx.sh         copies the 2 MDX posts into src/pages/blog with a `layout:` line (generated files, committed)
scripts/compare.py          text/head parity of every page against the Astro twin
test/routes.sh, test/islands.py
```

## Build and run

```bash
export PATH=$HOME/.blood/bin:$PATH
scripts/build.sh static && ../bloodstro/cli/out/bloodstro preview --port 4412     # dist/
scripts/build.sh server && ./dist/server --port 4411                               # dist/server + dist/client
test/routes.sh http://127.0.0.1:4411 server
../bloodstro/islands/.venv/bin/python test/islands.py http://127.0.0.1:4411
python3 scripts/compare.py                                                         # needs ../astro-compare/dist-static
```

`scripts/build.sh server` builds a staged copy in `.ssr/` because the CLI has no `--output` flag and `output: .Server` still prerenders every page
(FRAMEWORK_BUGS #3, #4): the copy gets `output: .Server` and `export prerender = false` in every `.bstro` page. Pages are therefore rendered per request.
`/api/posts.json`, `/rss.xml`, `/sitemap.xml` and the two MDX posts stay prerendered files in server output (FRAMEWORK_BUGS #8; MDX pages cannot take `export prerender`).

## Route table

| Route | Static output | Server output | Notes |
|---|---|---|---|
| `/` | works | works (on demand) | hero, 3 latest posts, tag cloud |
| `/about` | works | works | Counter island (`client:visible`) |
| `/blog`, `/blog/page/2`, `/blog/page/3` | works | works | 5 per page, `/blog/page/9` and `/blog/page/1` give the 404 page with status 404 |
| `/blog/[slug]` (12 Markdown posts) | works | works | highlighted code (CSS classes, not Shiki inline colors), TOC, reading time |
| `/blog/callouts-in-mdx` | works | prerendered file | `<Callout>` imported in MDX |
| `/blog/mixing-components-and-data` | partial | prerendered file | Callout works. The exported list renders, but the `<ul>`/`</ul>` tags show as literal text and the content file's JS arrow `(item) => <li/>` had to be rewritten to a Blood closure in the generated page copy (FRAMEWORK_BUGS #1, #2) |
| `/tags/[tag]` (9 tags) | works | works | unknown tag: 404 page |
| `/rss.xml`, `/sitemap.xml` | works | prerendered file | `bloodstro.content` feeds; RSS links have no trailing slash, the Astro twin's have one |
| `/api/posts.json` | works | prerendered file | same JSON as the twin |
| `/search` | works | works | Search island (`client:idle`) over `/api/posts.json` |
| `/404`, unknown paths | `404.html` (host decides the status; `/404` itself returns 200 on a static host) | 404 | |
| `/posts/<slug>` redirect | **missing**: no redirect page is written (FRAMEWORK_BUGS #6) | 301 to `/blog/<slug>` | |
| middleware headers | not applicable (no runtime) | works | `X-Powered-By: bloodstro`, `X-Request-Id` |

## Differences from the Astro twin (visible in the HTML)

* Scoped CSS uses `:where(.bs-hash)` classes; Astro uses `[data-astro-cid-hash]` attributes.
* CSS: the framework inlines the merged stylesheet (3.7 KB, under the 4 KB `inline_limit`) in `<head>`; the twin links four files.
* Code blocks: both use the default highlighting, Shiki's github-dark with inline colors (`pre.astro-code.github-dark`); token boundaries differ where the Bloodstro lexer and Shiki's grammars split differently. The docs use `css-variables` (their loader has hooks).
* Smart punctuation, heading ids and table markup follow Astro's processor (`bloodstro/content/scripts/parity.sh`).
* Islands are Blood compiled to wasm (about 30-40 KB each) plus a 2 KB loader; the twin uses custom elements in a few hundred bytes of JS.

## Benchmarks

`../bench/all-bloodstro.sh` (static, then server output) writes `../bench/results/bloodstro-*.json`; `../bench/RESULTS.md` compares them with Astro 7.5.3.
Short version from that run (6 vCPU Haswell, 64 connections, 30 s): cold build 13.1 s vs Astro 2.9 s (Bloodstro compiles the runtime from an empty store; Astro wins),
warm and one-post rebuilds 0.5 to 0.9 s vs about 2 s, SSR `/` 1,721 req/s vs 1,231 at 6.9 MB vs 343 MB RSS, but page weight is higher (33.6 KB vs 7.7 KB on `/`)
because every island ships a 22 to 30 KB wasm module plus the loader. Details and caveats are in `RESULTS.md`.

## Parity showcase pages (round 3)

Each page has a twin in `../astro-compare` and a check in `bloodstro/conformance/areas/demo_*.py`. Each check builds the real demo and the
real twin in `~/.cache/bs-demo/` and compares what a visitor gets: HTML text, head, headers, and behavior in Chromium.
On-demand pages live in `ondemand/pages/` (a static build refuses them, as Astro does without an adapter) and are copied into `src/pages`
for server builds only (`scripts/build.sh server`, the conformance `SsrDemo`); the twin's `astro.config.mjs` injects the same routes when
`ASTRO_OUTPUT=server`. The home page's "Parity with Astro" table is `src/data/parity.json`, written by `scripts/parity.py` from the check
results and full-page screenshot diffs at 1280 and 390 px (`scripts/parity/shots-all.sh`, `fullshot.py`). A row is green only when
its checks pass and, for pages with a twin, every diff is at most 0.5% of the pixels. The demo checks copy only git-tracked files.

| Page | Feature | Check |
|---|---|---|
| `/transitions`, `/transitions/<slug>` | `transition:name`, `animate`, `persist`, client router | `demo_transitions` 6/6 |
| `/directives` | `client:load/idle/visible` with options, custom `client:hover`, `client:only` fallback | `demo_directives` 3/3 |
| `/routes/*` | route priority: static, `[slug]`, `[...rest]`, `docs/[...rest]` | `demo_routes` 10/10 |
| `/paginate/[...page]` | Astro-shaped `paginate()` | `demo_paginate` 5/5 |
| `/cookies` (on demand) | cookie counter, per-page CSP with hashes | `demo_cookies` 6/6 |
| `/hello`, `/fr/hello` | i18n, `locale_url` switcher, fallback fr -> en | `demo_i18n` 4/4 |
| `/scripts` | bundled TypeScript module (needs esbuild), `import_glob_raw` | `demo_scripts` 3/3 |
| `/data` | JSON glob, YAML `file()` with `reference()`, TOML `file()` | `demo_data` 3/3 |
| `/island` (on demand) | `server:defer` greeting from the visitor cookie | `demo_island` 4/4 |
| `/session` (on demand) | session visit counter, regenerate, destroy | `demo_session` 4/4 |
| `/gallery`, `/gallery/notes` | `<Picture>`, Markdown images, `get_image()` thumbnail | `demo_gallery` 5/5 |
| `/sitemap-index.xml`, `/sitemap-0.xml` (static output; in server output nothing is prerendered, so the list is empty) | every prerendered page (`site.routes.prerender_paths`), i18n alternates; byte-equal to `@astrojs/sitemap` | `demo_sitemap` 3/3 |
| `/hooks` | Markdown source, HTML and heading-id hooks (twin: Sätteri plugins acting on the same markers) | `demo_hooks` 3/3 |
| `/fonts` | local font via the Fonts API (`render_family` / `<Font>`), preload | `demo_fonts` 3/3 |
| `/slots` | function slot rendered per item with `slots.render(name, args)`, named slot as a string | `demo_slots` 2/2 |
| `/styles`, `/styles/plain` | `scoped_style_strategy: .Attribute` (site-wide), `define:vars`, `.html` page | `demo_styles` 2/3 (#19) |
| `/docs/*` | Starlight-like docs theme: `docs` collection, grouped sidebar, On this page, `:::note` asides and `::::tabs` via Markdown hooks, build-time `/docs/search.json` + search box. Astro twin: a `docs` content collection of MDX files with `<Aside>` and `<Tabs>` components (plain Astro, no Starlight: installing it would change the shared `node_modules`); same 6 pages and `/docs/search.json`; checked against Starlight's documented behavior | `demo_docs` 6/6 |
| server build from another cwd | every page equal to the run from the project dir; home/bench data via build-time `import_raw` | `demo_cwd` 1/3 (#22, #23) |
| footer (every page) | typed public env `PUBLIC_EDITION` (set it in the build environment; default "first edition") | `demo_env` 1/1 |
| `/live` (on demand) | live collection: loader per request, cache tags, errors as values | `demo_live` 5/6 (#20) |
| `/cache` (on demand) | route cache rules, `X-Astro-Cache` | `demo_cache` 1/4 (#18) |

Run one check: `ONLY=demo_routes bash ../bloodstro/conformance/run.sh`. The demo-agent uses `~/.cache/bs-demo/conf.sh demo_routes`
with a CLI built from HEAD.
