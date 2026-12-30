# Field Notes: the Bloodstro demo

A content site built with Bloodstro. It serves the same URLs, text and equivalent HTML as the Astro 7.5.3 twin in
`../astro-compare`, so the two can be compared page by page: rendered HTML, browser behavior and benchmarks.
The posts in `src/content/blog` are copied unchanged from the twin.

For real sign-in and a shop, see [Stillroom](../examples/storefront/README.md). Field Notes keeps
the Astro twin's middleware exercise at `/admin`. Anyone can set its `bs_user` cookie.

## Explore the examples

Open `/examples` in Field Notes to browse the newsroom, Earth gallery, English and French atlas
and the [handbook](EARTH-AND-HANDBOOK.md). The server build also links the
[guestbook dashboard and component playground](ondemand/README.md).
These extra routes stay out of the sitemap compared with Astro. Stillroom runs separately so
the demo's public cookie exercise cannot grant access to an account.

## What it demonstrates

- Content collections: 14 posts (12 Markdown, 2 MDX) with tags, reading time, a table of contents, RSS and sitemaps
- Dynamic routes: `blog/[slug]`, paginated `blog/page/[page]`, `tags/[tag]`, rest routes under `routes/` and `docs/[...slug]`
- Layouts, slots and components, scoped styles, view transitions and the client router
- Islands: Counter (`client:visible`), ThemeToggle (`client:load`), BenchCard and CopyCode are `.bstro` templates with a
  `.island.blood` module compiled to WebAssembly; `/search` is a hand-written custom element
- Endpoints: `/api/posts.json`, `/rss.xml`, `/sitemap.xml`, `/sitemap-index.xml` with `/sitemap-0.xml`, `/docs/search.json`, `/api/time.json`
- Middleware: `X-Powered-By`, `X-Request-Id`, `Server-Timing` and a cookie gate on `/admin`
- Data loading: JSON glob, YAML and TOML files, raw imports and Markdown source hooks
- A CMS-fed section: `/dispatch` reads Contentful, Strapi v4 and v5 and Payload response bodies from `src/data/cms`
  with `bloodstro.loaders.parse_*` at build time, lists ten stories with a source filter island and links each story
- i18n (`en` and `fr`, fallback `fr` to `en`) and redirects from `/posts/[slug]` to `/blog/[slug]`
- On-demand pages in `ondemand/`: cookies with a per-page Content-Security-Policy, sessions, live collections, route cache
  rules, a validated action form, a guestbook over the local database, a `server:defer` island and the auth gate

## Project structure

```text
bloodstro.config.blood      site, output: .Static, trailing_slash: .Never, i18n, redirects, session and cache rules
src/
  middleware.blood          X-Powered-By, X-Request-Id, Server-Timing, auth gate
  layouts/                  Base, Post, Docs, Md
  components/               Header, Footer, PostCard, TagList, Callout, Article, LangSwitch, Ledger, Swatch, Greeting, StoryCard
  islands/                  Counter, ThemeToggle, BenchCard, CopyCode, SourceFilter (.bstro + .island.blood), Search (script)
  lib/                      posts.blood, docs.blood, sitemap.blood, compare.blood, cms.blood
  content/blog/             14 posts (12 Markdown, 2 MDX), unchanged from the Astro twin
  content/docs/             6 docs pages
  data/                     authors/, notes/, cms/, bench.json, palette.toml, tags.yaml, hooks.md, parity.json, compare/
  assets/                   fonts, gallery
  styles/                   global, demo, home, post, docs, cards, search, showcase, bench, notfound, dispatch
  scripts/ink.ts            bundled TypeScript module
  directives/hover.js       custom client:hover directive
  pages/                    index, about, search, 404, showcase, data, fonts, directives, hooks, scripts, slots, hello
                            blog/ (index, [slug], page/[page], 2 generated MDX copies), tags/[tag], paginate/[...page],
                            docs/ ([...slug], search.json), dispatch/ (index, [slug]), routes/ (static, [slug], [...rest], docs/[...rest]),
                            gallery/ (index, notes.md), styles/ (index, plain.html), transitions/, fr/hello,
                            api/posts.json, rss.xml, sitemap.xml, sitemap-index.xml, sitemap-0.xml, compare/
ondemand/                   server-only pages, actions, guestbook library and database schema (ondemand/README.md)
frameworks/                 /react and /tailwind pages, not part of the main build (frameworks/README.md)
public/                     favicons, icons, webmanifest, fonts
scripts/build.sh            static | server build
scripts/sync-mdx.sh         copies the 2 MDX posts into src/pages/blog with a layout: line
scripts/compare.py          text and head parity of every page against the Astro twin
scripts/parity.py           writes src/data/parity.json from the check results and screenshot diffs
test/routes.sh              status and a content marker per route (static and server)
test/islands.py             browser checks of the islands
```

## Build and run

```text
export PATH=$HOME/.blood/bin:$PATH            # the blood toolchain
scripts/build.sh static                       # output: .Static, result in dist/
bloodstro preview --port 4412                 # serve dist/
scripts/build.sh server                       # output: .Server, result in dist/server + dist/client
./dist/server --port 4411                     # run the built site
test/routes.sh http://127.0.0.1:4411 server   # status and a content marker per route (also: static)
python3 test/islands.py http://127.0.0.1:4411 # browser checks; needs Playwright (bloodstro/islands/.venv)
python3 scripts/compare.py                    # text and head parity against ../astro-compare/dist-static
```

`scripts/build.sh static` runs `bloodstro build` with the project's own `output: .Static`.

`scripts/build.sh server` builds a staged copy in `.ssr/`: it overlays the sources in `ondemand/` (pages, `src` and the
guestbook database schema) that a static build does not take, builds that copy with `bloodstro build --output server` and
copies the result to `dist/`. It also copies the prepared database to `.bloodstro/content.db`, because the binary opens it
relative to the directory it runs in. In server output a page is rendered per request unless it sets
`export prerender = true` (or `pub const prerender: bool = true` in an endpoint).

Both modes run `scripts/sync-mdx.sh` first. In a git checkout `scripts/build.sh` also refreshes the snapshot that the
`/compare` pages render, which reads the sources of both twins. `<script lang="ts">` in `src/pages/scripts.bstro` needs
esbuild on `PATH` or in `$ESBUILD`.

## Route table

Static files go to `dist/`. The server build writes prerendered pages to `dist/client`.

| Route | Static output | Server output | Notes |
|---|---|---|---|
| `/examples` | file | prerendered file | working demos available in this build |
| `/gallery/earth`, `/atlas`, `/fr/atlas` | file | prerendered file | gallery, image details and bilingual chapters |
| `/docs/handbook` | file | prerendered file | twelve chapters with search |
| `/dashboard`, `/playground` | absent | on demand | guestbook metrics and editable components |
| `/` | file | prerendered file | hero, three latest posts, tag cloud |
| `/about` | file | on demand | Counter island (`client:visible`) |
| `/blog`, `/blog/page/2`, `/blog/page/3` | file | on demand | five posts per page; `/blog/page/9` answers the 404 page with status 404 |
| `/blog/[slug]` (12 Markdown posts) | file | on demand | highlighted code, table of contents, reading time |
| `/blog/callouts-in-mdx`, `/blog/mixing-components-and-data` | file | on demand | the two MDX posts: `<Callout>` imported in MDX, exported list and `<ul>` rendered as HTML |
| `/tags/[tag]` (9 tags) | file | on demand | unknown tag: the 404 page |
| `/dispatch` | file | prerendered file | ten stories from four CMS response bodies in `src/data/cms`; `SourceFilter` island (`client:load`) |
| `/dispatch/[slug]` (10 stories) | file | prerendered file | unknown slug: the 404 page (static) or the router's short 404 (server) |
| `/search` | file | on demand | custom element over `/api/posts.json` |
| `/rss.xml`, `/sitemap.xml` | file | on demand | |
| `/api/posts.json`, `/docs/search.json` | file | on demand | |
| `/sitemap-index.xml`, `/sitemap-0.xml` | file | prerendered file | every prerendered page: 99 URLs in static output, 44 in server output; `/dispatch` is left out (no twin) |
| `/docs/*` (6 pages) | file | prerendered file | |
| `/data`, `/fonts`, `/gallery`, `/showcase`, `/compare/*` | file | prerendered file | read project files while rendering |
| `/hello`, `/fr/hello`, `/transitions`, `/routes`, `/paginate`, `/slots`, `/directives`, `/scripts`, `/hooks`, `/styles`, `/styles/plain`, `/gallery/notes` | file | on demand | |
| `/404` and unknown paths | `404.html` (the host decides the status; `/404` itself answers 200 on a static host) | status 404 with the 404 page | |
| `/posts/<slug>` (14) | one meta-refresh page per post | 301 to `/blog/<slug>` | |
| `/cookies`, `/session`, `/live`, `/cache`, `/cache/now`, `/api/time.json`, `/contact`, `/guestbook`, `/island`, `/admin`, `/middleware` | not built (they live in `ondemand/`) | on demand | `/admin` answers 401 without the `bs_user` cookie |
| middleware headers | not applicable | works | `X-Powered-By: bloodstro`, `X-Request-Id`, `Server-Timing` |

## Differences from the Astro twin

- Scoped styles: this site sets `scoped_style_strategy: .Attribute`, so a component's elements carry `data-bs-cid-<hash>`
  attributes where the twin carries `data-astro-cid-<hash>`. The default strategy writes `:where(.bs-<hash>)` classes.
- Islands: Counter, ThemeToggle, BenchCard and CopyCode ship a WebAssembly module (3 to 5 KB each here) plus a page
  script, so a page with an island is heavier than the twin's custom elements in a few hundred bytes of JavaScript.
  `/search` is hand-written JavaScript in both.
- Code blocks use the same theme (`pre.astro-code.github-dark` with inline colors); token boundaries differ where the
  Bloodstro lexer and Shiki's grammars split differently.
- `/guestbook` has no twin: Astro 7 has no database integration.
- `/dispatch` and its ten story pages have no twin: the section reads CMS response shapes with Bloodstro's loaders,
  so it stays out of the compared sitemap and out of `scripts/compare.py`, which walks the twin's pages.
- An on-demand route that reads project files needs the project directory. Started from another directory the server
  binary serves prerendered pages, bundled content and assets, and renders `/blog`, `/rss.xml`, `/api/posts.json` and
  `/gallery/notes` as usual, but `/docs/search.json` (a collection with a custom loader) and `/guestbook` answer 500.

## Known framework differences

Three differences that the guides do not cover yet:

- Middleware steps passed to `sequence2`..`sequence5` cannot use effects: a step that needs the clock is refused, both as a
  named function and as a closure literal. The timing step therefore wraps `sequence2(request_id, auth_gate)` inside
  `on_request`, where the twin runs `sequence(timing, requestId, authGate)`.
- Content-Security-Policy: Bloodstro hashes every inline script of the page, `is:inline` ones included, so the layout's
  theme snippet runs under the policy of `/cookies`. Astro's `security.csp` leaves `is:inline` scripts out of `script-src`,
  which is why the twin adds that one hash by hand in `astro.config.mjs`.
- In server output a prerendered dynamic route answers the router's own short 404 page when the parameter is unknown
  (`/dispatch/nope` is `<h1>404</h1><p>Not found</p>`), while an on-demand route renders the site's 404 page
  (`/blog/nope`, `/tags/nope`). Static output serves the site's `404.html` for both.

## Checks and benchmarks

Every page here has a twin in `../astro-compare` and a check in `bloodstro/conformance/areas/` that builds this demo and
the twin and compares what a visitor gets: HTML text, head, headers and behavior in Chromium. Run one with
`ONLY=demo_routes bash bloodstro/conformance/run.sh`. The home page's "Parity with Astro" table is `src/data/parity.json`,
written by `scripts/parity.py` from those results and full-page screenshot diffs.

The Astro feature matrix is in `../docs/guides/parity.md`, and known framework problems with their workarounds are in
`../docs/guides/troubleshooting.md`. Build times, request rates and page weight against Astro 7.5.3 are in
`../bench/RESULTS.md`.
