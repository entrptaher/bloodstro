# Bloodstro parity audit (Astro 7.5.3)

Method: read-only. The Astro surface comes from `astro-compare/node_modules/astro` (exports map, `dist/types/public/{config,context,integrations}.d.ts`, `dist/cli/*`, `dist/virtual-modules/*`, `components/*`) plus the doc sections named in `bench/ASTRO_FEATURES.md`. `docs.astro.build/llms.txt` returned 404, so I did not walk the live docs page by page. Bloodstro state comes from grep over `bloodstro/{rt,cli,content,extras,islands}/src`, `conformance/areas/*.py`, `conformance/RESULTS.md`, `REQUESTS.md` and the working tree at the time of audit (uncommitted edits by the four agents included). Nothing was built or run, so "done" means the code and a test exist, not that I re-ran the test.

Classes: **done** (code + test), **partial** (what is missing is named), **missing**, **n/e** (not expressible in Blood or deliberately out of scope, reason given), **plan** = already an unticked PARITY_PLAN.md item. Paths are relative to `/home/ubuntu/dev/bloodstro/`.

Test names: `rt_server`, `rt_pagination`, `compiler_*`, `content_*` are conformance areas; "unit" means `*_tests.blood` or inline `test` blocks.

State at audit time: PARITY_PLAN.md has one ticked item (paginate, 6f45fdc). Many other items have code in the working tree or in recent commits (1bfe322, 741d03f, 15f03bc, f894f7b, bcfb4de) but are unticked.

## 1. CLI and project layout

| Feature | Class | Evidence / what is missing |
|---|---|---|
| `dev`, `build`, `preview`, `check` | done | [main.blood:271-274](/home/ubuntu/dev/bloodstro/cli/src/main.blood:271); e2e in `cli/fixtures/e2e.sh` |
| `--port` | done | main.blood `opt_value`; rt_server "--port beats PORT" |
| `--host`, `--open`, `--config`, `--root` | missing | plan (build, "CLI parity") |
| `add`, `sync`, `info`, `preferences`, `docs`, `create-key`, `telemetry` | missing | `add`/`info`/`sync` in plan. `create-key` (generate the secret used by sessions/actions/server islands, `rt/src/gate.blood:33 load_key`) is not in plan. `preferences`, `docs`, `telemetry` are n/e (no per-user prefs, no collection) |
| `dev --background`/`dev stop`-style flags, `build --force`, `build --devOutput`, `--mode`, `--experimental-*`, `--logLevel` | missing | none of them exist; `--verbose`/`--silent` exist for the server only (rt_server) |
| `srcDir`, `publicDir`, `outDir`, `cacheDir`, `root` config | missing | `cli/src/project.blood:51-69` `parse_cfg` reads 10 keys by text scan. No dir keys. Not in plan |
| `server.host/port/open/headers/allowedHosts` | partial | `port`/`host` in `rt/src/config.blood:48-49`; `server.headers` and `allowedHosts` missing (`security.allowedDomains` equivalent also missing). Not in plan |
| Config file typed API | partial | the config is a Blood `Config` struct (rt `config.blood`), so session/cache/csp/env/i18n are settable (rt_server uses `config_extra`). `cli/project.blood parse_cfg` re-reads only a subset by string search, so build-time options (`build_format`, `inline_limit`, ...) and anything beyond these 10 keys are invisible to the CLI. A brace or comment inside a value can fool `field_value` |
| `.env` files / `import.meta.env.*` (`PUBLIC_*`, `MODE`, `DEV`, `PROD`, `SITE`, `BASE_URL`) | partial | env schema loads `env_dir` (`rt/src/server.blood:38`); `ctx.dev`/`prerender` exist; no `BASE_URL`/`SITE` constants for templates. Not in plan |
| Dev toolbar (audit, inspect, settings, app API) | n/e | needs a JS overlay app; the error overlay exists (`dev.blood`) |
| Dev HMR for CSS/islands | missing | plan (build) |
| Dev error overlay | done | commit 6c3da81, `conformance/areas/dev.py` |
| Dev request log / `server:start` hooks | partial | request line exists (`gate.blood:91`); hooks are missing (see section 9) |
| Redirect dev/preview server `Cache-Control`, `allowedHosts`, `server.headers` | missing | not in plan |

## 2. Components and templating

| Feature | Class | Evidence / what is missing |
|---|---|---|
| Frontmatter fence, props, defaults, spread, shorthand | done | compiler tests (`cli/src/codegen_tests.blood`), `conformance/areas/render.py`; parity.md still says "no spread" but REQUESTS says it was fixed in round 1 |
| Expressions, `&&`, `.map`, fragments | done | `render.py` |
| Ternary `a ? b : c` | done | f894f7b, `compiler_expr.py` |
| `style={{obj}}` | done | [codegen.blood:513](/home/ubuntu/dev/bloodstro/cli/src/codegen.blood:513) `gen_style_object`; test: none found in `compiler_*.py` by name, only via `render.py` (verify) |
| `is:raw`, `is:inline`, `is:global`, `define:vars`, `set:html/text`, `class:list` | done | codegen.blood:480; `styles.py`, `render.py` |
| `define:vars` on `<style>` scoped to element | partial | GAPS.md `[core] define:vars writes :root`. Plan-less |
| Slots default/named/fallback/`slots.has` | done | codegen.blood:379-384 |
| `slots.render(name, args)` | missing | plan (compiler); no `render(` in codegen slot code |
| Dynamic tags `<Tag>` | done | REQUESTS says fixed in round 1; `render.py` |
| Scoped style strategies `attribute|class|where` | partial | only `where` (`:where(.bs-hash)`). `scopedStyleStrategy` config missing. Not in plan |
| `:global()` | done | fixed (REQUESTS DONE line) |
| Hoisted scripts, dedupe, `type=module` | done | `styles.py` |
| Script bundling: relative imports, TS, minify, code split | partial | plan (compiler); working tree has uncommitted `cli/src/jsbundle.blood` (467 lines) and `jslex.blood` (717 lines), no conformance area yet |
| Script/style `?raw`, `?url`, `import.meta.glob`, asset imports | missing | plan (compiler) |
| `Astro.generator`, `originPathname`, `routePattern`, `isPrerendered` | partial | `ctx.prerender` exists; `generator`, `origin_pathname`, `route_pattern` accessors missing. Not in plan |
| `Astro.callAction`, `getActionResult` | missing | plan (actions) |
| `Astro.slots` | partial | see slots |
| Built-ins `<Code>`, `<Image>`, `<Picture>` | done | `cli/src/builtins.blood:7`; `content_images.py`, `content_highlight.py` |
| `<Font>`, `<Debug>`, `<ResponsiveImage>`/`<ResponsivePicture>` | missing | `Font` plan (content); `Debug` and responsive components not in plan |
| `<ClientRouter />` | done | [extras/assets/bs-router.js](/home/ubuntu/dev/bloodstro/extras/assets/bs-router.js), `_transition_browser.py`. Names differ (`data-bs-*`, `bs:*` events, not `astro:*`) |
| Client router lifecycle events + swap functions + `navigate()`/`supportsViewTransitions` API | partial | events `bs:page-load`, `before-preparation`, `before-swap`, `after-swap` exist; no programmatic `navigate`, `getFallback`/`swapFunctions`, `isTransitionBeforePreparationEvent`. Not in plan |
| `transition:name/animate/persist` | done | 741d03f, `compiler_transition.py`. `transition:persist-props`, `transition:animate` custom objects (`slide({duration})`, `initial`, `none`) unknown/missing |
| HTML minify (`compressHTML`) | done | `rt/src/minify.blood`, `rt_server`, units |
| Streaming | missing | plan (rt). `rt/src/render.blood` builds whole `HtmlBuf`; no chunked path |
| `Astro.response` mutation (status/statusText/headers) | partial | `ctx.set_status`, `add_header` ([ctx.blood:338-343](/home/ubuntu/dev/bloodstro/rt/src/ctx.blood:338)); `statusText` missing |
| `Astro.cookies` get/set/delete/has/headers | partial | `ctx.cookie`, `set_cookie`, `delete_cookie` (ctx.blood:209-230, rt_server test). `cookies.get().json()/number()/boolean()` and `has()` missing, `headers()` n/a |
| `Astro.url`, `site`, `request`, `params`, `props`, `locals` | done | ctx.blood; `data.py`, `routing.py` |
| `Astro.rewrite`/`redirect` | done | ctx.blood:352-360; `urls.py`. Rewrite takes only a path (no `URL`/`Request`) and does not re-run middleware: unverified |
| JSX/TSX in `.astro`, framework component imports | n/e | Blood is typed; islands are wasm |
| Raw HTML passthrough in `.bstro` templates | done | n/a |

## 3. Routing

| Feature | Class | Evidence / what is missing |
|---|---|---|
| File routes `.bstro/.md/.mdx/.blood`, `_` ignore | done | `routing.py`, `compiler_routes.py` |
| `.html` pages (`src/pages/*.html`) | missing | Astro treats `.html` pages as templates. Not in plan |
| Dynamic `[x]`, `[...x]`, mixed segments (`[lang]-[v]`) | done | 15f03bc `routeorder.blood`, `compiler_routes.py` with Astro Router oracle |
| `getStaticPaths` + props + `paginate` | done | 6f45fdc (ticked), `rt_pagination.py`; props: `rt/src/ctx.blood:431-437`, e2e |
| `getStaticPaths` params encoding (spaces, utf-8) | partial | REQUESTS reported failure 400 (`data-space`, `data-utf8`); 501ce0e says "encoded static params". Re-verify |
| Priority rules | done | `routeorder.blood`, 15f03bc, `compiler_routes.py` |
| `prerenderConflictBehavior` (`warn|error|ignore`) | partial | collisions warn (15f03bc); option missing |
| Reserved routes `/_bs/*`, `/_actions/*`, `/_server-islands/*`, `/_image` | partial | `/_bs/` and `/_bs/img` done; `/_actions` is only a path-prefix check at [gate.blood:409](/home/ubuntu/dev/bloodstro/rt/src/gate.blood:409) (no handler); `/_server-islands` handler in [server_islands.blood:63-110](/home/ubuntu/dev/bloodstro/rt/src/server_islands.blood:63) |
| `base`, `trailingSlash` | done | `urls.py`; redirect status 308 vs Astro 301 (parity.md) |
| `build.format` | done | `urls.py` (`build_format`) |
| `build.assets`, `assetsPrefix`, `build.client/server`, `serverEntry`, `inlineStylesheets` (`always|auto|never`) | partial | `inline_limit` only (auto). The others missing. Not in plan |
| Redirects config (params, status, dynamic) | done | `urls.py`, `security.py` (308 shadow bug reported; re-verify) |
| Endpoints GET..ALL, static endpoints, 405 | done | `endpoints.py` |
| 404/500 pages | done | `routing.py`; 500 rendering after trap: supervisor (501ce0e). A panic in an on-demand page still ends the worker (GAPS) |
| Prerender toggle | done | `routing.py` |
| Rewrite fallback for 404 | partial | `ctx.rewrite` exists; no test of re-running middleware |
| i18n routing (`prefixDefaultLocale`, `fallback`, `redirectToDefaultLocale`, `domains`, `manual`) | partial | code: `rt/src/x_i18n.blood` (394 lines), `config.blood:77`, `ctx.blood:256-283`; unit tests only (`x_i18n_tests.blood`, 6 tests). No conformance area (`grep -il i18n conformance/areas/*.py` is empty); not wired to the compiler's route list: unverified end to end. plan (rt) unticked |
| `astro:i18n` helpers (`getRelativeLocaleUrl`, `getAbsoluteLocaleUrl`, `getPathByLocale`, `getLocaleByPath`, `redirectToDefaultLocale`, `notFound`, `middleware`) | partial | `ctx.locale_url/absolute/urls` exist; `getPathByLocale`, `getLocaleByPath`, `notFound`, `redirectToFallback` missing as public API |
| Advanced routing `src/fetch.ts`, `astro/fetch`, `astro/hono` | missing | not in plan. Blood `http.App` layers cannot be shared across reactors (GAPS), so a user-composed fetch pipeline is hard; at least a `src/fetch.blood` hook is expressible |
| Wildcard `Astro.url.pathname` normalisation, `site`-relative canonical | done | n/a |

## 4. Content

| Feature | Class | Evidence / what is missing |
|---|---|---|
| Directory glob collections (md/mdx) | done | `content/src/collection.blood`, `content_data.py`, `data.py` |
| Data loaders JSON/YAML/TOML, `file()`, `glob` for data | partial | working tree `content/src/data.blood` (278 lines, `glob_raw`, `file_raw`, `data_text_to_json`), `toml.blood`; area `content_data.py` untracked. Unticked; not committed |
| Custom loader functions, inline loaders | partial | `collection_from(raw)` in data.blood:232 lets Blood code feed entries; no loader trait with `store/parseData/renderMarkdown/generateDigest/watcher/meta` |
| `reference()` | partial | `data.blood:247-259` `resolve_reference`, `reference_exists`; wiring to schema validation unverified |
| `image()` schema helper | partial | `data.blood:269 resolve_image`, `imginfo.blood` |
| `getCollection(filter)`, `getEntry`, `getEntries`, `render()` | partial | `collection<T>`, `get_entry`, `find_entry`; `getEntries([...])`, filter callback form, and `Entry.filePath/digest/collection` fields unverified |
| `remarkPluginFrontmatter` | missing | not in plan |
| Content layer cache / digest | partial | Blood store gives rebuild skipping (parity.md "works", `bench/RESULTS.md`); no `.astro/data-store.json` equivalent and no cross-run digest |
| Live collections (`defineLiveCollection`, `getLiveCollection`, `getLiveEntry`) | missing | plan (content) |
| Markdown: GFM, smartypants, footnotes, slugger ids, raw HTML | done | `markdown.py`, `content/src/markdown.blood` (raw HTML escaped by default per GAPS; `allow_html` option; REQUESTS "WRONG OUTPUT script_passthrough" open: verify) |
| Markdown: `shikiConfig` (themes, wrap, transformers, langs), `syntaxHighlight: false|'prism'`, `excludeLangs` | partial | `highlight.blood` + `lex.blood` line lexers, 40 language names, css-variables theme (bcfb4de, `content_highlight.py`). No TextMate engine (GAPS); transformers, `wrap`, `excludeLangs` missing |
| Remark/rehype plugins, `remarkRehype` options | missing | plan (content) |
| Markdown heading id customization | missing | plan (content) |
| `markdown.gfm`, `smartypants` toggles | partial | `MarkdownOptions` exists; confirm toggles map to config. Not in plan |
| Images in markdown | partial | `extras/src/imgmd.blood` (292 lines) + `content_images.py` untracked; unticked |
| MDX: imports, exports, expressions, components | done | `mdx.blood`, `mdx_tests.blood` |
| MDX `<Content components={{h1: X}}/>` overrides | missing | not in plan (GAPS: JS object literals not translated) |
| MDX `optimize`, `extendMarkdownConfig`, `recmaPlugins` | n/e | JS toolchain |
| Frontmatter YAML/TOML | partial | TOML `+++` in `toml.blood`, modified `frontmatter.blood` uncommitted |
| `.md` page `layout:` frontmatter | done | `markdown.py` |
| Braces in `.md` as literal text | partial | REQUESTS `braces_literal`: verify |
| RSS | done | `content/src/feeds.blood:202,241`, `feeds_tests.blood`; `stylesheet`, `customData`, `trailingSlash`, content `<content:encoded>` unverified |
| Sitemap | partial | `sitemap` single file (`feeds.blood:246`); no `sitemap-index.xml` + `sitemap-0.xml`, `filter`, `i18n`, chunking. Not in plan |
| Reading time / headings TOC | done | `Entry.headings`, `reading_minutes` |
| `astro:content` `z` helpers (`z.coerce.date()`, enums, transforms) | n/e | `@derive(std.Json)` covers types; transform/coerce missing is a Blood limit (no schema DSL) |

## 5. Islands and client directives

| Feature | Class | Evidence / what is missing |
|---|---|---|
| `client:load/idle/visible/media/only` | done | `islands/src/directive.blood`, `_islands_browser.py`, `compiler_islands.py` |
| `client:visible={{rootMargin}}`, `client:idle={{timeout}}`, `client:only` fallback, custom directives | done | 741d03f; `compiler_islands.py` |
| Island props serialization (Map/Set/Date/BigInt/URL/RegExp, `[type,value]`) | partial | JSON props only. Not in plan |
| `Astro.slots` passed into an island as children | partial | island SSR HTML + props; named slots into a client island unverified |
| Island events `astro:hydrate`, `astro-island` custom element API | partial | `<bloodstro-island>`; no `bs:hydrate` event or `before-hydration` doc. Not in plan |
| Framework renderers (React/Vue/Svelte/Solid/Preact) | n/e | JS frameworks cannot run in Blood; wasm renderer is the substitute |
| Server islands `server:defer` | partial | rt: `server_islands.blood` (122 lines, 2 unit tests); compiler codegen requested 'c1a70ca' but not seen in `codegen.blood` (`grep server_island cli/src/codegen.blood` is empty). No conformance area. plan (rt + compiler) |
| Island shared state (nanostores analog) | partial | `localStorage` ops + events only; no store API. Not in plan |
| Island API gaps `focus`, clipboard, keydown (design-site request) | missing | REQUESTS to core-fix/islands; no owner now. See Round 3 |

## 6. Rendering, adapters, deploy

| Feature | Class | Evidence / what is missing |
|---|---|---|
| `output: static|server`, prerender opt-in | done | `rendering.md`, `endpoints.py` |
| Standalone server: HOST/PORT, ETag/304, immutable, br/gz, multi-process | done | rt_server (HOST/PORT, `--port` precedence), `transport.py`. `SO_REUSEPORT` workers |
| `@astrojs/node` `mode: middleware` (embed in another server) | n/e | no Node `http` handler; a CGI/FastCGI-like or reverse-proxy recipe is the equivalent |
| `experimentalDisableStreaming`, `bodySizeLimit`, `serverEntrypoint` options | partial | `max_body_bytes` done (rt_server 413) |
| `security.checkOrigin` | done | [gate.blood:117-122,417](/home/ubuntu/dev/bloodstro/rt/src/gate.blood:117), rt_server (8 tests, Origin, Sec-Fetch-Site, multipart) |
| `security.allowedDomains` | missing | not in plan |
| CSP (`hashes`, `resources`, `strictDynamic`, `Astro.csp.insertDirective`) | partial | `extras/src/security.blood`, rt_server csp tests (header + meta hash). `ctx.csp.insert_*` API missing; `strictDynamic` and script `resources` unverified |
| Security headers preset/HSTS | done | `security.py` |
| Sessions | partial | memory + file driver: [gate.blood:138-270](/home/ubuntu/dev/bloodstro/rt/src/gate.blood:138), `Session` ctx.blood:99-160, `config.blood:95-104`; rt_server contains the word "session" but no named session test found; no unit tests for gate.blood sessions (3 tests in gate.blood: check). Signing/encryption of cookie id: only `is_session_id` shape check seen. Unticked |
| Session drivers redis/unstorage, `session.cookie` options, `ttl` | partial | `cookie_name`, `ttl_seconds`, `secure_cookie`; no pluggable driver trait |
| Route cache (`routeRules`, `swr`, `maxAge`, tags, invalidate) | partial | `gate.blood:278-403`, config `CacheConfig`; rt_server shows no `swr`/cache test (`grep -il swr areas/*.py` empty). Unticked, untested at conformance level |
| `Astro.cache.set/tag/invalidate`, `cache.provider`, `cache:active` | partial | `ctx.cache_set/tag/disable/invalidate_*`; no provider API |
| Env schema (`envField.*`, client/server, public/secret, validation, `getSecret`, `astro:env/client|server`) | partial | `rt/src/x_env.blood` (392 lines, 4 units), server.blood:38 load; `rt_server` mentions env; client-side `astro:env/client` (public values into templates/scripts) missing |
| Logger (levels, JSON, compose, custom destination) | partial | levels, `--verbose/--silent`, request lines (rt_server). `logger: json/node/compose` and per-integration logger missing |
| Middleware `before`/`after`, locals | partial | middleware.md; `next()`, `sequence()`, response replacement, typed locals: plan (rt), not present (`grep -n "fn sequence\|next(" rt/src cli/src` is empty). Local values are `str`/JSON only ([ctx.blood:313-318,365-375](/home/ubuntu/dev/bloodstro/rt/src/ctx.blood:313)) |
| `astro:middleware` `defineMiddleware`, `onRequest`, `MiddlewareHandler`, `createContext`, `trySerializeLocals`, `isLocalsSerializable` | missing | partly plan |
| Actions (`defineAction`, `ActionError`, `isInputError`, `isActionError`, `accept: form|json`, `getActionContext`, `actions.x.orThrow`, `getActionPath`, `Astro.getActionResult`) | missing | plan (rt); only the `/_actions` prefix check exists |
| Container API (`experimental_AstroContainer.renderToString`) | missing | not in plan; parity.md lists it |
| Adapters Vercel/Netlify/Cloudflare/Deno | n/e | Blood native binary; replacement is Docker/systemd (plan, build) |
| Dockerfile/systemd generator | missing | plan (build); `grep -il dockerfile bloodstro/cli` is empty |
| Cloudflare-style `_headers`/`_redirects` output (`adapterFeatures.staticHeaders`) | missing | not in plan |
| Response `Server-Timing`, `HEAD` handling, `OPTIONS` | partial | OPTIONS done (501ce0e) |
| Request `Accept-Encoding` negotiation | done | 501ce0e, `transport.py` |

## 7. Build pipeline

| Feature | Class | Evidence / what is missing |
|---|---|---|
| Fingerprinted `/_bs/<hash>` assets, CSS merge/minify | done | `styles.py`, `transport.py` |
| Precompression `.br/.gz` | done | `extras/src/compress.blood` (own brotli encoder, 24% bigger than q11, GAPS) |
| Incremental rebuild (digest) | done | parity.md, `bench/RESULTS.md` (0.5 to 0.9 s) |
| Cold build time/memory | partial | plan (build): `cli/scripts/perf.sh`, seed (commit 05479d8): cold 15 s CPU, 549 MB (from 47 s/941 MB). Targets (<5 s, <450 MB) not met per that commit message |
| Duplicate source compiled twice (`rt/src/x_*.blood` vs `extras/src/*.blood`: cookies, env, i18n, security, util, 1,600 lines) | partial | a probable compile-time/memory cost; no tracking. Hypothesis, not measured. See Round 3 build |
| `vite` passthrough, `vite.plugins` | n/e | no Vite |
| `import.meta.glob`, `?url|?raw|?inline`, asset imports from `src/assets` | missing | plan (compiler) |
| Prefetch (`data-astro-prefetch`, strategies, `prefetch()` API) | partial | `bs-prefetch.js`; `prefetchAll`/`defaultStrategy` map to `prefetch` string; programmatic `prefetch(url, {eagerness})` missing. No conformance test named prefetch (`grep -il prefetch areas/*.py` empty) |
| Fonts API | missing | plan (content) |
| Images: `<Image>`/`<Picture>` build-time resize, jpeg/png/webp lossless | partial | `extras/src/img.blood`; no AVIF, lossy WebP, EXIF, `inferSize`, `getImage()` as a function, `layout`, SVG as component, `/_image` endpoint, remote images (`domains`, `remotePatterns`), `service` choice (`noop`), `limitInputPixels`. Plan has `/_bs/image`, remote, layout, SVG; `getImage()` function and `noop` service are not in plan |
| `astro:assets` `getImage`, `inferRemoteSize`, `imageConfig`, `getConfiguredImageService`, `isLocalService` | missing | `getImage` not in plan |
| HTML `<link rel=preload>` for fonts/scripts, `modulepreload` | missing | not in plan |
| Source maps for scripts | missing | not in plan |
| Experimental flags (`experimental.*`: queuedRendering, `svgo`, `contentIntellisense`, `clientPrerender`) | n/e | JS-specific |
| `legacy.collectionsBackwardsCompat` | n/e | |
| Integrations API hooks (`config:setup`, `config:done`, `server:setup/start/done`, `build:start/setup/ssr/generated/done`, `route:setup`, `routes:resolved`, `collections:resolved`; `injectRoute`, `injectScript`, `addMiddleware`, `addRenderer`, `addClientDirective`, `addWatchFile`, `addDevToolbarApp`, `updateConfig`) | missing | plan (build) |
| Official integrations (`@astrojs/sitemap`, `rss`, `mdx`, `tailwind`, `partytown`, `db`) | partial | sitemap/rss/mdx built in; `partytown`, `tailwind` (needs a Tailwind CSS compiler, n/e) and `astro:db` (Astro DB, n/e) |
| `sitemap-index.xml` | missing | see Content |
| `robots.txt` helper | missing | trivial; user can write an endpoint. Not needed |

## 8. Editor/tooling

| Feature | Class | Evidence / what is missing |
|---|---|---|
| VS Code extension + LSP | partial | `editor/` (38 of 39 tests, not run in real VS Code per GAPS); no formatter |
| Prettier plugin / TS plugin | n/e | |
| `bloodstro check` with `.bstro` line mapping | done | e2e, docs `errors` |
| Test helpers (`render_to_string`) | missing | see Container |

## Spot-check of ticked / "works" claims

| Claim | Verdict |
|---|---|
| PARITY_PLAN paginate (6f45fdc) | real: [paginate.blood](/home/ubuntu/dev/bloodstro/rt/src/paginate.blood) (198 lines, 4 units) + `rt_pagination.py`. Not a stub |
| parity.md "Query API: works" | `getEntries`, `filter`, `render()` return shape not verified; claim is a bit generous |
| parity.md "Content layer cache: works" | it is the Blood compiler's store, not a content digest cache. Works as observed in bench; the label matches Astro's observable behavior, not its mechanism |
| parity.md "Prefetch: works" | no conformance area names prefetch; only the JS asset exists. Treat as partial until tested |
| parity.md "Syntax highlighting" | now improved (bcfb4de) but still line lexers, not Shiki-accurate tokenization |
| parity.md rows still saying "missing" that are now (partly) implemented: spread, dynamic tags, `rewrite`, `build.format`, 500, `getStaticPaths props`, ternary, `style={{}}`, `cookies.set`, `clientAddress`, `HOST/PORT`, `checkOrigin`, CSP, sessions, route cache, env, i18n, server islands, client directive options, `transition:*`, route priority | stale doc; lead's refresh step already planned |
| Lookalike risk: i18n, sessions, route cache, env, server islands | real code exists (cite above), but each has only unit tests or no conformance check, and the compiler side of server islands is not present. Do not tick without an Astro-oracle conformance check |
| Lookalike risk: `rt/src/x_*.blood` | vendored copies of `extras/src/*`; code real, but drift between the two copies is possible (no diff check) |
| Fake items found | none that are stubs returning constants. Gaps are tests/wiring, listed above |

## Not in PARITY_PLAN.md

Owner by RESUME.md file ownership. "Acceptance" is one line.

| Feature | Class | Owner | Acceptance |
|---|---|---|---|
| `getEntries`, filter callback, `Entry.collection/digest/file_path`, `remarkPluginFrontmatter` | partial/missing | content | conformance `content_data`: `getEntries([ref,ref])` equals Astro for a 3-entry fixture; `render()` returns `remark_plugin_frontmatter` |
| `sitemap-index.xml` + `sitemap-0.xml`, `filter`, `lastmod`, i18n alternates | partial | content | diff against `@astrojs/sitemap` output for the demo site is empty |
| MDX `components` overrides | missing | content | `<Content components={{h1: MyH1}}/>`-equivalent renders custom `h1` in `content_data` area |
| Shiki `wrap`, transformers (`line highlight`, diff), `excludeLangs` | missing | content | fixture with `{1,3}` meta and `// [!code ++]` gives same classes as Shiki |
| `getImage()` function, `noop` service, `inferSize`, `<ResponsiveImage>` | missing | content | `get_image(src, width)` returns `{src, srcset, attributes}` identical shape to Astro for a local PNG |
| Scoped-style strategy `attribute|class|where` | partial | compiler | three fixtures produce the Astro-selector shapes from `scopedStyleStrategy` |
| `Astro.generator`, `originPathname`, `routePattern`, `statusText`, `cookies.has/get().json()` | missing | rt (ctx.blood), compiler for template access | e2e page prints each value, matching Astro's for a dynamic route |
| `.html` pages | missing | compiler (parse.blood/gen.blood route kind) | `src/pages/x.html` is served verbatim under `/x/` like Astro |
| Island props types (Map/Set/Date/URL/BigInt) and client slots | partial | compiler + islands (islands/src is unowned; compiler took it by REQUESTS) | `Date` prop round-trips into the island as a `Date`-typed value in `_islands_browser.py` |
| Island API `focus`, clipboard write, keydown/scroll listeners | missing | build (islands/client unowned: assign to build) | demo `CopyCode` copies via Blood only; `/` focuses search |
| `srcDir`, `publicDir`, `outDir`, `cacheDir`, `root` config keys; `server.headers`, `allowedHosts` | missing | build (project.blood) + rt for headers | project with `publicDir: "static"` builds like Astro |
| `build.assets`, `assetsPrefix`, `serverEntry`, `inlineStylesheets: always|never|auto` | missing | build | built HTML references CDN prefix; `never` emits a `<link>` for every page |
| `parse_cfg` replaced by real config evaluation (typed) | partial | build | a config value containing `}` or a comment does not change the parsed result (unit) |
| `create-key`, `preferences` n/a, `build --force`, `--mode`, `--logLevel` | missing | build | `bloodstro create-key` prints a key accepted as `secret_key` |
| `security.allowedDomains`, `ctx.csp.insert_*` | missing | rt | request with a spoofed Host/X-Forwarded-Host is ignored; `insert_script_src` appears in the header |
| Container/`render_to_string` | missing | rt (rt/src/render.blood) | unit test renders a `.bstro` component with props to a string and compares to `bloodstro build` output |
| `astro:env/client` equivalent for templates and scripts | missing | rt (+ compiler wiring) | `PUBLIC_X` readable from a `.bstro` template, private secret rejected at compile time |
| Programmatic `prefetch()`, prefetch conformance | partial | build (extras assets are shared: rt owns extras wiring; assign to rt) | browser test: `data-bs-prefetch=hover` issues one fetch on hover |
| Client router `navigate()`, swap functions, `astro:*`-like event names doc | partial | rt (extras wiring) | `navigate('/x')` in a browser test updates the DOM and `bs:page-load` fires |
| `fetch.blood` advanced-routing hook and `sequence` of built-in handlers | missing | rt | user `src/fetch.blood` can wrap `pages`/`middleware`/`actions` handlers and set a header |
| Static headers/redirect files (`_headers`, `_redirects`) | missing | build | `build` emits both for the configured headers/redirects |
| Dev `server.headers`/CORS, host check | missing | rt | response has configured header in dev and prod |
| Conformance coverage for i18n, sessions, route cache, server islands, prefetch, `build_format` unit | missing tests | rt (rt_*.py) | each has an `rt_*` area with Astro-oracle expected values |
| Compiler side of `server:defer` (not found in `codegen.blood`) | missing | compiler | page with `server:defer` emits the placeholder + script; `/_server-islands/X` returns the component |
| Duplicate `rt/src/x_*` vs `extras/src/*` | build-cost | rt + build | one copy remains; build CPU/RSS before/after in perf.sh output |

## Summary

Counts, from the section tables (rows, not sub-features; several rows bundle features, and 'missing tests' rows in the second table are not counted): done 46, partial 47, missing 32, n/e 11. The 'Not in PARITY_PLAN.md' table lists 25 further items no agent owns.

Top 15 gaps by user impact:
1. Cold build time and memory (15 s CPU, 549 MB vs Astro 2.9 s, 450 MB; probable duplicate `x_*` compile).
2. Middleware `next()`/`sequence()`/response replacement.
3. Actions (no handler, only a prefix check).
4. Streaming SSR.
5. Integration API (no hooks at all, so no extension path).
6. Script bundling and `import.meta.glob`/asset imports (code exists untracked, untested).
7. Server islands compiler side (rt side exists).
8. Conformance coverage for i18n, sessions, route cache (code present, no oracle test).
9. Markdown/MDX extension: remark/rehype hooks, `components` overrides, Shiki accuracy.
10. Image service: AVIF/lossy WebP, `/_image`, remote, `getImage`, layout.
11. Sitemap index and filters.
12. CLI: `--host`, `--open`, `--config`, `--root`, `add`, `info`, `sync`; `srcDir`/`publicDir`/`outDir`.
13. Container API / `render_to_string` for tests.
14. Fonts API.
15. Dev HMR (CSS swap, island re-mount) and `server.headers`/`allowedHosts`.

Ticked items believed fake: none. Risk items: parity.md rows now stale in both directions (fixed features still shown "missing"; prefetch shown "works" without a test), and unticked rt features (sessions, route cache, i18n, env) with no conformance area.

## Round 3 items

### rt (rt/**, extras wiring, conformance/areas/rt_*.py)
- [ ] Middleware `next()`, `sequence()`, response replacement: `rt_middleware.py` runs three chained handlers and compares header order and short-circuit body with the same chain on Astro
- [ ] Actions `/_actions/<name>`: `rt_actions.py` posts JSON and form data to an input-validated action, checks 200 result, 400 `ActionInputError` with field errors, and a form POST without JS redirecting back with the result in `ctx.action_result()`
- [ ] Streaming SSR: `rt_stream.py` reads the first chunk of a page whose body awaits 500 ms and gets `<head>` in under 100 ms
- [ ] Conformance for existing i18n code: `rt_i18n.py` diffs `prefixDefaultLocale`, `fallback` (redirect and rewrite), `redirectToDefaultLocale`, `getRelativeLocaleUrl`, `getPathByLocale`, `getLocaleByPath` against an Astro build of the same config
- [ ] Conformance for sessions: `rt_session.py` sets, reads, regenerates and destroys a session across requests with the memory and file drivers, and a tampered cookie id gets a new session
- [ ] Conformance for route cache: `rt_cache.py` checks `HIT`/`STALE`/`MISS` with `maxAge`, `swr`, tag invalidation and disabled-in-dev
- [ ] Server islands endpoint: `rt_server_islands.py` fetches `/_server-islands/<Name>` with encrypted props and gets the component HTML; tampered props give 400
- [ ] `ctx.generator`, `origin_pathname`, `route_pattern`, `status_text`, `cookies.has`, typed cookie reads: `rt_ctx.py` prints each for a dynamic route and equals the Astro values
- [ ] `security.allowedDomains` and `ctx.csp.insert_script_src/style_src/directive`: `rt_security.py` ignores a spoofed `X-Forwarded-Host` and shows the inserted directive in the CSP header
- [ ] `render_to_string(component, props)` (Container API): unit test output equals the built page's HTML for the same component
- [ ] Public env for templates (`astro:env/client` equivalent): `PUBLIC_*` fields readable in `.bstro`, secret fields rejected at compile time (with compiler), validated at start with a clear error
- [ ] `src/fetch.blood` advanced-routing hook with `pages`, `middleware`, `actions` handlers: `rt_fetch.py` shows a user handler wrapping the page handler adds a header
- [ ] Dev `server.headers`, `allowedHosts`: `rt_server.py` checks the header on static and on-demand responses and a 403 for a foreign Host
- [ ] Client router `navigate()`, `bs:*` event docs, programmatic `prefetch(url, {eagerness})`: browser test navigates and prefetches once per hover
- [ ] Remove the duplicate `rt/src/x_*.blood` copies of `extras/src/*` (or generate one from the other): `bloodstro/cli/scripts/perf.sh cold` shows lower CPU/RSS and a diff check proves a single source

### compiler (cli/src/{parse,codegen,gen,css,front,ast}.blood, conformance/areas/compiler_*.py)
- [ ] `server:defer` codegen with fallback slot calling `rt.server_island`: `compiler_islands.py` renders the placeholder, the loader script and the fallback HTML, matching Astro's `<server-island>` shape
- [ ] Script bundling with relative imports and TS: `compiler_scripts.py` builds a page whose `<script>` imports `./x.ts` and a shared module used by two pages, and checks one hashed shared chunk plus minified output
- [ ] `import.meta.glob`-style helper and `?raw`/`?url`/`?inline` imports: `compiler_assets.py` reads a glob of 3 files and a raw import, equal to Astro
- [ ] `slots.render(name, args)` and function-child slots: `compiler_expr.py` renders a callback slot with args
- [ ] `scopedStyleStrategy` `attribute|class|where` (config read from project): `compiler_styles.py` compares selectors with Astro for each
- [ ] `define:vars` on `<style>` scoped to the element, as Astro does: `styles.py` fixture
- [ ] `.html` pages: `compiler_routes.py` serves `src/pages/x.html` verbatim
- [ ] Island props with `Date`, `Map`, `Set`, `URL`, `BigInt`, and named slots into client islands: `_islands_browser.py` checks values round-trip
- [ ] Template access to `ctx.generator/route_pattern/origin_pathname` and public env: compile test with a missing/secret name gives a `.bstro` line-mapped error
- [ ] `transition:animate` custom objects (`slide`, `initial`, `none`) and `transition:persist-props`: `compiler_transition.py` compares CSS/attrs with Astro
- [ ] `<Debug>`, `<ResponsiveImage>`, `<ResponsivePicture>`, `<Font>` tags registered as built-ins: `compiler_expr.py` renders each
- [ ] Compile-time: report `blood` check time per generated unit and emit fewer, smaller units: unit test pins generated line count for the demo within a budget (lead sets the number from `perf.sh`)

### content (content/**, extras/src/{img,code}*, conformance/areas/content_*.py)
- [ ] Commit and test the data loaders (JSON/YAML/TOML, `file()`, custom loaders, `reference()`, `image()`): `content_data.py` shows each loader result equals the Astro content layer for the same fixture
- [ ] `getEntries`, filter-callback `getCollection`, `Entry.collection/digest/file_path`, `remarkPluginFrontmatter`: `content_data.py` equality check
- [ ] Sitemap index (`sitemap-index.xml`, `sitemap-0.xml`) with `filter`, `lastmod`, i18n alternates: output diff against `@astrojs/sitemap` is empty
- [ ] MDX `components` overrides in `<Content/>`: `content_mdx.py` renders custom `h1`/`a`
- [ ] Remark/rehype-style hooks as Blood functions over the md AST, configured in config: `content_markdown.py` adds an external-link attribute and a custom heading id
- [ ] Shiki-compatible output: `wrap`, line highlight and `[!code ++]` transformers, `excludeLangs`; `content_highlight.py` fixtures
- [ ] `get_image()` function, `noop` service, `inferSize`, `layout` with CSS: `content_images.py` shape equality with Astro's `getImage` result
- [ ] On-demand `/_bs/image` with remote allowlist: `content_images.py` fetches a resized image and a disallowed host gives 403
- [ ] Fonts API (local and downloaded, preload, fallback metrics): `content_fonts.py` checks `@font-face`, preload link and `size-adjust` fallback
- [ ] Live collections: `content_live.py` fetches entries at request time with cache hints
- [ ] RSS options (`stylesheet`, `customData`, `trailingSlash`, `content`): diff against `@astrojs/rss`

### build (cli/src/{main,build,project,scaffold,islands,util,post}.blood, scripts, fixtures, workspace.blood, conformance/areas/build_*.py)
- [ ] Cold build under 5 s CPU and 450 MB peak RSS on the demo: `scripts/perf.sh cold` prints both numbers and a check fails above budget; keep the seed
- [ ] Warm one-page rebuild under 0.5 s: `perf.sh edit`
- [ ] CLI flags `--host`, `--open`, `--config`, `--root`, `--mode`, `--logLevel`, `build --force`: `build_cli.py` checks each
- [ ] `add`, `info`, `sync`, `create-key`: `build_cli.py` runs each in a scratch project
- [ ] Real config evaluation (replace text scan in `project.blood parse_cfg`): unit tests with braces and comments in values
- [ ] Config keys `srcDir`, `publicDir`, `outDir`, `cacheDir`, `build.assets`, `assetsPrefix`, `serverEntry`, `inlineStylesheets`: `build_config.py` fixtures
- [ ] Integration hooks (`config:setup`, `config:done`, `server:setup`, `build:start`, `build:done`, `routes:resolved`, `injectRoute`, `injectScript`, `addMiddleware`): `build_integrations.py` loads a Blood module that injects a route and a script
- [ ] Dev HMR for CSS and island re-mount: `dev.py` checks no page reload on a CSS edit
- [ ] `_headers`/`_redirects` emit, Dockerfile and systemd unit generators: `build_deploy.py` parses output and builds the image if docker is present
- [ ] Island client API `focus`, clipboard write, keydown/scroll listeners (islands/client): browser test in demo `CopyCode`
- [ ] Refresh `docs/guides/parity.md` rows for the features above with proofs (lead task)

### demo (bloodstro-demo/, shown next to astro-compare)
- [ ] Server-island page (user-specific greeting with `server:defer` and a fallback) beside the Astro twin; both pages return equal static shell HTML
- [ ] Actions page: contact form with validation and progressive enhancement; same inputs produce the same error text
- [ ] i18n section `/en`, `/fr` with fallback and a language switcher using `locale_url`
- [ ] Sessions page (visit counter) and route-cache page (`/api/time.json` with `swr`), with `X-Cache` visible
- [ ] Middleware chain with `sequence` (request id, auth gate, timing header)
- [ ] Data collections page (JSON authors + YAML tags with `reference()`), and a TOML-config page
- [ ] Image gallery page using `<Picture>` with markdown images and `get_image()`
- [ ] Fonts page with a local font via the Fonts API and preload
- [ ] View-transition showcase (`transition:name`, `persist`, `animate`) between list and detail
- [ ] Script page with a bundled TypeScript-style module and `import.meta.glob`
- [ ] Sitemap index and env-driven (`PUBLIC_*`) footer
- [ ] Bench page listing build CPU/RSS per phase generated from `perf.sh`, next to the Astro numbers
