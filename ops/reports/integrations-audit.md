# Bloodstro integrations audit (Astro 7.5.3 official integrations and ecosystem)

Read-only audit. Paths are under `/home/ubuntu/dev/bloodstro/` unless they start with `_ref/`. Blood packages are in `/home/ubuntu/dev/_ref/blood/pkg/`.
Sources: docs.astro.build integrations guide pages, npm READMEs and tailwindcss.com CLI docs (the Tailwind CLI page was fetched; its standalone-executable statement is quoted below). The docs.astro.build DB page did not return text through the fetch tool, so the Astro DB rows rely on the `@astrojs/db` README and docs knowledge. I could not verify those details live. Nothing was built or run. "Verified" below means I read the cited code, not that I executed it.

Verdict keys: **PURE** = feasible in pure Blood. **SHELL(x)** = feasible by shelling out to binary x. **JS** = needs a JS runtime (the exact part is named). **N/A** = not applicable to a native binary.

Existing shell-out precedent: `cli/src/jsbundle.blood:6,102-117` runs `esbuild --loader=ts` when installed (env `ESBUILD`, else `esbuild` on PATH; a clear error if missing). Integrations are Blood modules compiled into a runner binary, with hooks `config:setup, config:done, routes:resolved, server:setup, server:start, server:done, build:start, build:done` (`cli/src/integrations.blood:15-21`). Only `config:setup` may inject routes, scripts and middleware (`integrations.blood:8`).

## 1. Re-check of the first audit's n/e claims against Blood's packages

See section 5 for the corrected list. Packages that change verdicts: `sql` (typed `sql"..."`, `@derive(sql.Row)`, `sql.sqlite`, `sql.pg`, migrations, tx; `_ref/blood/pkg/sql/README.md`), `bsqlite` (SQLite 3 files, WAL), `pg`, `kv`, `cache`, `redis`, `jwt`, `image` (PNG/JPEG/GIF/WebP/BMP/QOI decode, `resample`/`resize`, PNG/JPEG/GIF/QOI/lossless WebP encode; `image/README.md`), `svg`, `xml`, `yaml`, `toml`, `csv`, `md`, `syntax`, `tree_sitter`, `watch`, `ratelimit`, `otel`, `mermaid`, `zip`, `tar`, `brotli`, `git`.

## 2. Official integrations

### 2.1 Data

| Integration | What Astro does | What Bloodstro has | Verdict |
|---|---|---|---|
| `@astrojs/db` (Astro DB) | `db/config.ts` with `defineDb`, `defineTable`, `column.text/number/boolean/date/json`, `primaryKey`, `references`, `unique`, `indexes`, `deprecated`. `db/seed.ts` runs in dev and with `--remote` only on request. `import { db, Table, eq, sql } from "astro:db"` exposes a Drizzle query API (`select/insert/update/delete`, `db.batch`). Local dev DB is a libSQL file in `.astro/content.db`. Production is remote libSQL (Astro Studio / Turso) via `ASTRO_DB_REMOTE_URL` and `ASTRO_DB_APP_TOKEN`. CLI: `astro db push` (diff and migrate remote schema, `--force-reset`), `astro db verify`, `astro db execute <file>`, `astro db shell --query`, `astro db login/logout/link` (Studio). | **None.** No `db` hits in `cli/src`, `rt/src`, `content/src` or `extras/src`. Blood side is ready: `sql` with `sql.sqlite.Open(path, options)` and `sql.pg.Open(config)`, `sql.migrate`, `sql.tx`, `sql.batch`, `sql.bulk`, `sql.Recorder` (`_ref/blood/pkg/sql/{migrate,tx,batch,bulk,recorder}.blood`). `bsqlite` is pure-Blood SQLite incl. WAL (`bsqlite/README.md:46,54`). | **PURE** for local DB, schema, seed, query API, `db push`/`execute`/`shell` against a local SQLite file or PostgreSQL. Remote libSQL: **PURE if** the HTTP "Hrana" protocol is implemented over `pkg/http` + `http.tls` (libSQL's `/v2/pipeline` is JSON over HTTPS, no JS). Studio login/link is N/A (hosted product). TypeScript config files: Bloodstro would use a Blood `db/config.blood` (Blood is typed, so `defineTable` becomes a `@derive(sql.Row)` struct plus a schema description). Drizzle's `eq/and/gt` helpers map to `sql"..."` builders, not a literal port. |
| `@astrojs/db` seed + types | `astro:db` types generated from the schema | none | PURE (generate `@derive(sql.Row)` structs from the schema description, as `sync` already generates content types, `cli/src/main.blood:316`) |

### 2.2 UI framework integrations (islands)

Bloodstro's islands are Blood compiled to wasm with a 2 KB loader (`islands/README.md`, `cli/src/islands.blood:67 build_islands`). The directives load/idle/visible/media/only exist (`islands/src/directive.blood:14-23`, `cli/src/codegen.blood:1004`). JSX/SFC is not parsed anywhere (no jsx/svelte/vue hits in `cli/src` outside script bundling).

| Integration | What Astro does | Bloodstro has | client:only verdict | SSR verdict |
|---|---|---|---|---|
| `@astrojs/react` | `.jsx/.tsx` components in `.astro`, SSR with `react-dom/server`, hydrate with `hydrateRoot`, `client:*`, `experimentalReactChildren`, `include/exclude` | Blood wasm islands only (`islands/`). Hoisted `<script>` bundling with relative imports (`jsbundle.blood`) | **SHELL(esbuild)**: bundle the component plus `react`, `react-dom/client` from `node_modules` with `esbuild --bundle --jsx=automatic --format=esm`, emit `<bloodstro-island client="only" component-url=...>` and mount in the browser. Needs `node_modules` on disk (npm install by user) but no JS runtime on the server. The existing esbuild lookup (`jsbundle.blood:102`) is reusable. Browser-side `createRoot` call goes in a small generated entry. | **JS**: `react-dom/server` `renderToString` must execute. Needs Node/Bun/Deno (or QuickJS/V8 embedded) at build time for prerendered pages and at request time for SSR pages. Shell-out to `node` once per render batch (stdin JSON, stdout HTML) is feasible at build time; per request it is a persistent worker process. |
| `@astrojs/preact` | same with `preact`, `preact-render-to-string`, `compat` option | none | **SHELL(esbuild)**, same as React (smallest bundle, ~4 KB runtime) | **JS** (`preact-render-to-string`) |
| `@astrojs/vue` | `.vue` SFC, `@vue/server-renderer`, `appEntrypoint`, JSX option | none | **SHELL(esbuild)** plus compiling the SFC: `@vue/compiler-sfc` is JS, so the SFC step needs Node, or use `.js/.ts` components with `h()` only. Without SFC: pure esbuild. | **JS** (`@vue/server-renderer`, SFC compile) |
| `@astrojs/svelte` | `.svelte` compiled by the Svelte compiler, SSR render function, `client:*` | none | **JS** to compile `.svelte` (the compiler is JS; no standalone binary). With precompiled `.js` output a user could supply, esbuild suffices, which is not "Astro behaviour". | **JS** |
| `@astrojs/solid-js` | JSX via `babel-preset-solid`, SSR via `solid-js/web` `renderToString`, `devtools` | none | **SHELL(esbuild)** only if Solid's JSX transform is not required. Solid needs `babel-preset-solid`, so effectively **JS** for the compile step (Node + babel). | **JS** |
| `@astrojs/alpinejs` | Registers Alpine on the client (`x-data` etc.), `entrypoint` option for `Alpine.plugin`. No SSR, no hydration of components. | Hoisted script bundling with imports (`jsbundle.blood`); view transitions (`transition.blood`) | n/a (no islands) | **PURE / SHELL(esbuild)**: bundle `alpinejs` from `node_modules` into a page script, or vendor the file and inject via an integration `config:setup` script (`integrations.blood:8,115 script_markup`). No server JS. Needs `x-data` to survive client router swaps (Alpine re-init on `astro:after-swap`; check `extras` router). |

Rule of thumb for the owner: `client:only` for React/Preact/Vue(no SFC)/Alpine is shell-out only. Any SSR (HTML in the first response) needs a JS runtime for every framework listed, because the component code is JS. Pure Blood cannot render these. Bloodstro's own answer for SSR islands remains Blood wasm islands (done) and server islands (`rt/src/server_islands.blood`).

### 2.3 Content and markup

| Integration | What Astro does | Bloodstro has | Verdict |
|---|---|---|---|
| `@astrojs/mdx` | MDX 3 via remark/rehype, JSX components in markdown, `components` export, frontmatter, `optimize`, `remarkPlugins`, `recmaPlugins`, `extendMarkdownConfig` | `content/src/mdx.blood` (594 lines): `mdx_compile` (437) and `mdx_to_bstro` (591) turn MDX into a `.bstro` template where components are Blood components. Markdown hooks (remark/rehype counterparts) exist for plain markdown only (`markdown.blood:828-833`, doc comment "Not applied to MDX" at `content/src/collection.blood:146`). | Done for the Blood-component model. JS-expression MDX (`export const x = ...` evaluated as JS, `{props.x}` JS expressions) is **N/A**. `optimize` is N/A (it only helps JS). Hooks on MDX are **PURE**. |
| `@astrojs/markdoc` | Markdoc (`.mdoc`), tags/nodes/functions/variables/partials in `markdoc.config.ts`, `render` via components, content collections support | none (`markdoc` appears nowhere) | **PURE**. The Markdoc grammar (`{% tag attr=x %}...{% /tag %}`, `{% $var %}`, annotations `{% #id .class %}`, partials, `if/else`) is small. Reuse `md` (`_ref/blood/pkg/md`) as the CommonMark base and write an extension tokeniser. Config in Blood. Custom tags map to Blood components like MDX does. |
| `@astrojs/sitemap` | `sitemap-index.xml` and `sitemap-N.xml`, `filter`, `customPages`, `i18n` alternates, `entryLimit`, `changefreq/priority/lastmod`, `serialize`, `xslURL`, `filenameBase`, `namespaces` | `content/src/feeds.blood:246 sitemap`, `:278-434 SitemapOptions + sitemap_files` (index, N files, i18n links, lastmod, `customSitemaps`). Whether the build writes the files automatically is in `cli/src/build.blood` (no `sitemap` hit in `cli/src` or `rt/src` code, so the wiring is by user endpoint or integration, not an `integrations: [sitemap()]` equivalent). | Library **PURE, done**. Auto-wiring on `build:done` with the page list (`integrations_build_done(... patterns)` already receives route patterns, `integrations.blood:442`): **PURE**, small. `xslURL` stylesheet: **PURE**. |
| `@astrojs/rss` | `rss({title, description, site, items, customData, stylesheet, trailingSlash})`, `getRssString`, `pagesGlobToRssItems`, sanitize-html for `content` | `content/src/feeds.blood:202 rss_with_path`, `:241 rss`, `RssItem` (:14), `iso_to_rfc822` (:156), `cdata` (:195), URL encoding (:37). Tested in `feeds_tests.blood`. | **PURE, done.** Missing: `stylesheet` XSL option, `pagesGlobToRssItems`, HTML sanitising of `content` (`sanitize-html` has no Blood equivalent; a small allow-list sanitiser in Blood is **PURE**; `pkg/xml` scans XML 1.0 and can help). |
| `@astrojs/partytown` | Copies `@builder.io/partytown` lib files to `~partytown/`, adds the integration scripts, `config.forward`, `debug` | none | **PURE** if the user vendors the Partytown `lib/` directory (files copied to `dist/~partytown/` via a `build:done` hook, `<script type="text/partytown">` handling in the page head). No server JS. The files come from npm (a download, not a runtime). |
| `@astrojs/tailwind` (legacy v3) and Tailwind v4 via `@tailwindcss/vite` | v3: PostCSS plugin scans content, generates utilities, `applyBaseStyles`, `configFile`. v4: `import "../styles/global.css"` with `@import "tailwindcss";`, Vite plugin, no config file. | `cli/src/css.blood` only minifies and scopes (`minify_css:4`, `scope_css:238`). `@import` is handled in `assetimport.blood`/`jsbundle.blood` for CSS imports (css module key in `Module.css`, `jsbundle.blood:14-16`); nothing detects Tailwind. | **SHELL(tailwindcss)**. Tailwind's CLI page states: "The CLI is also available as a standalone executable if you want to use it without installing Node.js." So `tailwindcss -i in.css -o out.css [--minify]` (v4 standalone binary from the tailwindlabs/tailwindcss GitHub releases) is feasible the same way as esbuild: look up `TAILWINDCSS` env or `tailwindcss` on PATH, run on build and `--watch` in dev, content scanning is done by the binary (it scans the project, v4 auto-detects sources, `@source` adds more). Then pass the output through `minify_css`. Pure-Blood Tailwind is not realistic (the utility generator, variants and plugin system are large). |
| `@astrojs/check` | `astro check` runs `@astrojs/language-server` diagnostics for `.astro`, TS, content collections; `--watch`, `--minimumFailingSeverity`, `--tsconfig` | `bloodstro check` (`cli/src/main.blood:363 cmd_check`, runs prepare + `check_generated`, i.e. the Blood compiler type-checks the generated code) and compile errors map back to `.bstro` lines (`integration_compile_errors`, `integrations.blood:505`). Editor extension in `editor/`. | **Done in spirit.** Gaps are `--watch`, `--minimumFailingSeverity`, JSON output; **PURE**. |
| Starlight (`@astrojs/starlight`) | Docs theme: sidebar, search (Pagefind), i18n, TOC, versioned components (`Aside`, `Tabs`, `Card`, `Steps`), Expressive Code, `docsLoader`, `docsSchema`, plugins | none. Parts exist: markdown + highlight (`highlight.blood`), i18n (`extras/src/i18n.blood`, `rt/src/x_i18n.blood`), content collections, mermaid, view transitions. | **Not a port.** A "Bloodstro docs theme" is **PURE** (templates in `.bstro`, Blood components). Search: Pagefind is a Rust binary (**SHELL(pagefind)** over `dist/`, runs after build, client JS is shipped by Pagefind) or a Blood-written index (`fuzzy`, `trie`, `sketch` packages) with a small client script. Component library (`Aside`, `Tabs`, `Steps`, `CardGrid`): **PURE**. |

### 2.4 Adapters

| Integration | What Astro does | Bloodstro has | Verdict |
|---|---|---|---|
| `@astrojs/node` | `standalone` or `middleware` mode, `host/port`, static file serving, `experimentalDisableStreaming`, `assets`, `bodySizeLimit` | The whole `rt` is a native server (`rt/src/server.blood`, `supervisor.blood`, `router.blood`, `prerender.blood`) on `pkg/http`. Standalone mode is the default. | **Done** for `standalone`. `middleware` mode is N/A (no host framework); a reverse proxy, or exposing a `handle(req) -> resp` function for embedding in other Blood `http` servers, is **PURE**. |
| `@astrojs/vercel` | Build Output API v3 (`.vercel/output`), serverless/edge functions in Node, ISR, image service, `webAnalytics`, `skewProtection` | none | **Static output: PURE** (write `.vercel/output/static`, `config.json` with `routes`, trivial). **SSR: JS** (Vercel functions run Node/Edge; a Blood native binary can run only as a container-style runtime, which Vercel's Build Output API does not offer). So static + redirects/headers only. |
| `@astrojs/netlify` | Netlify Functions / Edge Functions, `_redirects`, `_headers`, image CDN, `cacheOnDemandPages` | none | **Static: PURE** (`_redirects`, `_headers`, from `redirects` config and `security` config in `extras/src/security.blood`). **SSR: JS** (functions are Node or Deno). |
| `@astrojs/cloudflare` | Workers/Pages `_worker.js`, `wrangler.jsonc`, KV/D1/R2 bindings, `platformProxy`, image binding | none | **Static: PURE** (`_routes.json`, `_headers`, `_redirects`). **SSR: needs a JS or wasm runtime**: Workers run JS and wasm. A Blood program built to `wasm32` could be wrapped with a ~50-line JS shim, but `std` I/O capabilities (sockets, filesystem) are unavailable in a Worker, so `rt` does not run as is. Treat as **JS** for the shim, with a research item for wasm feasibility. |
| Container recipe | n/a in Astro | Plan item in first audit | **PURE**: Dockerfile + systemd unit templates (`bloodstro new --template docker`). |

## 3. Core ecosystem features

| Feature | Astro | Bloodstro | Verdict |
|---|---|---|---|
| `astro:assets` services (sharp, squoosh, noop, custom `Service` API, `getImage`, `<Image/>`, `<Picture/>`, `inferSize`, `layout` responsive images, remote patterns, `image.service.entrypoint`) | sharp-based, formats avif/webp/png/jpeg/svg, `quality`, `fit`, `position`, `background`, `densities`, `widths` | `extras/src/img.blood` (548 lines) on `pkg/image`; JPEG/PNG/QOI/lossless WebP output, no AVIF, no EXIF rotation, lossy WebP missing (`img.blood:3-7`). `extras/src/imgsvc.blood` handles the endpoint (`respond:228`, `parse_query:185`, `RemotePattern`, `ImageConfig`, `layout_css:254`, `svg_component:355`), `imgmd.blood` handles markdown images, `content/src/imginfo.blood` handles size inference. | **Done** except codecs. Lossy WebP and AVIF encoders: lossy WebP is **PURE** (VP8 encode in Blood; `pkg/image/vp8` already has the decoder), AVIF is **SHELL(avifenc)** or SHELL(`magick`/`vips`/`cwebp`) as an optional external encoder, otherwise large pure work (AV1). EXIF rotation: **PURE**. Custom service API: **PURE** (a Blood trait `ImageService`). Squoosh/sharp parity is N/A. |
| `astro:prefetch` | `prefetch: true` or `{prefetchAll, defaultStrategy}`; `data-astro-prefetch` tap/hover/viewport/load; `prefetch()` API; Speculation Rules with `clientPrerender` | `rt/src/config.blood:72 prefetch` and `cli/src/gen.blood:574-582` inject `bs-prefetch` script with `<meta name="bs-prefetch">`. Strategies tap/hover/viewport/load. | **Done** for link strategies. Missing: `prefetchAll` default per-link opt-out check, `prefetch()` JS API, Speculation Rules (`<script type="speculationrules">`); **PURE**. |
| View transitions (`ClientRouter`, `transition:*`) | Already done per the task | `cli/src/transition.blood` (140 lines; `vt_ident:17` matches Astro `reEncode`) plus the client router in `extras` | **Done** (not re-audited). |
| Content Layer loaders from the ecosystem | `glob()`, `file()` (built in); community: `@ascorbic/feed-loader`, `astro-loader-github-releases`, `astro-loader-notion`, `astro-loader-obsidian`, `astro-airtable-loader`, `@astrojs/contentful`-style API loaders, `astro-loader-pocketbase`, `astro-loader-bluesky-posts`, Strapi/Storyblok/Hygraph loaders; `defineLiveCollection` (live loaders) | Content collections load from files: `content/src/collection.blood:247 load_entry` (md/mdx/json/yaml/toml in `data.blood`/`toml.blood`), live collections `content/src/live.blood` (`get_live_collection/get_live_entry`, per-entry cache hints). No generic build-time loader API (user code that fetches a URL and returns entries). | A loader is just "fetch, parse JSON/XML, return `Vec<Entry>`": **PURE** with `pkg/http` + `http.tls`, `std.Json`, `pkg/xml`, `pkg/yaml`, `pkg/csv`, `pkg/kv`/`pkg/cache` for the store. Needs a Blood `Loader` trait and a digest store like Astro's `data-store.json`. Specific ecosystem loaders are rewritten in Blood per service (each **PURE**; Notion API, GitHub API, Airtable and PocketBase are all HTTPS+JSON). RSS/Atom loader uses `pkg/xml`. Obsidian = markdown + wikilinks, **PURE**. |
| `astro add <integration>` | Installs the npm package, edits `astro.config.mjs` with recast/magicast, adds deps to `package.json`, supports `--yes`, adapters, `tailwind` with `tailwind.config`, prompts for peer deps, `astro add <url>`/`@org/pkg` | Not in `cli/src/main.blood` dispatch (`new`, `create-key`, `cache`, `build`, `dev`, `preview`, `sync`, `info`, `check` only, `main.blood:497-531`). Config is Blood (`cli/src/project.blood` parses a Blood `config()` function with a custom cfg parser, `parse_cfg`). | **PURE.** Meaning: `bloodstro add <name>` for built-in features (sitemap, rss, mdx, markdoc, tailwind, prefetch, db, docker) edits `config()` text via `parse_cfg`-style token edit and adds `blood pkg add` lines (`blood pkg add sql sql.sqlite` is the mechanism from `sql/README.md`). Third-party npm integrations are N/A. |
| `astro db` CLI | see 2.1 | none | **PURE** |
| Dev toolbar apps | overlay UI, app API | error overlay only (`dev.blood`) | Overlay JS is shipped as a static asset: **PURE** (a vendored JS file served by the dev server is not "server JS"). First audit said "needs JS overlay app": the app is client JS written once, not a server dependency. Downgrade n/e to **missing, plan**. |
| `astro:env` | schema, `getSecret`, validators | `rt/src/x_env.blood`, `extras/src/env.blood` | done (not re-audited) |
| Fonts API | `fonts` config, providers (Google, Fontsource, local), preload, fallbacks, `<Font/>` | `extras/src/fonts.blood` (361 lines) | done (not re-audited) |

## 4. Verdict counts for the integrations asked about

| Class | Items |
|---|---|
| PURE Blood | Astro DB (local + PostgreSQL + libSQL over HTTP), Markdoc, sitemap wiring, rss extras, Partytown copy, check flags, Starlight-like theme, Cloudflare/Netlify/Vercel static outputs, `astro add`, ecosystem content loaders, prefetch extras, lossy WebP encoder, Alpine (with esbuild or vendored file) |
| SHELL(esbuild) | React/Preact/Vue(no SFC)/Alpine `client:only` bundling |
| SHELL(tailwindcss standalone) | Tailwind v3/v4 |
| SHELL(pagefind) | Starlight-style search (optional) |
| SHELL(avifenc) | AVIF |
| JS runtime | SSR of React, Preact, Vue, Svelte, Solid; Svelte/Solid/Vue SFC/JSX compile (compiler is JS); Vercel/Netlify/Cloudflare SSR functions; MDX with JS expressions |
| N/A | `@astrojs/node` middleware mode, Studio login/link, npm third-party integrations, Vite plugins |

## 5. Corrected n/e list for `_work/parity-audit.md`

Line numbers refer to `/home/ubuntu/dev/_work/parity-audit.md`.

| Line | Original claim | Correction |
|---|---|---|
| 62 | JSX/TSX in `.astro`, framework component imports: n/e ("islands are wasm") | Split. `client:only` React/Preact/Vue(no SFC)/Alpine: feasible with esbuild shell-out (no server JS). SSR of these: needs a JS runtime. Still n/e for SSR only. |
| 129 | Framework renderers React/Vue/Svelte/Solid/Preact: n/e | Same split. Client rendering feasible (esbuild); server rendering needs Node/Bun. Svelte and Solid compile steps are JS. |
| 182 | `astro:db` n/e, `tailwind` n/e | **Both wrong.** DB is feasible in pure Blood on `pkg/sql` + `bsqlite`/`pg`. Tailwind is feasible by shelling out to the standalone Tailwind CLI binary (v4). |
| 182 | `partytown` listed as missing/partial | Feasible, pure: vendored lib copy, no JS runtime. |
| 156 | Adapters Vercel/Netlify/Cloudflare/Deno n/e | Static-output adapters are pure Blood (config files only). Only SSR on those hosts needs JS (or wasm for Cloudflare, unproven). Deno is N/A. |
| 140 | `@astrojs/node` `middleware` mode n/e | Still n/e for embedding in Node. A Blood `handle(Request) -> Response` entry point for other Blood servers is feasible. |
| 118 | `astro:content` `z` helpers n/e | Mostly unchanged. Coerce/transform could be **PURE** as `@derive(std.Json)` field attributes (`@default`, parse hooks); not an n/e by nature, a Blood DSL limit. Keep as "missing, design". |
| 111 | MDX `optimize`, `extendMarkdownConfig`, `recmaPlugins` n/e | `extendMarkdownConfig` is **PURE** (share `MarkdownOptions` between md and mdx; hooks currently skip MDX, `collection.blood:146`). `optimize` and `recmaPlugins` stay n/e (JS AST). |
| 24 | Dev toolbar n/e | Not a server JS need: client JS asset served by dev server. Downgrade to missing. |
| 171 | `vite` passthrough n/e | Stays n/e. Some Vite plugin jobs map to shell-outs (Tailwind, esbuild) or Blood hooks. |
| 191 | Prettier plugin / TS plugin n/e | Stays n/e (Prettier is JS). A Blood formatter for `.bstro` (`blood fmt`-style) is **PURE**; not an n/e. |
| 18 | `create-key` missing and not in plan | Stale. `cmd_create_key` exists (`cli/src/main.blood:292`, dispatched at :498). Mark done. |
| 179, 180 | experimental flags, `legacy.collectionsBackwardsCompat` n/e | Unchanged (version-specific JS behaviour). |

## 6. Round 5 items

Ordered by user impact within each owner. Owners by suggested priority: db-agent, build, content, rt, compiler, platform, demo.

### db-agent (new: Astro DB equivalent)

- [ ] `db/config.blood` schema: a project with `db/config.blood` declaring two tables (columns text/number/boolean/date/json, primary key, a reference, a unique index) makes `bloodstro build` create `<cacheDir>/content.db` and `bloodstro sync` emit `@derive(sql.Row)` structs; test: a page selects rows with `sql"SELECT ..."` and renders them.
- [ ] Seed on dev: `db/seed.blood` runs once on `bloodstro dev` start against an empty local DB and again after the schema changes; test: restart dev, the seeded rows show on the page, a second start does not duplicate them.
- [ ] Query API `bloodstro.db`: typed `select/insert/update/delete/batch` helpers over `sql` with `eq/and/or/gt/like/orderBy/limit`; test: each helper returns the same rows as the equivalent `sql"..."` query (golden SQL strings asserted via `sql.Recorder`).
- [ ] `bloodstro db push [--force-reset] [--remote]`: diffs the declared schema against the live DB (SQLite file or PostgreSQL) and applies `ALTER`/create-table-copy-rename migrations; test: add a column, push, existing data survives, `--force-reset` drops data, a destructive diff without the flag refuses with a message.
- [ ] `bloodstro db verify`: exits non-zero when the schema differs from the DB; test: exit 1 after an unapplied column, exit 0 after push.
- [ ] `bloodstro db execute <file.blood> [--remote]` and `db shell --query "<sql>"`: run a Blood script or SQL string against the DB and print rows as a table or `--json`; test: `shell --query "select count(*) from t"` prints `1`.
- [ ] Production DB provider: `DATABASE_URL` selects `sql.pg.Open` for `postgres://` and a libSQL HTTP client for `libsql://`/`https://` (`ASTRO_DB_REMOTE_URL`, `ASTRO_DB_APP_TOKEN` honoured), WAL mode on local SQLite; test: the same page renders the same HTML against local SQLite and a PostgreSQL service in CI.
- [ ] Per-request connection scope: `Context.db` available in pages, endpoints, actions and middleware with a pooled connection and a transaction helper; test: a page that writes in `tx` and fails rolls back.
- [ ] Sessions/driver on `kv`, `cache`, `redis`: `session: { driver: "kv" | "redis" | "sql" }`; test: a login cookie survives a server restart with the `kv`/`sql` driver.

### build

- [ ] Tailwind integration (`integrations: [tailwind]` or auto-detect `@import "tailwindcss"` in a CSS file): `bloodstro build` runs the standalone `tailwindcss` binary (`TAILWINDCSS` env or PATH) over the project, output is fingerprinted and minified through `minify_css`, dev rebuilds with `--watch`; test: a page with `class="text-3xl font-bold"` ships CSS containing `.text-3xl` and `.font-bold`; with the binary missing the build fails with an install hint (as `jsbundle.blood:111`).
- [ ] `client:only` for React/Preact/Vue (no SFC)/Solid-precompiled: `bloodstro` bundles the component and framework with `esbuild --bundle --jsx=automatic` (`ESBUILD` env), emits `<bloodstro-island client="only">` + a mount stub; test: a `.tsx` counter component imported with `client:only="react"` builds, the page contains no server-rendered markup for it and a Chromium test increments it.
- [ ] Server rendering of framework islands via a worker process (optional, needs `node`): `renderer` config points at a JS file; `bloodstro build` sends `{component, props}` as JSON over stdin to one `node` process and inlines the returned HTML; test: React `renderToString` output appears in the built HTML and hydration with `client:load` succeeds; with no `node` on PATH the build reports which component needs it.
- [ ] Partytown integration: `partytown: { forward: [...] }` copies a vendored `~partytown/` directory to the output and rewrites `<script type="text/partytown">`; test: `dist/~partytown/partytown.js` exists and the config script has `forward`.
- [ ] Static adapters: `adapter: "netlify" | "vercel" | "cloudflare"` for static output writes `_redirects`, `_headers`, `.vercel/output/{config.json,static}`, `_routes.json` from `redirects` and security headers; test: golden files for a fixture with two redirects.
- [ ] `bloodstro add <feature>`: edits the config function and runs `blood pkg add` lines for sitemap, rss, mdx, markdoc, tailwind, prefetch, db, docker; test: after `add sitemap` in a fresh `new` project, `build` emits `sitemap-index.xml`; running twice changes nothing.
- [ ] Sitemap auto-wiring: with `site` set and `sitemap: SitemapOptions {...}`, `build:done` writes `sitemap-index.xml` + `sitemap-N.xml` from the route list excluding endpoints and `filter`; test: a fixture with 3 pages, a draft and an `/admin` filter yields exactly 2 `<url>` entries.
- [ ] Docker and systemd recipe: `bloodstro new --docker` writes a multi-stage `Dockerfile` and a unit file; test: `docker build` succeeds in CI (or file golden test).
- [ ] AVIF output (optional, `avifenc`) and lossy WebP: see content.

### content

- [ ] Markdoc: `.mdoc` files in collections with tags (`{% callout type="note" %}`), variables, partials, `if` and annotations, tags mapped to Blood components via `markdoc.config` in Blood; test: a fixture `.mdoc` renders the same HTML as Astro's Markdoc for 10 sample documents (goldens).
- [ ] Loader API: a Blood `Loader` trait (`load(ctx) -> Vec<Entry>`, `ctx.store`, digest-based change detection, `ctx.logger`, `ctx.watcher` in dev) and `defineCollection({ loader })` equivalent; test: a loader returning 3 entries from a local JSON file populates a collection, the second build with no change reports 0 updated.
- [ ] HTTP loaders (generic JSON API, RSS/Atom via `pkg/xml`, GitHub releases, Notion, Airtable, PocketBase) shipped as an optional package `bloodstro.loaders`; test: against a local `pkg/http` fixture server for each shape.
- [ ] RSS extras: `stylesheet` (XSL), `pagesGlobToRssItems`, HTML sanitiser for `content`; test: output matches `@astrojs/rss` golden for a fixture, a `<script>` in content is removed.
- [ ] MDX parity: apply markdown hooks and `extendMarkdownConfig` to MDX; test: a `source` hook changes both `.md` and `.mdx` output.
- [ ] Lossy WebP encoder (VP8) in `extras/src/img.blood` and EXIF orientation: test: a rotated JPEG fixture comes out upright; `format: "webp", quality: 60` output is smaller than the lossless version and decodes with `pkg/image`.
- [ ] AVIF via optional `avifenc`: `format: "avif"` runs the binary when present, falls back to webp with a warning; test with the binary mocked via env var.

### rt

- [ ] Prefetch parity: `prefetch()` API, `data-bs-prefetch="false"` opt-out, Speculation Rules strategy; test: Chromium shows a `<script type="speculationrules">` and a prefetch request on hover.
- [ ] Embeddable handler: `bloodstro.rt.handle(req) -> resp` so the app can mount inside another Blood `http` server (the `@astrojs/node` `middleware` equivalent); test: an outer router serves `/app/*` from it.
- [ ] Image service extension point: `ImageService` trait so users replace the encoder (`image.service.entrypoint` equivalent); test: a custom service marks every output with a header.

### compiler

- [ ] Framework island syntax: `<Counter client:only="react" />` in `.bstro` with `.tsx/.vue/.jsx` imports is recognised and handed to the build (no JSX parsing in the compiler); test: compile error text for a missing esbuild names the tool.
- [ ] Alpine pass-through: `x-data`, `@click`, `:class` attributes are accepted in `.bstro` templates unchanged; test: attributes appear verbatim in the output.
- [ ] `bloodstro check --watch --minimumFailingSeverity --output json`: test: JSON diagnostics with file, line, col for a seeded error.

### platform

- [ ] Alpine integration: `integrations: [alpine]` bundles `alpinejs` from `node_modules` (esbuild) or a vendored copy into a page script and re-inits after the client router swaps; test: Chromium `x-data` counter works after navigating via the router.
- [ ] Hooks for integrations extended to `config:setup` helpers `add_client_directive`, `add_dev_toolbar_app`, `update_config` and `inject_script` for `page-ssr`; test: each helper visible in the generated output.
- [ ] Dev toolbar overlay as a vendored static asset served in dev (audit, inspect, settings); test: Chromium shows the toolbar and the inspect app lists islands.

### demo

- [ ] DB demo: guestbook page using `db/config.blood`, `seed.blood`, a form action that inserts a row; test: Chromium posts a message and sees it after reload.
- [ ] Docs-theme demo: a Starlight-like template (sidebar, TOC, `Aside`, `Tabs`, search) built with Bloodstro; test: build produces a search index and the search box finds a heading.
- [ ] Tailwind demo and React `client:only` demo using the esbuild/tailwindcss shell-outs; test: both build and run in Chromium.

## 7. Summary (biggest misses first)

1. Astro DB is entirely missing, and the first audit's "not expressible" was wrong: `pkg/sql` + `bsqlite`/`pg` cover schema, seed, queries, `db push/execute/shell`; remote libSQL needs an HTTP client for the Hrana protocol (all pure Blood).
2. UI framework islands (React/Preact/Vue/Svelte/Solid): `client:only` is feasible by shelling out to esbuild (existing precedent at `jsbundle.blood:102`); SSR needs a JS runtime, and Svelte/Solid/Vue SFC compilation does too.
3. Tailwind is feasible by shelling out to the standalone `tailwindcss` CLI binary; the first audit's n/e is wrong. Nothing in the repo detects Tailwind today.
4. `astro add` and the Round 5 scaffold for features are missing (not in `cli/src/main.blood:497-531`); `create-key` was listed as missing but exists (`main.blood:292`).
5. Markdoc is missing; it is pure Blood on top of `pkg/md`.
6. Content Layer loaders: no loader API for remote data; every ecosystem loader (GitHub, Notion, Airtable, RSS, PocketBase) is plain HTTPS + JSON/XML and feasible in pure Blood once the trait exists.
7. Adapters: static output for Vercel/Netlify/Cloudflare is pure config-file generation; SSR on those hosts needs JS (Cloudflare wasm unproven). `@astrojs/node` standalone is already the native `rt`.
8. Sitemap and RSS libraries are done (`feeds.blood:246,278-434,202`); the auto-wiring on build, the XSL stylesheet and the HTML sanitiser are not.
9. Partytown and Alpine are small: vendored files plus a `build:done` or `config:setup` script injection; no JS runtime. Starlight is not portable but a docs theme with Pagefind (`SHELL(pagefind)`) or a Blood search index is.
10. Image service is mostly done (`extras/src/img.blood`, `imgsvc.blood`); missing lossy WebP, AVIF (optional `avifenc`), EXIF rotation and a custom-service trait. Prefetch, view transitions, `check`, MDX are done to the level the first audit measured.
