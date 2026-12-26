# Astro parity

Every row of the Astro 7.5.3 feature matrix (`bench/ASTRO_FEATURES.md`, 91 rows), with Bloodstro's state at
mainline state at `70f369e` plus the dev-strings merge `ef6d816`. **works**: the Astro behavior is there, apart from syntax
differences and any difference named in the row. **partial**: usable, with the remaining gaps named.
**missing**: not available from a Bloodstro project. **N/A**: the feature does not apply to a Blood codebase
or is deliberately not matched.

## How to read this page

- States are grounded in [`PARITY_PLAN.md`](../PARITY_PLAN.md) (161 checkbox rows at this commit: **147 `[x]`, 10 `[~]` and 4 `[ ]`**)
  and cross-checked against the code (`bloodstro/rt/src/config.blood`, `bloodstro/cli/src/project.blood`,
  `bloodstro/cli/src/codegen.blood`, `bloodstro/content/src/`). In citations, `L<number>` is a 1-based line
  number in `PARITY_PLAN.md` (e.g. `L10` is `PARITY_PLAN.md:10`).
- The "Proof" column links either a runnable snippet or guide check executed by `docs/check.sh` (`bash
  docs/check.sh`) or the `PARITY_PLAN.md` line whose conformance test result backs the row. Snippets
  in this page's own [#proofs](#proofs) section are executed on every `docs/check.sh` run; `expect` blocks
  marked `GET` run against `bloodstro preview`.
- **Conformance snapshot vs full run**: the committed `bloodstro/conformance/RESULTS.md` (generated
  2026-12-24 01:53:11) is a **partial 17-area snapshot** reporting **449 pass, 0 fail, 449 total**. The suite
  in `bloodstro/conformance/areas/` contains **148 non-underscore `*.py` area scripts**, run all together by
  `bash bloodstro/conformance/run.sh` (`python3 bloodstro/conformance/run.py`). This documentation refresh
  ran `docs/check.sh`, **not** a full 148-area conformance run that regenerates `RESULTS.md`.
- Nothing on this page claims Python is part of building or running a site: the compiler, runtime, content
  pipeline and bundler are Blood. `docs/check.py` is only the Python harness that extracts and executes the
  Markdown snippets.


## 1. Project layout and CLI

| Feature | State | Notes | Proof |
|---|---|---|---|
| Directory convention | works | `src/pages`, `src/components`, `src/layouts`, `src/content`, `src/middleware.blood`, `src/actions.blood`, `public/` (copied verbatim) and `bloodstro.config.blood`; `src_dir`/`public_dir`/`out_dir`/`cache_dir` are configurable (L112). | [getting started](getting-started.md), [public copy](#proofs) |
| CLI | works | `new` (templates `minimal`/`blog`/`docs`/`app`), `build`, `dev` (plus `dev stop`/`status`/`logs`), `preview`, `check`, `sync`, `info`, `db`, `add` (built-in recipes/settings), `create-key`, `pkg`, `cache`. Flags include `--root`, `--config`, `--site`, `--base`, `--outDir`, `--port`, `--host`, `--open`, `--mode`, `--precompress`, `--timings`, `--verbose`, `--silent`, `--background`, `--allowed-hosts` (L105 `build_cli`). | [getting started](getting-started.md), [unknown command](#proofs) |
| Config API | works | Typed Blood `Config` struct returned by `pub fn config() -> bloodstro.rt.Config` in `bloodstro.config.blood`, plus config module functions `markdown()`, `markdown_hooks()`, `image()` and `fonts()`. Fields are flat snake_case (`prefetch_all`, `prefetch_default_strategy` rather than nested `prefetch.prefetchAll`); non-literal build-option values are evaluated from the compiled config (L111 `build_config` 14/14). `vite` config passthrough is a user-approved N/A (L232). | [configuration](configuration.md) |
| Build options | partial | `build_format` (`.Directory`/`.File`/`.Preserve`), `inline_stylesheets` (`always`/`never`/`auto`) with `inline_limit`, `build_assets` and `assets_prefix` exist and are tested against Astro (L112, L136 `compiler_inline` 12/12). Partial: `build.concurrency` is not a `Config` field, and `build_redirects` is a stripped text-only key rather than a `Config` field (L224). | [configuration](configuration.md) |
| Dev server | works | Incremental rebuild with SSE live reload at `/_bs/dev`, CSS-only hot swap without a page reload, island-only re-mount, zero-downtime server worker swap on a shared listening socket, `.bloodstro/dev-error.html` error page while keeping the server alive, and a dev toolbar on by default. | [dev](#develop-mode-bloodstro-dev), [getting started](getting-started.md) |
| Preview | works | `bloodstro preview` runs `dist/server` for server output or `.bloodstro/bin/site --static` for static output, with strict Host-header checking (`--host-check`, `--allowed-hosts`). | [rendering](rendering.md) (every `GET` expectation on this page and the guides runs under `bloodstro preview`) |
| `astro check` | works | `bloodstro check` compiles every page and type-checks the generated Blood, with errors mapped to `.bstro` `file:line:col`. | [errors](components.md#errors-point-at-your-file) |
| Telemetry | N/A | Bloodstro collects and sends nothing. | `bloodstro --help` (no telemetry option or command) |

## 2. Components and templating

| Feature | State | Notes | Proof |
|---|---|---|---|
| File shape | works | `---` fence with Blood code, then the template; `.bstro` and `.html` routes, Markdown/MDX pages. | [components](components.md) |
| Expressions | works | Escaped `{expr}`, `&&`, `if`/`else`, `match`, JavaScript `?:` ternary (nested ternaries included), `.map` closures (Blood and JS-style), `<Fragment>` and `<>...</>`. | [expressions](components.md#template-expressions) |
| Props | works | `struct Props` with defaults and destructuring, required props checked at compile time, `{...p}` struct spread on components (write the spread first; named props after it override) and `{name}` shorthand. Framework islands and `server:defer` intentionally reject `{...spread}`. | [props](components.md#props), [spread errors](components.md#attributes) |
| Slots | works | Default, named and fallback slots, `<Fragment slot>`, `slots.has`, and `slots.render("name", args)` with escaped args (L25, L78 `compiler_slots` 4/4 plus `compiler_r6_slots` 4/4 vs Astro). | [slots](components.md#slots) |
| Attributes | works | `class:list`, booleans, `set:html`, `set:text`, `is:inline`, `is:global`, `is:raw`, `style={{...}}` style objects (kebab-cased keys), `{...p}` list spread and `{id}` shorthand on elements, dynamic `<Tag>` tags from variables, `transition:*` and `server:defer` (L134 `compiler_template`). | [attributes](components.md#attributes), [syntax proof](#proofs) |
| `<style>` | works | Scoped by default (`:where(.bs-hash)`), `scoped_style_strategy` `.Where`/`.Class`/`.Attribute` (L79 `compiler_styles` 9/9 vs Astro), `:global()` (keeps descendant spaces), `is:global`, and `define:vars` written as per-element inline custom properties (L80 `compiler_styles` 6/6 vs Astro). Pruned per page group and merged. No built-in Sass/Less/Stylus preprocessor. | [styles](styles-and-scripts.md) |
| `<script>` | partial | Hoisted, deduplicated `type="module"` scripts and `is:inline`; relative imports resolve and code-split into shared hashed chunks with minified output, and `<script lang="ts">` compiles (plain JS uses native resolution, TS shells out to esbuild via `$ESBUILD` or PATH; L29, L76 `compiler_scripts` 9/9). Still partial for one bug: `<script define:vars>` wraps values in an object (`const a = {"a":1}` in `codegen.blood`) — pass data via `data-*` attributes instead. | [scripts](styles-and-scripts.md#scripts) |
| Components | works | Blood components imported in frontmatter, PascalCase tags, `.astro` paths read as `.bstro`, and dynamic tag names from variables (`let Tag = "h2"` then `<Tag>`). | [components](components.md), [syntax proof](#proofs) |
| Layouts | works | Plain components with `<slot />`, nesting, and `layout:` in Markdown frontmatter. | [layouts](layouts.md) |
| `Astro` global in components | works | Request context is `ctx`: `param`, query, headers, `cookie`/`cookie_json`/`cookie_has`, `set_cookie`/`delete_cookie` (`CookieOptions`, L19), `body_json`/`body_text`, status, headers, redirect, locals, `session`, `cache_set`/`cache_tag`, `let _ = ctx.rewrite("/target")`, `client_address()`, `ctx.generator()` method (`"Bloodstro v0.1.0"`), `ctx.route_pattern` field and `ctx.origin_pathname()` method. | [ctx](components.md#the-ctx-object) |
| Built-in components | works | Built-ins `<Code>`, `<Image>`, `<Picture>`, `<Debug>` (byte-equal L85 `compiler_builtins` 11/11), `<Font>`, `<ResponsiveImage>` and `<ResponsivePicture>` without imports; client router enabled with `view_transitions: true`. | [built-ins](built-in-components.md) |
| Streaming | partial | On-demand pages stream `<head>` before slow body work (`stream: true` default; `rt_stream` 5/5 vs live Astro on `/slow`, `/inlayout` and `/fast`, L10 and L60). Partial because separate streaming endpoint responses are still undiffed (L10 `[~]`); page streaming is also disabled where middleware hooks run. | PARITY_PLAN.md L10 (open `[~]` row; page streaming itself in L60 `[x]`) |
| HTML minification | works | `compress_html` (default `true`) compresses template text at codegen using Astro's `compressHTML: "jsx"` rule: line breaks and surrounding indentation collapse to one space, runs of spaces within one text line and HTML comments stay, `<pre>` is untouched. There is no whole-document static minify pass; `.html` pages are copied verbatim. | [compress_html](configuration.md#compress_html) |
| TS / JSX | N/A | Frontmatter is typed Blood, not TypeScript or JSX. `.jsx`/`.tsx` imports are still supported inside framework islands via esbuild. | [islands](islands.md) |

## 3. Routing

| Feature | State | Notes | Proof |
|---|---|---|---|
| File-based | works | `.bstro`, `.md`, `.mdx`, `.html` served verbatim (L81), `.blood` endpoints, `index`, `_` prefix ignored, duplicate routes rejected. | [routing](routing.md#static-routes) |
| Dynamic | partial | `[param]`, `[...rest]` and mixed static/dynamic segments (`game-[title]`) work, including UTF-8 and reserved-character slugs (L135). Still partial: `[lang]-[version]` (two params in one segment) compiles but the server exits with `route conflict` (known bug in Troubleshooting). | [dynamic](routing.md#dynamic-routes-and-get_static_paths), [troubleshooting](troubleshooting.md) |
| `getStaticPaths()` | works | `get_static_paths()` with `StaticPath.of(param, value)` plus `.with_prop("key", value)` props read in the page with `ctx.prop("key")`; encoded slugs match Astro's written files and served URLs (L135 `compiler_routes` 18/18). | [dynamic](routing.md#dynamic-routes-and-get_static_paths) |
| `paginate()` | works | Pagination helpers return `data`, `start`/`end`/`total`, `current_page`/`size`/`last_page` and `url.{current,prev,next,first,last}` with Astro-like URL patterns (L20). | [pagination](routing.md#pagination) |
| Priority rules | works | Static before dynamic, longer/mixed static segments before `[param]`, `[param]` before `[...rest]`, prerendered before on-demand, and endpoints before pages (L30; `compiler_routes` priority suites vs Astro). | [priority](routing.md#route-priority) |
| Reserved internal routes | works | `/_bs/*` assets/dev, `/_image`, `/_actions/*` and `/_server-islands/*` are reserved and answer before user routes so a `[...rest]` page cannot shadow them (L138 `compiler_reserved` 8/8 vs live `@astrojs/node`). | PARITY_PLAN.md L138 |
| `base` | works | `base` prefixes routes and asset/ctx URLs, and can be set in config or overridden with `--base` on `build`/`dev` (L111/L112 config evaluation). | [base](configuration.md#base) |
| `trailingSlash` | works | `.Ignore`, `.Always`, `.Never`. Intentional difference: the server redirects with 308 where Astro redirects with 301. | [trailing slash](routing.md#trailing-slashes) |
| Redirects | works | Config `redirects` with params and rest params, status codes, static meta-refresh pages, `ctx.redirect`, and `build_redirects: false` to suppress redirect pages (L224 vs Astro `build.redirects: false`). | [redirects](redirects.md) |
| Rewrites | works | `let _ = ctx.rewrite("/target")` in a page or `return .Some(ctx.rewrite("/target"))` in middleware renders the target route's content at the original URL (also covered by `rewrite` conformance area in `RESULTS.md`). | [rewrite proof](#proofs) |
| 404 / 500 pages | partial | `404.bstro` builds `dist/404.html` and serves status 404. `500.bstro` builds `500.html` served with status 500 and `Cache-Control: no-store` for caught render errors (I/O, JSON, SQL, content errors in `rt/src/server.blood`). Still partial: an uncaught native trap aborts that shard process instead of rendering `500.bstro`. | [404](routing.md#the-404-page), [troubleshooting](troubleshooting.md) |
| Endpoints | works | `.blood` endpoints with `get`/`post`/`put`/`patch`/`delete`/`options`/`all` (405 otherwise), params and prerendered output in static builds. | [endpoints](endpoints.md) |
| Prerender toggle | works | `export prerender = true/false` in pages, `pub const prerender: bool` in endpoints, and `prerender_conflict_behavior` `"warn"`/`"error"`/`"ignore"` (`compiler_routes` 21/21 L137). | [rendering](rendering.md), [endpoints](endpoints.md) |
| i18n routing | works | `i18n` field on `Config` (`default_locale`, `locales`, `prefix_default_locale`, `fallback`, `routing_manual`, etc.), `ctx.current_locale`/`preferred_locale(s)`, locale URL helpers and `astro:i18n` helper equivalents (L15 and L61 `rt_i18n` 35/35 vs live Astro, L204 `rt_r6_i18n` 7/7). | PARITY_PLAN.md L15, L61, L204 |
| Advanced routing (7.0) | works | `src/fetch.blood` `site.routes.Steps` top-level request steps (`pages`, `middleware`, `actions` handlers; `rt_fetch_steps` 13/13 vs live Astro `src/fetch.ts`, L69) and an embeddable `src/server.blood` handler to mount a Bloodstro site under an outer handler in the same binary (`rt_embed` 9/9, L169). `astro/app` and `astro/fetch`/`astro/hono` equivalents are also in (L228, user-approved export subset). | PARITY_PLAN.md L69, L169, L228 |

## 4. Content

| Feature | State | Notes | Proof |
|---|---|---|---|
| Collections config | works | Schema is a Blood struct `@derive(std.Json)` validated at build with file and line. Cross-collection references use a `bloodstro.content.Ref` field plus `resolve_reference`/`reference_exists`, and image schemas use `bloodstro.content.ImageRef` plus `resolve_image` — Blood field types covering Astro's `reference()` and `image()` (`content_data` 8/8 vs Astro content layer, L34 and L89). | [collections](content-collections.md#rules) |
| Loaders | partial | Markdown/MDX directory collections, JSON/YAML/TOML `data_collection<T>(dir)` (glob), `file_collection<T>(path)` (Astro `file()`), custom `Vec<RawEntry>` loader functions via `collection_from<T>` (`content_loader` 3/3, second build 0 updated), and optional HTTP loaders (`content_net` 12/12 L160). Partial: mapping Markdoc tags directly to Blood components via `markdoc.config` still needs codegen (L158 `[~]`), and dev `ctx.watcher` for custom loaders is not wired in the CLI (L159 `[~]`). | [rules](content-collections.md#rules) |
| Query API | works | `collection<T>`, `get_entry<T>`, `get_entries`, `filter_entries`, `in_collection`, `find_entry` and `sort_by_date`; `Entry` has `data`, `body_html`, `headings`, `raw`, `collection`, `digest` (exact xxh64) and `file_path` (`content_data` 10/10, `content_r6_digest` 4/4, L90). | [query](content-collections.md#querying-a-collection) |
| Live collections | works | Live collections via `bloodstro.content.get_live_collection` / `get_live_entry` run on-demand loaders at request time in server pages, returning entries with cache hints (`content_live` 4/4, L38 and L98). | PARITY_PLAN.md L38, L98 |
| Content layer cache | works | Content store with entry digests and change detection (second unchanged loader build reports 0 updated, L159), and file-backed collections are compiled into the server binary at build time so on-demand pages do not re-read `src/content`. | PARITY_PLAN.md L159 |
| Type generation | N/A | Types are the Blood structs you write yourself; there are no generated TypeScript `.d.ts` declaration files. | [collections](content-collections.md) |
| Draft / dates / sorting | works | `draft: true` skipped, `date`/`pubDate`/`publishDate` and `sort_by_date`. | [collections](content-collections.md) |

## 5. Markdown and MDX

| Feature | State | Notes | Proof |
|---|---|---|---|
| Processor | works | Default native Sätteri-compatible Markdown (`bloodstro.content`: GFM, smart punctuation, GitHub-slugger heading ids, footnotes). Non-default `markdown()` options (`shiki_config`, `syntax_highlight` `shiki`/`prism`/`false`, `gfm`, `smartypants`) render through Astro's own installed processor in node at build time, byte-equal (`content_r6_md` 8/8, L219). Legacy unified plugin flags return Astro 7.5.3's own install-hint error (`remarkRehype` parity). | [markdown pages](markdown-mdx.md#markdown-pages) |
| Frontmatter | works | YAML (`---`) and TOML (`+++`) frontmatter on Markdown; `layout` prop; `fm_<key>` bindings in MDX. | [markdown pages](markdown-mdx.md#markdown-pages) |
| Syntax highlighting | works | Default `github-dark` Shiki-style theme with inline colors, plus named themes (`github-light`, `dracula`, `nord`, `one-dark-pro`, `vitesse-dark`, `monokai`), `css-variables` and `classes` + `highlight_css()`; `shiki_config` themes/`defaultColor`/`langs`/`langAlias` via the node processor path (L219); `wrap`, line highlight and `[!code ++]` transformers and `excludeLangs` (`content_highlight` 57/57, L94). Difference: tokenization uses built-in lexers (`highlight_languages()` ~30 languages and aliases), not TextMate grammars. | [highlighting](markdown-mdx.md#syntax-highlighting) |
| Remark/rehype plugins | partial | Blood `markdown_hooks()` (`source`, `html`, `heading_id` functions) work on config-driven page `.md` files (`content_r6_md`, L93 `[x]`, L219) and on collections (`content_hooks` 3/3, `remarkPluginFrontmatter`, L93). L36 remains `[~]` in `PARITY_PLAN.md`: user hooks are still not applied to page `.mdx` files in `src/pages` (L162 result note: collections get them via `Loader`, page `.md` works, page `.mdx` does not), and JS remark/rehype plugins are not run. | PARITY_PLAN.md L36 `[~]`, L93 `[x]`, L162 note |
| MDX | partial | `.mdx` compiles to `.bstro`: component imports, `export const`, Blood expressions and `{expr}`, component tags with Markdown children, `.map` closures, and `export const components = { h1: X }` element overrides inside the `.mdx` (`content_mdx` 1/1 vs `@astrojs/mdx`, L92). Partial: `components={...}` passed at the `<Content />` use site is not expressible (L92), and page `.mdx` in `src/pages` skips user `markdown_hooks()` (L162 note). | [MDX](markdown-mdx.md#mdx) |
| Reading time / TOC | works | `Entry.reading_minutes` and `Entry.headings` on collection entries. | [query](content-collections.md#querying-a-collection) |
| Images in Markdown | works | Images in Markdown (`![alt](./x.png)`) are optimized through the image pipeline with width/height, `srcset` and lazy loading (`content_images` 4/4, L35; gallery page L126). | PARITY_PLAN.md L35, L126 |

## 6. Islands and client directives

| Feature | State | Notes | Proof |
|---|---|---|---|
| Island markup | works | `<bloodstro-island>` wrapper with SSR HTML and props, and the loader script only on pages that have islands. Intentional tag-name difference from `<astro-island>`. | [islands](islands.md) |
| Directives | works | `client:load`, `client:idle` (`timeout`), `client:visible` (`rootMargin`), `client:media` (L214 `compiler_r6_media_prefetch` 6/6 with browser visual tests), `client:only` with fallback slot, and custom client directives via config (L27). Blood `client:only` takes no options; framework `client:only="react"` etc. chooses a framework renderer. | [directives](islands.md#client-directives) |
| Framework renderers | partial | Blood islands compile to wasm32. Framework islands support React, Preact, Vue (render-function `.js`/`.ts` components, no SFC) and precompiled Solid via esbuild (`client:only` L145, SSR worker for react/preact/vue L146, `build_frameworks` 5/5 non-browser + jsdom mount, and Chromium `demo_frameworks` 7/7 L180), with `tagged_props` for `Date`/`Map`/`Set`/`URL`/`BigInt` and named slots (L82). Partial: there is no Svelte renderer and `.vue`/`.svelte` single-file components are rejected with a compile error naming the framework compiler (`svelte` in particular is unsupported). | [islands](islands.md), PARITY_PLAN.md L145, L146, L180 |
| Plain JS pattern | N/A | Works anyway without an island runtime: hoisted bundled `<script>` and plain custom elements. | [scripts](styles-and-scripts.md#scripts) |
| Shared state | partial | No built-in nanostores-equivalent store library. Islands can share state through `localStorage` or DOM events (`CustomEvent`). | [hydration](islands.md#how-hydration-works) |
| Server islands | works | `<C server:defer>` with `slot="fallback"` in server output. Props are sealed into the URL and rendered at `server_islands_route_prefix` (default `/_server-islands/<Name>`); tampered props get 400, static output rejects `server:defer`, and bodies over `server_island_body_size_limit` get 413 (`rt_server_islands` 7/7 L21/L64, `compiler_serverisland` L28, L75). | PARITY_PLAN.md L21, L28, L64, L75 |
| Hydration order / `before-hydration` | N/A | Islands schedule hydration directly via their client directives. `before-hydration` script injection is supported for integrations (`inject_script` `BeforeHydration` stage, wired in L113 `build_integrations`), not as a separate user directive. | PARITY_PLAN.md L113 |

## 7. Rendering modes, adapters, deploy

| Feature | State | Notes | Proof |
|---|---|---|---|
| `output: 'static'` | works | `dist/` with HTML, `/_bs/` assets and `public/` files, plus `.gz`/`.br` copies only when `precompress` is enabled. | [static](rendering.md#static-output) |
| `output: 'server'` | works | `dist/server` native binary + `dist/client` static assets, with per-page `export prerender = true` opt-in. | [server](rendering.md#server-output) |
| `@astrojs/node` | works | Equivalent role filled by Bloodstro's own native server binary rather than `@astrojs/node`: `HOST`/`PORT` env vars and `--host`/`--port` flags (L19 `rt_server` 23/23), `client_address()`, cookie set/delete options, ETag/304, immutable `/_bs/`, br/gzip negotiation, `404.html`/`500.html`, `--shards` multi-process serving, and `src/server.blood` embedding (L169 `rt_embed` 9/9). | [server](deployment.md) |
| Other adapters | partial | `adapter: "netlify"` / `"vercel"` / `"cloudflare"` write static host `_redirects`/`_headers` equal to `@astrojs/netlify` and Cloudflare and `.vercel/output/config.json` + `static/` equal to `@astrojs/vercel` for static/dynamic/rest redirects and `trailing_slash` (L150 `build_deploy` 15/15; Cloudflare `_routes.json` is not written, matching `@astrojs/cloudflare` 15 on static output). Also `standalone`/`docker`/`systemd` recipes (L151). Partial: no hosted serverless function bundles (e.g. Netlify functions or Cloudflare Workers bundles) or Deno adapter. | [deployment](deployment.md), PARITY_PLAN.md L150 |
| Container API | works | `bloodstro.rt.render_to_string` with `bloodstro.rt.container_ctx()` renders components with props, default/named slots and fallback, request, params, locals and page/endpoint HTML — compared against live `experimental_AstroContainer.renderToString` (`rt_container_astro` 7/7, L67). Blood call shape passes a render closure rather than Astro's JS `renderToString(component, options)` arguments. | PARITY_PLAN.md L67 |
| Streaming responses | partial | Page HTML streaming matches live Astro (`rt_stream` 5/5), but separate streaming endpoint responses are still undiffed (`PARITY_PLAN.md` L10 `[~]`). | PARITY_PLAN.md L10 |
| Sessions | works | `session: SessionConfig` (`enabled`, `driver` memory/file/sql, signed cookie id, `cookie_name` `"bs-session"`, `ttl_seconds`) and `ctx.session` get/set/delete/has/keys/regenerate/destroy (`rt_session` 18/18 L12 and L62; SQL session driver `db_session` 5/5 L194). | PARITY_PLAN.md L12, L62, L194 |
| Route caching (7.0) | works | `cache: CacheConfig` rules and `ctx.cache_set`/`cache_tag` produce `X-Cache` HIT/STALE/MISS with `maxAge`, `swr` and tag invalidation, disabled in dev (`rt_cache` 17/17, L63). | PARITY_PLAN.md L63 |
| Security | works | `check_origin: true` (default) refuses cross-origin HTML form POSTs with 403, max body limits answer 413, CSP config and script/style hashes (`csp`), `security_headers` + `hsts_max_age`, `allowed_domains` (L14 `rt_server` 23/23), and strict Host gate on dev and preview (`--host-check` in `cmd_preview`). Action and server-island body limits also return 413 (L205 `rt_sec_limits` 9/9 vs live Astro). | [cross-origin proof](#proofs), [security headers](configuration.md#security_headers) |
| Env / secrets | partial | `env_schema` (`Vec<bloodstro.rt.env.Field>`) validated at build and start, `env_dir`, `env_validate_secrets`, `ctx.env_str`/`env_int`/`env_num`/`env_bool` and `get_secret`, public build-time freeze vs secret runtime values, `astro:env/server` refusal in client code (`ServerOnlyModule`) and a typed public client bundle without server/secret leakage (`rt_env` 4/4 and `rt_env_client` 4/4, L16). Partial: secret-field rejection in templates is not separately diffed (L68 `[~]`), and a missing/secret env name in a `.bstro` template does not yet produce a compile-time line-mapped `.bstro` error (L83 `[~]`). | PARITY_PLAN.md L16 `[x]`, L68 and L83 `[~]` |
| Middleware | works | `src/middleware.blood` `on_request(mut ctx, next)` with `next(mut ctx)` short-circuit and response body replacement, `sequence2`..`sequence5` (`bloodstro.rt.sequence3`), locals (string and JSON) and simpler `before`/`after` hooks (`rt_middleware` 5/5 vs live Astro, L11 and L58). Also runs during prerender. | [middleware](middleware.md) |
| Actions | works | `src/actions.blood` (`namespace site.actions`) with `@derive(std.Json)` input/output structs and `ActionError` field errors serves `/_actions/<name>` over JSON and form posts with progressive-enhancement form redirects and `ctx.action_result` (`rt_actions` 17/17 L13 and L59), plus `astro:actions` client helpers `getAction`/`getActionContext`/`setActionResult` etc. (`rt_r6_actions` 13/13 L208). | PARITY_PLAN.md L13, L59, L208 |
| Logger | works | `log_level` on `Config` (`.Debug` to `.Silent`), `--verbose` and `--silent` build flags, and configurable logger levels, SGR strip and console/json/node/compose destinations (`rt_r6_logger` 12/12 vs Astro `astro/dist/logger` Node oracles, L206). | PARITY_PLAN.md L206 |

## 8. Build pipeline and performance

| Feature | State | Notes | Proof |
|---|---|---|---|
| Bundling | works | CSS pruned per page group, merged and emitted as inline `<style>` or linked `/_bs/p.<hash>.css` (shared plus group files), content-hashed `/_bs/` names (`compiler_inline` 12/12 L136, L112). Hoisted scripts bundle relative imports with shared chunks and minification (L29, L76); plain JS resolves natively and TS/framework islands use esbuild. Not Vite (`vite` passthrough N/A, L229/L232 user-approved). | [styles](styles-and-scripts.md) |
| Build speed | partial | UNMET budgets (see Open items): cold demo build median CPU 21.27 s against `<5 s` and peak RSS 945.96 MiB against `<450 MB` (L102); real warm one-page production `build` edit wall median 5.31 s against `<0.5 s` (L103). Dev-only rebuilds skip `blood build` for unchanged sources and for text-only edits from edit #1 (via `gen/strings/` files loaded once per worker), which does not meet the warm production `build` budget. Idle-machine benchmark and regenerated charts/screenshots are also not done (L51 `[ ]`). | #open-items |
| Asset handling | works | `public/` copied verbatim, `<Image>`/`<Picture>` optimization, `import_glob`/`import_glob_raw`/`import_raw`/`import_url` and `?raw`/`?url`/`?inline` imports (L77 `compiler_glob` 8/8 vs Astro). | [public copy](#proofs), PARITY_PLAN.md L77 |
| Compression | works | Server output always precompresses and negotiates `br`/`gzip`. Static `.gz` and `.br` copies for text files of 256 bytes or more are opt-in (`precompress: true`, `--precompress` or `BLOODSTRO_PRECOMPRESS=1`), off by default — a deliberate difference from a static host that must compress itself. | [static](rendering.md#static-output) |
| Sitemap | works | With `site` and `sitemap: .Some(bloodstro.rt.SitemapConfig { ... })`, the build writes `sitemap-index.xml` plus `sitemap-N.xml` automatically (`build_sitemap` 4/4, `build_r6_sitemap` 13/13 byte-equal to `@astrojs/sitemap` L91 and L165). `bloodstro.content.sitemap` is also available for custom endpoints. | [sitemap proof](#proofs) |
| RSS | works | `bloodstro.content.rss` produces compact `@astrojs/rss` XML with canonical trailing-slash item links; options `stylesheet` (XSL), `customData`, `trailingSlash`, `content` with sanitizer and `pagesGlobToRssItems` match `@astrojs/rss` byte-for-byte (`content_rss` 2/2 L99 and 4/4 L161). | [rss](content-collections.md#rss-and-sitemaps) |
| Image optimization | partial | Lossy WebP with `quality`, `layout` CSS, `formats` on `<Picture>`, EXIF orientation, AVIF encoding via `avifenc` (falls back to WebP with a stderr warning when `avifenc` is missing), `get_image` and layout and `noop` passthrough service (`content_imgsvc` 8/8, L95 `[x]`), and remote `inferSize` via `bloodstro.loaders.net/images.infer_remote_size` / `get_image` with allowlist and redirect checks (`content_infersize` 15/15 and `content_images` 10/10 vs Astro). Partial only because the `<Image inferSize>` template-prop sugar is not supported (call `get_image`/`infer_remote_size` instead). | [built-ins](built-in-components.md#image), PARITY_PLAN.md L95 |
| Fonts (7.x) | works | `pub fn fonts()` on config returning `FontFamily` values and `<Font>` component: local and downloaded providers at build time, `@font-face` rules, fallback metric overrides (TTF and WOFF2) and preload links match Astro (`content_fonts` and `content_net` google/fontsource tests, L40 and L97). | PARITY_PLAN.md L40, L97 |
| Prefetch | works | `prefetch` shorthand, `prefetch_all`/`prefetch_default_strategy` object fields, `data-bs-prefetch` and `data-astro-prefetch` strategies (L214 `compiler_r6_media_prefetch` 6/6 with `BS_VISUAL=1` Chromium runs), programmatic `prefetch()` API, opt-out and Speculation Rules prefetch (L168, browser tests 24/24). | PARITY_PLAN.md L168, L214 |
| View transitions | works | `view_transitions: true` client router plus `transition:name`, `transition:animate` and `transition:persist` directives (L26; showcase `demo_transitions` 6/6 L128) and `astro:transitions/client` exports and `astro:*` lifecycle events (`astro:transitions` L210; `data-astro-prefetch` mirrored alongside `data-bs-prefetch`). | PARITY_PLAN.md L26, L128, L210 |
| Dev toolbar | works | Dev toolbar is on by default (`dev_toolbar: true`) in `bloodstro dev`: vendored toolbar with Inspect (lists islands), Audit, Settings and integration `add_dev_toolbar_app` apps, verified in Chromium (`build_ecosystem`, L154 and L155); `dev_toolbar: false` turns it off. | PARITY_PLAN.md L154, L155 |

## 9. Images

| Feature | State | Notes | Proof |
|---|---|---|---|
| Components | partial | `<Image>` and `<Picture>` support `widths`, `densities`, `formats`, `fit`, `priority`, `sizes`, `layout` and `objectFit`/`position` (`content_r6_img` Suite A 23/23 vs Astro CSS/HTML, L218). Remote `inferSize` fetching and `getImage` shape checks pass (`content_infersize` 15/15, `content_images` 10/10, L95 `[x]`); partial only for the missing `<Image inferSize>` prop sugar and because AVIF needs `avifenc` installed to emit real AVIF (otherwise WebP fallback). | [built-ins](built-in-components.md#image), PARITY_PLAN.md L95, L218 |
| Service | works | On-demand image endpoint (default `/_image` in `ImageConfig.endpoint_route`, reserved before user routes L138; L39/L96 tests exercise configured and default endpoints) with remote `domains`/`remote_patterns` allowlist returning 403 for disallowed hosts (L96 `content_net` 12/12). Custom encoders implement the `ImageService` trait (`rt_image_service` 4/4, L170) and a `noop` passthrough service is included. | PARITY_PLAN.md L96, L138, L170 |
| Responsive images (5.10+) | works | `widths`/`densities` `srcset` and `sizes`, `layout` options with generated `generateImageStylesCSS` styles, `objectFit`/`objectPosition` defaults and breakpoint widths (`content_imgsvc` and `content_r6_img` 23/23 vs Astro, L218 and L39). | PARITY_PLAN.md L218 |
| Content collections | works | `bloodstro.content.ImageRef` field in a collection schema struct (plain relative image path in frontmatter) resolved to image metadata and checked with `bloodstro.content.resolve_image` (L34 `content_data` 8/8; demo gallery with markdown images and `get_image` L126). Blood struct field rather than Zod `z.image()` call. | [rules](content-collections.md#rules), PARITY_PLAN.md L34 |

## 10. Integrations and extensibility

| Feature | State | Notes | Proof |
|---|---|---|---|
| Integration API | works | Blood modules in `integrations/<name>.blood` (`namespace site.integrations.<name>`) listed as `integrations: ["site.integrations.<name>"]` run 12 hooks: `config_setup`, `config_done`, `routes_resolved`, `route_setup`, `server_setup`/`server_start`/`server_done`, `build_start`/`build_setup`/`build_ssr`/`build_generated`/`build_done` (`build_integrations` 13/13 L45 and 11/11 L113 vs Astro 7.5.3). `IntegrationApi` supports `inject_route`, `inject_script`, `add_middleware`, `add_client_directive`, `add_renderer`, `add_dev_toolbar_app`, `update_config`, `set_adapter` and more. Difference: hooks are named Blood functions taking `mut api: bloodstro.islands.IntegrationApi`, not JS callbacks. | [plugins](plugins.md), PARITY_PLAN.md L45, L113 |
| `astro add` | partial | `bloodstro add <feature>` applies built-in recipes and settings (`robots`, `sitemap`, `alpine`, `partytown`, `tailwind`, `prefetch`, `static`, `standalone`, `netlify`/`vercel`/`cloudflare`, `docker`, `systemd`) and installs integrations from `integrations/` (L105 `build_cli`, L117 `build_integrations`, L151 `build_deploy` idempotent add-sitemap). Partial: unlike `astro add`, it does not fetch arbitrary packages from the npm registry. | [plugins](plugins.md) |
| Container, testing | works | `blood test` runs Blood tests (frontmatter helpers, endpoints, islands with an in-memory DOM) and `bloodstro.rt.render_to_string` renders any component to an HTML string for assertions (`rt_container_astro` 7/7 L67). Uses Blood's test runner rather than Vitest. | PARITY_PLAN.md L67 |
| Editor tooling | partial | `bloodstro/editor` ships a VS Code TextMate grammar, snippets and a stdio LSP with diagnostics, document symbols and completion. Partial: not run inside real VS Code in this check, and there is no hover, go-to-definition or formatter. | `bloodstro/editor` (in this repository) |
| TypeScript | N/A | Frontmatter, schemas and config are typed Blood rather than TypeScript. TypeScript still compiles in `<script lang="ts">` and `.ts`/`.tsx` framework islands via esbuild (L76). | [scripts](styles-and-scripts.md#scripts) |

## Counts

| State | Rows |
|---|---:|
| works | 67 |
| partial | 18 |
| missing | 0 |
| N/A | 6 |
| total | 91 |

The counts are recomputed from the tables by `docs/check.sh` and checked against `bench/ASTRO_FEATURES.md`
by the last snippet on this page.

## Open items

All open checkbox rows of `PARITY_PLAN.md` at this refresh (`147` `[x]`, `10` `[~]`, `4` `[ ]`) are listed here with their line numbers. Nothing
below is claimed as done by this page.

### Unchecked rows (`[ ]`, 4 rows)

- **L50 (`PARITY_PLAN.md:50`)** — verbatim: `refresh docs/guides/parity.md from the code (verified), docs/check.sh, conformance full run`.
  The prose and proof refresh and `docs/check.sh` are the work of this branch. The remaining phrase,
  `conformance full run`, refers to a single full run over **all 148 areas** in `conformance/areas/`
  (`bash bloodstro/conformance/run.sh` / `run.py`) writing a full `RESULTS.md`, not the committed 17-area
  snapshot (449 pass) and not `docs/check.sh`. This refresh ran `docs/check.sh` only, so L50 stays `[ ]` until a single full 148-area run is
  executed. The row-refresh row **L107** is now `[x]` on the strength of the 91 refreshed rows above and
  a clean `docs/check.sh` run.
- **L51 (`PARITY_PLAN.md:51`)** — quiet-machine benchmark, regenerated charts/screenshots and push. **Not
  done**: benchmarks on a shared non-idle host are recorded in L43/L103, and `bench/RESULTS.md` is not an
  quiet-machine run refreshed here. No charts or screenshots were regenerated.
- **L102 (`PARITY_PLAN.md:102`)** — cold build `<5 s` CPU and `<450 MB` peak RSS on the demo: **UNMET**.
  3-run median CPU is **21.27 s** (budget 5 s) and peak RSS **945.96 MiB** (budget 450 MiB); seed kept. Blood
  v0.0.19's cold full-stage compile itself peaks around 935–951 MiB. See L43 below for wall-time and 1-page
  fixture numbers.
- **L103 (`PARITY_PLAN.md:103`)** — warm one-page rebuild `<0.5 s` (`perf.sh edit`): **UNMET for a real
  production `build` edit**. Demo edit wall median **5.31 s** (at lower load ~26, 2.18 s wall / 2.34 s CPU;
  unchanged `perf.sh warm` demo wall 8.99 s). The 1-page fixture edit wall median is **0.95 s** (its
  `perf.sh warm` unchanged run is 0.06 s). Dev rebuilds skip `blood` on text edits from edit #1
  (measured on a dev-only path), but that is a dev-only path and does **not** meet this warm `build` budget.

### Partial rows (`[~]`, 10 rows)

1. **L10 (`PARITY_PLAN.md:10`) streaming SSR**: page streaming works and matches live Astro (`rt_stream`
   5/5 on `/slow`, `/inlayout` and `/fast`, with `<head>` flushed first). Only separate streaming endpoint
   responses remain undiffed.
2. **L36 (`PARITY_PLAN.md:36`) Markdown plugin hooks and custom heading ids**: Blood `markdown_hooks()`
   (source/html/heading-id functions) work on page `.md` (later row L93 `[x]` proves config `markdown_hooks()`
   on `content_r6_md` pages despite this older row's text saying config-driven page `.md` hooks cannot run
   user code) and on collections (`content_hooks` 3/3). Remaining: page `.mdx` files in `src/pages` are
   compiled by the CLI without user hooks (L162 result note), and JS remark/rehype plugin arrays are not run.
3. **L43 (`PARITY_PLAN.md:43`) Cold build time and memory**: cold demo median wall 30.85 s, CPU 21.27 s, peak
   RSS 945.96 MiB on a shared host (at load ~26: wall 10.03 s, CPU 16.66 s, RSS 890.9 MiB); a 1-page minimal
   fixture still peaks at 553.06 MiB RSS (wall 3.51 s, CPU 3.09 s). Seed kept; budgets unmet.
4. **L68 (`PARITY_PLAN.md:68`) Public env in templates**: `rt_env` 4/4 and `rt_env_client` 4/4 pass (typed
   client-public bundle without secret leakage, build-time freeze vs runtime secrets, `ServerOnlyModule`
   error on client import of `astro:env/server`, build/start validation). Remaining: secret-field template
   compile rejection is not separately diffed.
5. **L72 (`PARITY_PLAN.md:72`) Duplicate `rt/src/x_*.blood` copies**: single source is proven by
   `rt/scripts/check-extras-sync.sh` (regenerates and diffs the 10 copies). The CPU/RSS reduction half is
   inapplicable — profiling measured 22.96 s / 982 MB vs 23.02 s / 967 MB with and without copies, so the
   copies intentionally stay. Internal housekeeping row; no user-facing feature gap.
6. **L83 (`PARITY_PLAN.md:83`) `ctx.generator` / `route_pattern` / `origin_pathname` and public env**:
   runtime/template access now exists (`ctx.generator()` method, `ctx.route_pattern` field,
   `ctx.origin_pathname()` method) and `compiler_ctx_fields` 8/8 passes (L83). Remaining: a compile-time line-mapped
   `.bstro` error for a missing or secret env name in templates is not implemented (needs the env field
   table in the compiler).
7. **L86 (`PARITY_PLAN.md:86`) Per-unit compile check-time report and fewer/smaller units**: unused
   `bs_attrs` helpers are no longer generated and a unit test pins the always-present part under 110 lines;
   dev strings now live in `<cacheDir>/gen/strings/<id>.txt` (`gen.blood`) and load once per worker via
   `--strings` (`bloodstro.rt.dev_strs`), so dev text edits skip `blood` from edit #1. The per-unit `blood`
   check-time report and the generated size budget (<= 120 KB total, no unit > 16 KB) remain unset.
8. **L158 (`PARITY_PLAN.md:158`) Markdoc**: `.mdoc` files load in collections via `Loader.markdoc` and render
   tags, variables, partials, `if` and annotations equal to `@markdoc/markdoc` goldens (`content_markdoc`
   13/13); tags render to configured HTML elements. Remaining: mapping Markdoc tags directly to Blood
   components via `markdoc.config` needs compile-time codegen.
9. **L159 (`PARITY_PLAN.md:159`) Loader API**: loaders are Blood functions over `mut LoaderContext` with
    `ctx.store`, digest change detection and `ctx.logger` rather than a trait object (a deliberate Blood
    simplification); `content_loader` 3/3 passes (3 entries from JSON, second unchanged build 0 updated,
    equal to Astro `file()`). Remaining: `ctx.watcher` in dev is not wired in the CLI.
10. **L213 (`PARITY_PLAN.md:213`) `astro:config/client` and `astro:config/server` virtual modules**:
    `compiler_r6_config` 4/4 passes (`site`, `base`, `trailingSlash`, `compressHTML`, `build.format`,
    `serverIslandRoutePrefix`, `ServerOnlyModule` on server import in client scripts, and unknown-export
    errors). Remaining: `i18n` and `srcDir`/`outDir`/`publicDir`/`cacheDir` exports are implemented but not
    diffed against Astro, and `image` exports default-empty fields.

## Intentional differences from Astro

- **Language and files**: components use `.bstro` with a Blood frontmatter block (`.astro` import paths are
  accepted as `.bstro` aliases); endpoints are `.blood` modules (`src/pages/api/x.blood` exporting
  `get`/`post`/... functions, not `.ts` files); middleware lives in `src/middleware.blood` and actions in
  `src/actions.blood`; config is `bloodstro.config.blood` in Blood, not `astro.config.mjs`.
- **Config shape**: one flat snake_case `Config` struct (`prefetch_all` / `prefetch_default_strategy`
  instead of `prefetch: { prefetchAll, defaultStrategy }`, `view_transitions: true` instead of mounting
  `<ClientRouter />`, `trailing_slash: .Always`, `output: .Server`) plus config module functions `markdown()`,
  `markdown_hooks()`, `image()` and `fonts()`. Astro's `vite` config and `getViteConfig` have no equivalent
  (user-approved N/A, L229/L232).
- **Context API**: `ctx` is a Blood struct of methods and fields: `ctx.param("slug")` (method), `ctx.cookie(...)`,
  `ctx.set_cookie(...)`, `ctx.generator()` **method** returning `"Bloodstro v0.1.0"`, `ctx.route_pattern`
  **field**, and `let _ = ctx.rewrite("/target")` statement binding rather than Astro's `Astro.rewrite()`
  return value. Collection schemas are `@derive(std.Json)` structs with `Ref`/`ImageRef` fields and
  `resolve_reference`/`resolve_image`, not Zod schemas in `src/content.config.ts`.
- **Markup, scripts and attributes**: interactive wrappers are `<bloodstro-island>`; `data-bs-*` attributes
  and `bs:*` router events are Bloodstro's own names and `data-astro-prefetch` and `astro:*` transition
  events are mirrored alongside them (`codegen.blood`, L210). CSS asset files are named `/_bs/p.<hash>.css`
  (or inlined `<style>` when small) rather than `/_astro/...css`.
- **Markdown processor and highlighting**: default Markdown runs a native Sätteri-compatible processor and
  a built-in lexer highlighter (`github-dark` inline colors by default, not Shiki's full TextMate grammar set).
  Non-default `markdown()` settings call out to Astro's own installed Markdown processor in node at build
  time (an external build-time tool, like esbuild or `avifenc`, not the framework language).
- **Islands and frameworks**: islands compile to Blood wasm or to esbuild-bundled framework chunks for
  React, Preact, Vue render-function components and precompiled Solid (SSR worker renders react/preact/vue).
  There is no Svelte renderer and no `.vue`/`.svelte` SFC compiler built in. `tagged_props` is for framework
  islands; props to Blood wasm islands are plain JSON.
- **Server and deployment**: server output is a standalone native binary (`dist/server`), not Node.js or
  `@astrojs/node`. `trailingSlash` redirects use 308 (Astro uses 301). Static `.gz`/`.br` files are opt-in
  (`precompress`), while server output always precompresses. Container rendering takes a Blood render
  closure (`render_to_string(mut ctx, closure)` over the component's `.render`) rather than an
  `astro/container` JS object. `bloodstro add` applies built-in recipes and local `integrations/` modules
  rather than installing arbitrary npm packages.
- **Strict Host header gate**: `bloodstro dev` and `bloodstro preview` run with `--host-check` and refuse
  disallowed `Host` headers with **403**, allowing localhost/IPs and names passed via `--allowed-hosts`
  (`"true"` allows any). Server builds also check allowed hosts according to server configuration.

## Develop mode (`bloodstro dev`)

Verified against `cli/src/main.blood`, `codegen.blood` and dev/HMR conformance checks at `e0bb417`:

- `bloodstro dev` serves on `--port` (default 4321) / `--host` and injects a small client script that listens
  on `EventSource('/_bs/dev')` over SSE to reload pages.
- Incremental rebuilds: dev string literals live in `<cacheDir>/gen/strings/<id>.txt` outside the
  `site/` package and are loaded once per worker via `--strings` (`rt/src/devstr.blood`). `gen_signature`
  excludes `strings/` and the post-build signature is recorded after `blood build`, so text-only edits
  skip `blood build` from edit #1 (4/4 vs 3/4 before) and restart the worker with a consistent in-memory
  snapshot. CSS-only edits swap stylesheets without a reload. This is **dev-only** and not the unmet
  `<0.5 s` production `build` budget.
- Browser update granularity (HMR e2e checks `build_dev_hmr`): CSS-only edits swap stylesheets without a
  full page reload; island-only edits re-mount the island; other template/script edits reload the page over
  the SSE connection. It is not Vite's full HMR graph.
- Zero-downtime server swap: `bloodstro dev` starts a new server worker generation on the shared inherited
  listening socket (with a readiness marker) and drains the old worker (`--stop-accepting` / retire file)
  instead of dropping the port during backend changes. `--force` replaces an already-running dev/preview
  server for the same project.
- Fast startup: quick dev startup is on by default (`BLOODSTRO_DEV_QUICK=0` disables it). If a rebuild fails,
  dev serves `.bloodstro/dev-error.html` via the server's `--dev-error` page while keeping the dev server
  process alive so the next edit can recover without restarting `bloodstro dev`.
- Dev toolbar and headers: the dev toolbar is on unless `dev_toolbar: false`; `server_headers` from config
  are sent by both `dev` and `preview`. Disallowed `Host` headers get 403 unless allowed with
  `--allowed-hosts`.
- Background mode: `bloodstro dev --background` (and `preview --background`) detaches and logs to
  `.bloodstro/<command>.log`, managed with `bloodstro dev stop`, `bloodstro dev status` and `bloodstro dev logs`.


## Proofs

The snippets below back the rows whose proof is not in another guide. All of them are executed by
`bash docs/check.sh` (and `check.py` verifies negative `fails=` checks actually fail and
positive `expect` checks match real build/preview output).

`public/` is copied verbatim, and unknown CLI commands are refused with `unknown command`:

```sh run in=project prints="public ok|unknown ok"
bloodstro build >/dev/null 2>&1
cmp public/robots.txt dist/robots.txt && echo public ok
for c in frobnicate definitely-not-a-command; do
  if bloodstro $c 2>/dev/null; then exit 1; fi
  bloodstro $c 2>&1 | grep -q "unknown command" || exit 1
done
echo unknown ok
```

Template features that older versions of this page listed as missing now compile and render: style objects
(kebab-cased properties), `is:raw` literal braces, dynamic `<Tag>` names, and `?:` ternaries (also checked in
[components](components.md)):

```bstro file=src/pages/syntax.bstro group=syntax
---
let c = "red"
let Tag = "h2"
let show = true
---
<p style={{ color: c, fontSize: "1px" }}>styled</p>
<div is:raw>{not an expr}</div>
<Tag>dynamic</Tag>
{show ? <b>yes</b> : <b>no</b>}
```

```expect
FILE dist/syntax/index.html
contains: <p style="color:red;font-size:1px">styled</p>
contains: <div>{not an expr}</div>
contains: <h2>dynamic</h2>
contains: <b>yes</b>
lacks: <b>no</b>
```

`transition:name` writes `data-bs-ts` and emits `view-transition-name` CSS rather than passing the directive
through as literal text:

```bstro file=src/pages/tr.bstro group=transition
---
---
<div transition:name="hero">hero</div>
```

```expect
FILE dist/tr/index.html
contains: data-bs-ts="bs-t
lacks: transition:name
```

In server output, `ctx.rewrite("/target")` serves another route at the original URL, and `ctx.generator()`
returns `"Bloodstro v0.1.0"`:

```blood file=bloodstro.config.blood group=server
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
```

```bstro file=src/pages/rw.bstro group=server
---
export prerender = false
let _ = ctx.rewrite("/target")
---
```

```bstro file=src/pages/target.bstro group=server
---
---
<h1>rewritten target</h1>
```

```bstro file=src/pages/gen.bstro group=server
---
export prerender = false
---
<p>{ctx.generator()}</p>
```

```expect
GET /rw
contains: <h1>rewritten target</h1>

GET /gen
contains: <p>Bloodstro v0.1.0</p>
```

Genuine compile-time refusals, each asserted to fail `bloodstro check` (or `build` with `server:defer`) with
the stated message. `client:*` directives on a plain element are refused:

```bstro file=src/pages/badload.bstro fails="only applies to components"
---
---
<p client:load>x</p>
```

Component spread must come first so named props override it; putting `title` before `{...p}` fails:

```bstro file=src/components/Card.bstro group=negspread
---
struct Props { title: str = "" }
let { title } = props
---
<p>{title}</p>
```

```bstro file=src/pages/negspread.bstro group=negspread fails="attributes before"
---
import Card from "../components/Card.bstro"
let p = 1
---
<Card title="T" {...p} />
```

`transition:name` requires a value:

```bstro file=src/pages/badtr.bstro fails="transition:name needs a value"
---
---
<p transition:name>x</p>
```

`server:defer` applies only to your own components, not built-ins, and cannot be combined with `client:*` in
a server build:

```bstro file=src/pages/badcode.bstro fails="applies to your own components" build
---
---
<Code code="fn main() {}" lang="rust" server:defer />
```

```bstro file=src/components/Box.bstro group=negdefer
---
struct Props { label: str = "" }
let { label } = props
---
<p>{label}</p>
```

```bstro file=src/pages/negdefer.bstro group=negdefer fails="cannot be combined"
---
import Box from "../components/Box.bstro"
---
<Box server:defer client:load label="x" />
```

`check_origin` is on by default: a cross-origin form POST to an endpoint is refused with 403, while a
same-origin form POST to the same endpoint is accepted with 201:

```sh run in=project prints="cross-origin refused|same-origin accepted"
cat > bloodstro.config.blood <<'CFG'
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
CFG
mkdir -p src/pages/api
printf 'namespace site.api.form\n\npub fn post(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(201, "accepted")\n}\n' > src/pages/api/form.blood
bloodstro build >/dev/null 2>&1
./dist/server --port 4438 --shards 1 >/dev/null 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null; wait $pid 2>/dev/null || true' EXIT
for i in $(seq 100); do curl -s -o /dev/null http://127.0.0.1:4438/ && break; sleep 0.1; done
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Origin: https://evil.example' \
  -H 'Content-Type: application/x-www-form-urlencoded' -d a=1 http://localhost:4438/api/form)
code2=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Origin: http://localhost:4438' \
  -H 'Content-Type: application/x-www-form-urlencoded' -d a=1 http://localhost:4438/api/form)
echo "cross-origin=$code same-origin=$code2"
test "$code" = 403 && echo "cross-origin refused ($code)"
test "$code2" = 201 && echo "same-origin accepted ($code2)"
```

Sitemap from an endpoint (`bloodstro.content.sitemap`), with `site` set explicitly:

```blood file=bloodstro.config.blood group=sitemap
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { site: "https://example.com" }
}
```

```blood file=src/pages/sitemap.xml.blood group=sitemap
namespace site.sitemap

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let urls: Vec<bloodstro.content.SitemapUrl> = [
        bloodstro.content.SitemapUrl { loc: "/" },
        bloodstro.content.SitemapUrl { loc: "/about" },
    ]
    let site = bloodstro.content.Site { title: "x", description: "x", url: ctx.site.clone() }
    let xml = try { bloodstro.content.sitemap(site, urls)? } catch { _ => return http.Response.text(500, "sitemap error") }
    http.Response.text(200, xml).with_content_type("application/xml")
}
```

```expect
FILE dist/sitemap.xml
contains: <loc>https://example.com/about</loc>
```

Repeated production `bloodstro build` runs succeed and report their build time (a smoke check of repeatable
builds, **not** a claim that warm `build` meets the unmet `<0.5 s` budget — see [Open items](#open-items)):

```sh run in=project prints="incremental ok"
bloodstro build >/dev/null 2>&1
out=$(bloodstro build 2>&1)
echo "$out" | grep -q "^build complete in .* ms"
echo "$out" | grep "^build complete in "
echo "incremental ok"
```

The counts table above matches the tables, and every row of `bench/ASTRO_FEATURES.md` appears here exactly once:

```sh run prints="counts ok"
page="$BLOODSTRO_HOME/../docs/guides/parity.md"
count() { grep -E '^\| [^|]+ \| '"$1"' \|' "$page" | grep -v '^| Feature' | wc -l | tr -d ' ' ; }
w=$(count works); p=$(count partial); m=$(count missing); n=$(count N/A)
echo "works=$w partial=$p missing=$m N/A=$n total=$((w+p+m+n))"
grep -q "^| works | $w |" "$page"
grep -q "^| partial | $p |" "$page"
grep -q "^| missing | $m |" "$page"
grep -q "^| N/A | $n |" "$page"
grep -q "^| total | $((w+p+m+n)) |" "$page"
feat="$BLOODSTRO_HOME/../bench/ASTRO_FEATURES.md"
awk -F'|' '/^\| /{ if ($2 ~ /Feature|---/) next; gsub(/^ +| +$/,"",$2); print $2}' "$feat" | sort > want.txt
grep -E '^\| [^|]+ \| (works|partial|missing|N/A) \|' "$page" | awk -F'|' '{gsub(/^ +| +$/,"",$2); print $2}' | sort > have.txt
diff want.txt have.txt
echo counts ok
```
