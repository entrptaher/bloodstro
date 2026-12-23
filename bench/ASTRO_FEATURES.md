# Astro 7.5.3 feature matrix for Bloodstro

Sources: the installed package (`astro-compare/node_modules/astro`, v7.5.3, exports map and `components/`), the official docs at
docs.astro.build (configuration reference, routing, content collections, markdown, MDX, framework components, server islands, endpoints,
middleware, view transitions, actions, images, fonts, prefetch, env, i18n, sessions, caching, on-demand rendering, adapter and integration
references, `@astrojs/node`), and the demo site built in `/home/ubuntu/dev/astro-compare`. Items marked **[observed]** were confirmed by
building and curling that site. Everything else comes from the docs. Where the docs and my observation disagree, the observation wins.

Priority: **P0** = needed for the demo site and for credible "Astro parity". **P1** = expected by real users, build soon after.
**P2** = later or optional. **N/A** = deliberately not matched (reason given).

Stack facts for context: Astro 7 uses Vite 8, a Rust `.astro` compiler (`@astrojs/compiler-rs`), Sätteri (Rust) as the default Markdown/MDX
processor (unified is opt-in via `@astrojs/markdown-remark`), Shiki 4 for highlighting, Zod 4 (`astro/zod`) for schemas, Sharp for images.

## 1. Project layout and CLI

| Feature | Astro behavior | How Bloodstro should match | Pri |
|---|---|---|---|
| Directory convention | `src/pages` (routes), `src/components`, `src/layouts`, `src/content` + `src/content.config.ts`, `src/middleware.ts`, `src/actions/index.ts`, `public/` (copied verbatim), `astro.config.mjs`. `srcDir`, `publicDir`, `outDir` (`./dist`), `cacheDir` (`./node_modules/.astro`) configurable. | Same layout with `.bstro`, `bloodstro.config.blood`, `src/middleware.blood`. `public/` copied verbatim to dist root. Make `outDir`/`srcDir`/`publicDir` config keys. | P0 |
| CLI | `astro dev`, `build`, `preview`, `check`, `add <integration>`, `sync`, `info`, `preferences`, `telemetry`, `create-key`, `docs`. Flags: `--root`, `--config`, `--port`, `--host`, `--open`. `astro dev --background` plus `dev stop/status/logs` (7.x). | `bloodstro new|dev|build|preview|check`. Add `--root --config --port --host`. `sync` equivalent only if a generated-types step exists. | P0 |
| Config API | `defineConfig()`; keys: `site`, `base`, `trailingSlash` (`always|never|ignore`, default `ignore`), `output` (`static|server`), `adapter`, `integrations`, `redirects`, `build.*`, `server.*`, `vite`, `markdown`, `image`, `i18n`, `env`, `session`, `cache`, `security`, `prefetch`, `devToolbar`, `logger`, `fonts`, `scopedStyleStrategy` (`where|class|attribute`, default `attribute`), `prerenderConflictBehavior` (`error|warn|ignore`, default `warn`), `compressHTML` (default true), `fetchFile` (advanced routing). Config may be a function of `{command}` for `server`. | Typed Blood struct config with the same names where they apply. Required for demo: `site, base, output, trailingSlash, redirects, build.format, build.assets, server.port/host, markdown, integrations-equivalent hooks`. | P0 |
| Build options | `build.format` (`directory` default, `file`, `preserve`), `build.client`/`build.server` dirs, `build.assets` (`_astro`), `build.assetsPrefix` (CDN), `build.serverEntry` (`entry.mjs`), `build.inlineStylesheets` (`auto` inlines CSS under Vite's `assetsInlineLimit` (4 KB default), `always`, `never`), `build.concurrency` (default 1). **[observed]** with `inlineStylesheets: 'never'` Astro emits one `/_astro/<Component>.<hash>.css` per component/page and links all of them (4 `<link>`s on the home page), and small client scripts are inlined into the HTML as `<script type="module">`. | Decide a single policy. Recommendation: one merged, fingerprinted CSS file per page (or one global), and inline tiny scripts. That beats Astro on request count. Support `build.format` and `assetsPrefix`. | P0 |
| Dev server | Vite dev server, port 4321, on-demand compile, HMR for CSS and islands, error overlay, dev toolbar (audit, inspect, settings, apps API), `server.allowedHosts`, `server.headers`, `server.open`. Prefs per user. | Rebuild on change + SSE reload (agreed target). Source-mapped error page overlay with file/line is worth doing. Dev toolbar N/A. | P0 |
| Preview | `astro preview` serves `outDir`; adapters can provide a `previewEntrypoint` (node adapter does). | `bloodstro preview` serves `dist/` or runs `dist/server`. | P0 |
| `astro check` | Type-checks `.astro` files via language server. | `bloodstro check`: compile all `.bstro` and run `blood check` on generated code, report with `.bstro` line mapping. | P0 |
| Telemetry | Anonymous telemetry, opt-out. | N/A (do not collect). | N/A |

## 2. Components and templating (`.astro` vs `.bstro`)

| Feature | Astro behavior | Match | Pri |
|---|---|---|---|
| File shape | Frontmatter fence `---` (JS/TS, runs on the server per render, or once per page at build) + HTML-like template. | Fence + Blood code (contract). | P0 |
| Expressions | `{expr}` JSX-like, auto-escaped. Arrays of nodes render. `{cond && <x/>}`, ternary, `.map()`. Fragments `<>…</>` and `<Fragment>`. | `{expr}` escaped via `http.html` escaping, map/closure to produce nodes, `<Fragment>`. Test the escaper on `& < > " '`. | P0 |
| Props | `Astro.props`, TypeScript `interface Props`; spread `{...props}`; shorthand `{name}`; default values by destructuring. | `struct Props` + `props` binding; spread of struct fields onto element attrs. | P0 |
| Slots | default `<slot/>`, named `<slot name="x"/>` + `slot="x"` on child, fallback content inside `<slot>`, `Astro.slots.has(name)`, `Astro.slots.render(name, args)`, `<Fragment slot="x">`. | Contract: default+named. Add fallback content and `slots.has`. | P0 |
| Attributes | `class:list` (clsx semantics: strings, arrays, objects, falsy dropped), `style={{obj}}` object form, boolean attrs, `data-*`, `set:html`, `set:text`, `is:raw`, `is:inline`, `is:global`, `define:vars`, `transition:*`, `client:*`, `server:defer`. Attribute values with `undefined/false/null` are omitted. | Contract lists `class:list`, `set:html`, `set:text`, `is:global`, `define:vars`. Add `is:inline` (skip bundling), `is:raw`. Omit falsy attrs. | P0 |
| `<style>` | Scoped by default. Strategy `scopedStyleStrategy`: `attribute` (`[data-astro-cid-xxxx]`, default), `class` (`.astro-xxxx`), `where` (`:where(.astro-xxxx)`, zero specificity). `:global()` selector wrapper, `is:global`, `define:vars` turns into CSS vars. Hoisted to `<head>`, bundled, minified (Lightning CSS), dedup per page. Preprocessors: Sass/Less/Stylus if installed. **[observed]** the scope attribute `data-astro-cid-<hash>` is added to every element of the component. | Scoped by default, hash from source so builds are stable. Support `:global()` and `is:global`. Lightning-CSS-class minification is a stretch (P1). Provide the `where` strategy to keep specificity flat (P2). | P0 |
| `<script>` | Processed by default: bundled, TS allowed, deduped, hoisted, emitted as `type="module"` (deferred). Inline small ones. `is:inline` leaves it as-is. No access to frontmatter vars except via `define:vars` (which makes it inline) or `data-*`. **[observed]** custom elements defined in a `<script>` work as the lightweight island pattern. | Same: dedup per page, hash, module + defer. | P0 |
| Components | `.astro` import, PascalCase tags, dynamic tag `const Tag = 'h1'` / `<Tag>`, `<Component {...props}/>`. Components are server-rendered only (no client state). | Same. | P0 |
| Layouts | Plain components with `<slot/>`; markdown `layout` frontmatter prop (legacy for file pages). | Plain components. | P0 |
| `Astro` global in components | `Astro.props, params, url (URL), site, request, cookies, locals, redirect(), rewrite(), response (status, statusText, headers), slots, generator, clientAddress, currentLocale, preferredLocale(s), routePattern, originPathname, session, cache, isPrerendered, self`. **[observed]** `Astro.response.status = 404` in `404.astro` and `Astro.rewrite('/404')` both gave a real 404 in SSR. | Expose a `ctx` with equivalents: params, url, site, request, locals, cookies, redirect, rewrite, response status/headers. | P0 |
| Built-in components | `<Code lang theme wrap inline>` (Shiki), `<Image>`, `<Picture>`, `<Font>`, `<ClientRouter>` (view transitions), `<Debug>`. | `<Code>` at least (P1); image: section 9. | P1 |
| Streaming | On-demand pages stream HTML (head flushes before slow awaits). Disable with `experimentalDisableStreaming` (node). | Chunked response from `HtmlBuf` flushing at slot boundaries. Optional. | P2 |
| HTML minification | `compressHTML` (default true) collapses whitespace in output. **[observed]** the home page is 5.57 KB raw in SSR. | Whitespace collapse outside `<pre>/<textarea>`. Cheap win for weight. | P1 |
| TS / JSX | Frontmatter TS; `.jsx/.tsx` allowed only via framework integrations. | N/A (Blood is typed). | N/A |

## 3. Routing

| Feature | Astro behavior | Match | Pri |
|---|---|---|---|
| File-based | `src/pages/**` .astro, .md, .mdx, .html, endpoints (`.ts/.js`). `index` collapses. Files/dirs prefixed `_` are ignored. | Same with `.bstro|.md|.mdx|.blood`. Ignore `_` prefix. | P0 |
| Dynamic | `[param]`, `[...rest]` (rest may be `undefined` to match the parent). Multiple params per path and per segment (`[lang]-[version]`). Params are not decoded in `getStaticPaths`. No optional `[[x]]`: use rest. | `[x]`, `[...x]`. Contract explicitly excludes `[[opt]]`. | P0 |
| `getStaticPaths()` | Required for dynamic routes in static mode; returns `[{params, props}]`; receives `{paginate, ...}`; runs once per build; `props` passed via `Astro.props`. Must not be used on on-demand routes (ignored). **[observed]** a route that defines it still works in SSR with `params` only; props are absent there. | Same. In static builds enumerate and render each; keep `props` (avoids re-querying). | P0 |
| `paginate()` | `paginate(items, {pageSize (default 10), params})` yields `page` prop `{data, start, end, total, currentPage, size, lastPage, url:{current, prev, next, first, last}}`. File `[page].astro` gives `/x/1,/x/2`; with `[...page].astro` page 1 is `/x`. Nested pagination by returning one paginate() per group. | Provide `paginate`. Note the demo needs `/blog` + `/blog/page/2`; Astro's `[...page]` gives `/blog/2`, so the Astro twin uses two explicit files. | P0 |
| Priority rules | Reserved routes > more segments > static > named param > rest > prerendered > on-demand > endpoints > pages > files > redirects; ties alphabetical by locale. | Implement exactly this ordering in the router and test it (docs list the `posts/create` example). | P0 |
| Reserved internal routes | `/_astro/*` (assets), `/_server-islands/*`, `/_actions/*`, `/_image` (dev + SSR). | Reserve `/_bs/*`. | P0 |
| `base` | URL prefix for everything; `import.meta.env.BASE_URL`; you must prefix links yourself. | Support `base`, expose `ctx.base`. | P0 |
| `trailingSlash` | `ignore` default (serves both in dev, file format decides output), `always`, `never`. Redirects non-canonical in SSR. | Same three; redirect in server. Demo uses `never`. | P0 |
| Redirects | Config `redirects: {from: to | {status,destination}}`, default 301, dynamic params must exist in destination (**[observed]** destination must match an existing route pattern, `/blog/[...slug]` was rejected until a `[slug]` route existed, so I used `/posts/[slug]` to `/blog/[slug]`). Static build emits meta-refresh HTML (**[observed]** returns 200, not 301); SSR returns 301 with `Location` (**[observed]**). External `http(s)` destinations allowed. `Astro.redirect()` with status (default 302) at page level only. | Config redirects: real 301 in server mode, meta-refresh page (plus optional `_redirects`-style file) in static. Allow rest params in redirects (Astro does not): better. | P0 |
| Rewrites | `Astro.rewrite(path|URL|Request)` / `ctx.rewrite` serves another route's content under the original URL; re-runs middleware; 404 if absent. | Implement `rewrite` in ctx. Used for 404 handling. | P1 |
| 404 / 500 pages | `src/pages/404.astro` (and `500.astro`). Static: emits `404.html`. SSR: served for unmatched. **[observed]** `/404` itself returns status 404 in SSR. | Same. Add `500` with error capture. | P0 |
| Endpoints | `.ts/.js` files export `GET/POST/PUT/PATCH/DELETE/ALL`, receive APIContext, return a `Response`. Static mode: only `GET`, rendered at build to the file named by the route (`/api/posts.json.ts` becomes `api/posts.json`). `getStaticPaths` for dynamic static endpoints. `export const prerender`. | Contract: endpoints returning any Response. Add method exports and build-time evaluation for static. | P0 |
| Prerender toggle | `export const prerender = true|false` per page/endpoint (must be statically analyzable). `output: 'server'` defaults to on-demand with opt-in prerender. Since Astro 5 there is no `hybrid`: `static` mode + adapter + `prerender = false` is the hybrid. | Same flag. | P0 |
| i18n routing | `i18n: {defaultLocale, locales (strings or {path, codes}), fallback, routing: {prefixDefaultLocale, redirectToDefaultLocale, fallbackType: redirect|rewrite}|'manual', domains}`. Helpers in `astro:i18n`: `getRelativeLocaleUrl`, `getAbsoluteLocaleUrl(+List)`, `getPathByLocale`, `getLocaleByPath`, `redirectToDefaultLocale`, `redirectToFallback`, `notFound`, `middleware`, `requestHasLocale`. `Astro.currentLocale`, `preferredLocale(s)` (Accept-Language). | Folder-per-locale routing, helper functions, `currentLocale`, fallback rewrite. Not needed for the demo. | P2 |
| Advanced routing (7.0) | Optional `src/fetch.ts` default-exporting `{fetch(request)}`; compose `astro()` or individual handlers (`actions, middleware, pages, i18n, cache, redirects, trailingSlash, sessions`) from `astro/fetch` or Hono wrappers from `astro/hono`. Replaces the default pipeline order: trailing slash, redirects, sessions, actions, middleware, pages, i18n, cache. | Mirror the ordering in `rt` internally and document it. A user-replaceable top-level `fetch` handler is natural in Blood (`Handler` fn). | P2 |

## 4. Content

| Feature | Astro behavior | Match | Pri |
|---|---|---|---|
| Collections config | `src/content.config.ts`: `defineCollection({loader, schema})`; `collections` export. Schema with Zod (`astro/zod`), `reference('other')`, `image()` helper. | `@derive(std.Json)` struct as schema, validated at build with file:line errors. Reference by id. | P0 |
| Loaders | `glob({pattern, base, generateId})` (md, mdx, json, yaml, toml), `file(path, {parser})`, custom loader objects (`load({store, parseData, renderMarkdown, generateDigest, watcher, logger, meta})`), inline loaders (async fn). Entry id derived from path minus extension (slugified) unless `generateId`/frontmatter `slug`. **[observed]** ids = filename without extension (`why-static-first`). | Glob loader for md/mdx/json/yaml. Custom loader = Blood fn returning `Vec<Entry>`. | P0 |
| Query API | `getCollection(name, filter?)`, `getEntry(name,id)` / `getEntry(ref)`, `getEntries([...])`, `render(entry)` → `{Content, headings, remarkPluginFrontmatter}`. Entry `{id, data, body, filePath, digest, rendered, collection, assetImports}`. **[observed]** `entry.body` is raw Markdown (used for reading time). | Contract: `collection(name)`, `Entry`. Add `get_entry`, `render` returning headings + body html. | P0 |
| Live collections | `src/live.config.ts`, `defineLiveCollection`, `getLiveCollection`, `getLiveEntry`, request-time data from APIs, cache hints. | N/A for first parity pass (P2); map to endpoint-style loaders at request time. | P2 |
| Content layer cache | Data store persisted at `.astro/data-store.json` (and `node_modules/.astro`), digest-based so unchanged entries are skipped on rebuild; sync on dev file changes. | Persist parsed entries + digest keyed by mtime/hash so incremental rebuild skips unchanged posts. This is a place to beat Astro (**[observed]** editing one post rebuilds in 2.28 s static / 2.04 s SSR versus 2.03 s / 1.95 s with no change). | P0 |
| Type generation | `.astro/content.d.ts`, `astro sync`. | Types come from Blood structs. N/A | N/A |
| Draft / dates / sorting | User code (`filter`, `.sort`). | Provide the same via Blood iterators. | P0 |

## 5. Markdown and MDX

| Feature | Astro behavior | Match | Pri |
|---|---|---|---|
| Processor | 7.x default Sätteri (Rust); `unified` opt-in. Option `markdown.processor` and per-type override for MDX. Built-ins in both: GFM (tables, task lists, strikethrough, autolinks), smart punctuation (`smartypants` default true), heading ids (github-slugger style; duplicates get `-1`), `getHeadings()`. | `pkg/md` GFM + heading slugs with dedupe suffix + smartypants optional. Test slug parity (`Writing a callout` → `writing-a-callout`). | P0 |
| Frontmatter | YAML; exposed as `data` in collections or `frontmatter` for page files; `.md` pages may set `layout`. | `pkg/yaml`. | P0 |
| Syntax highlighting | Shiki (default theme `github-dark`) at build time, emits `<pre class="astro-code github-dark" style="background-color:...;color:..." tabindex="0"><code>` with inline colors per span; `markdown.shikiConfig` (themes light/dark, `langs`, `wrap`, transformers); Prism option; `excludeLangs`. **[observed]** present in the built posts. | `pkg/syntax` at build time, inline-color or class output, same `<pre>` shape, `tabindex=0`. Languages needed by content: ts, js, rust, bash, css, html, xml, jsx. | P0 |
| Remark/rehype plugins | Unified plugins array; Sätteri has its own `hastPlugins`. | Out of scope. Provide a Blood trait hook for AST transforms (P2). | P2 |
| MDX | `@astrojs/mdx` integration. Import components, `export const`, expressions, JSX. Components render server-side, hydrated with `client:*` when given. `<Content components={{h1: Custom}}/>` overrides elements. Frontmatter vars, `optimize` option. Shares markdown config. **[observed]** `<Callout>` imported via relative path worked; nested Markdown inside the tag is parsed. | `content.mdx_to_bstro` (contract). Needs: imports, exported consts, `{expr}` with map, nested markdown inside component tags, element override map (P1). | P0 |
| Reading time / TOC | Not built in: `remarkPluginFrontmatter` plugin or user code. TOC from `headings` (`{depth, slug, text}`). | `Entry.headings` (contract) and a `reading_time` helper. | P0 |
| Images in Markdown | `![](./img.png)` relative paths get processed by the asset pipeline (hashed, optimized). | See section 9. | P1 |

## 6. Islands and client directives

| Feature | Astro behavior | Match | Pri |
|---|---|---|---|
| Island markup | Hydrated components render to `<astro-island component-url component-export renderer-url before-hydration-url props='{...serialized}' client="load|idle|visible|media|only" opts ssr>` (attribute names read by `@astrojs/runtime/dist/internal/server/astro-island.js`: `component-url, component-export, renderer-url, before-hydration-url, props, opts, client, await-children`) wrapping SSR HTML. The island custom element (inlined once per page that has an island; size not measured) reads attrs and calls the framework renderer's `hydrate`. Props are serialized with a typed envelope supporting Date, Map, Set, BigInt, URL, RegExp, typed arrays; functions not allowed. | `<bloodstro-island>` (contract) with component URL (wasm or JS), props JSON, directive, ssr html. Loader is inlined once. Typed envelope: only if props need more than JSON (P2). | P0 |
| Directives | `client:load` (immediately), `client:idle` (`requestIdleCallback` with optional `timeout`; falls back to `setTimeout(cb, timeout || 200)`, verified in `@astrojs/runtime/.../client/idle.js`), `client:visible` (`IntersectionObserver`, option `rootMargin`), `client:media="(query)"` (matchMedia, hydrate when true), `client:only="framework"` (no SSR, fallback in `slot`). Custom directives via integration `addClientDirective`. Slots passed to islands are rendered as static `<astro-slot>` children. | All five (contract). `client:only` needs fallback slot. Directive timeout options (P1). | P0 |
| Framework renderers | Official: React, Preact, Solid, Svelte, Vue, Alpine, Lit(community). Each ships a server renderer + client hydrate entry. | Blood islands compile to wasm32 + JS loader; one "renderer" (wasm ABI). Frameworks N/A. | P0 |
| Plain JS pattern | Custom elements in a `<script>` (no integration) work. **[observed]** The demo's Counter, ThemeToggle, Search are ~0.3 to 0.9 KB each inline, no framework. | Not a Blood concern, but the twin site uses it. | N/A |
| Shared state | `nanostores` recommended since islands have no shared parent. | Document: use events or localStorage. | P2 |
| Server islands | `server:defer` on a component: page ships a `<script>` + `<server-island>` placeholder (with fallback slot), fetches `/_server-islands/<Name>` (GET, or POST when props are large) with encrypted props (key from `astro create-key`, `ASTRO_KEY`), HTML streamed in later. Works on prerendered pages so a static page can have dynamic regions. Cacheable per island. Needs adapter. | Same idea fits Blood's server: deferred component route `/_bs/island/<name>` returning HTML. | P2 |
| Hydration order / `before-hydration` | Renderer-specific pre-hydrate scripts. | N/A | N/A |

## 7. Rendering modes, adapters, deploy

| Feature | Astro behavior | Match | Pri |
|---|---|---|---|
| `output: 'static'` | Default. Every route prerendered to `dist/`. Adapter optional (for `prerender=false` routes). | `dist/` static tree, pre-compressed `.br/.gz`. | P0 |
| `output: 'server'` | All routes on demand unless `prerender = true`. Needs an adapter. | Single native binary `dist/server` + `dist/client` statics (contract). | P0 |
| `@astrojs/node` | `mode: 'standalone'` (server starts on import; env `HOST`, `PORT`, default `localhost:4321` style via `server.host/port`; serves `dist/client` through the `send` library: `Cache-Control: public, max-age=31536000, immutable` for `/_astro/*` and `max-age=0` for everything else (verified in `@astrojs/node/dist/serve-static.js`), ETag/Last-Modified from `send`, falls through to the SSR handler on file-not-found) or `'middleware'` (export `handler` for Express/Fastify). Options: `staticHeaders`, `bodySizeLimit` (default 1 GB), `experimentalDisableStreaming`. Output is `dist/server/entry.mjs` + `dist/client/` and **needs `node_modules` at runtime** (**[observed]** `dist-ssr` is 0.9 MB but dist-ssr + node_modules is 127.2 MB). **[observed]** the standalone server sent no `Content-Encoding` and no `Cache-Control` on HTML, and does not compress responses. | Single static binary is a real advantage. Match: env `HOST`/`PORT`, immutable caching of fingerprinted assets, ETag, 404 fallback, `middleware` mode analog (embedding `handler` in another Blood server). Add compression (br/gz, precompressed lookup) since Astro does not. | P0 |
| Other adapters | Vercel, Netlify, Cloudflare (Workers), Deno, plus community. Adapter API: `entrypointResolution`, `serverEntrypoint`, `previewEntrypoint`, `supportedAstroFeatures`, `adapterFeatures` (`buildOutput`, `staticHeaders`, `middlewareMode`). | N/A. Provide a `--target` for `dist/server` only; Docker recipe in docs. | N/A |
| Container API | `astro/container` renders components to strings for tests. | A `render_to_string(component, props)` in `rt` for unit tests. | P1 |
| Streaming responses | Yes (see 2). | optional | P2 |
| Sessions | `session: {driver (fs, redis, ...), cookie, ttl}`; `Astro.session.get/set/destroy/regenerate`; usable in actions, middleware, endpoints. | Cookie-session module in `rt` with a trait for storage. | P2 |
| Route caching (7.0) | `cache: {provider: memoryCache()|adapter}`, `routeRules: {'/api/[...path]': {swr, maxAge, tags}}`, `Astro.cache.set/…/invalidate({tags|path})`, disabled in dev. | In-memory response cache with `maxAge`, `swr`, tags, invalidate. A fast native cache is a headline Blood feature (P1). | P1 |
| Security | `security.checkOrigin` (default true): rejects cross-origin form POSTs (`Content-Type` form types) with 403; `allowedDomains` for host header; CSP (`security.csp`, hashes of inline scripts/styles, `strictDynamic`); body-size limits. | Same-origin check default-on for non-GET form posts. CSP hash generation is P2. | P1 |
| Env / secrets | `astro:env/client`, `astro:env/server`; `env.schema` with `envField.string|number|boolean|enum({context: client|server, access: public|secret, optional, default})`; validated at build/start; secrets not usable client side; `getSecret()` for adapter runtime. `import.meta.env.*` (`PUBLIC_` prefix exposed to client) and `.env*` files via Vite. | Typed `env` module: schema struct, validation at startup, `.env`/`.env.local`/`.env.production` loading. | P1 |
| Middleware | `src/middleware.ts` exports `onRequest(context, next)`; `defineMiddleware`; `sequence(a,b)`; `context.locals` (typed `App.Locals`), `context.cookies`, `rewrite`, `redirect`, `url`, `request`, `params`, `clientAddress`, `isPrerendered`. Can return a `Response` or modify `next()`'s response. Runs for pages, endpoints, and (once at build) prerendered pages; also on 404/500. `mode: 'classic'|'edge'` via adapter. **[observed]** `X-Request-Id` and `X-Powered-By` set via `response.headers.set` worked in SSR; in static output the headers only exist at build time (a static host will never send them). | `onRequest(ctx, next)`, `sequence`, `locals` as a typed map. Demo requires header injection. | P0 |
| Actions | `src/actions/index.ts` exporting `server = {name: defineAction({accept: 'json'|'form', input: zod, handler})}`; called as `actions.name(input)` from client script/pages/endpoints, or via `<form method="POST" action={actions.name}>`; returns `{data, error}`; `ActionError(code)`; `isInputError`, `isActionError`; `getActionContext()` in middleware; endpoint `/_actions/<name>`; 1 MB body limit (`security.actionBodySizeLimit`); result persisted in session on form redirects. | Typed RPC `/_actions/*` with input validation. P2: not in the demo spec. | P2 |
| Logger | `logger` config (7.x) with `astro/logger/{console,json,node,compose}`. | Structured logger with levels. | P1 |

## 8. Build pipeline and performance

| Feature | Astro behavior | Match | Pri |
|---|---|---|---|
| Bundling | Vite 8 (Rolldown-based) for client assets and SSR bundle; code split per route; content-hashed names `/_astro/<name>.<hash>.<ext>`; shared chunks; minification (esbuild/Lightning CSS); `vite` config passthrough. | Own asset pipeline: hash by content, one file per page or shared, minify CSS and JS (P1 for JS minify). | P0 |
| Build speed | **[observed, results/*.json]** 30 pages (14 posts): cold build 2.89 s (static) / 2.61 s (SSR) mean of 10, peak RSS 450 / 485 MB; no-change rebuild 2.03 / 1.95 s; one-post-edit rebuild 2.28 / 2.04 s. Warm is only about 0.7 s faster than cold and an edit costs as much as a no-change build, so there is no per-page incremental skipping. `build.concurrency` default 1 (pages rendered serially unless raised). | Target: cold < 1 s for this site, one-post edit < 150 ms via content digest cache + dependency graph. This is where Blood's native compile should win clearly. | P0 |
| Asset handling | `public/` verbatim; `src/assets` imports processed (hash, optimize); `import.meta.glob`; `?url|?raw|?inline` suffixes; `assetsPrefix` for CDN. | Hash + copy for imported assets; `public/` verbatim. | P0 |
| Compression | No built-in precompression. Hosting handles it. | Emit `.br` and `.gz` next to assets and HTML (contract). Beat Astro by default. | P0 |
| Sitemap | `@astrojs/sitemap` integration: generates `sitemap-index.xml` + `sitemap-0.xml` (not `/sitemap.xml`), needs `site`; `filter`, `i18n`, `changefreq`, `priority`, `lastmod`. The Astro twin uses a hand-written `src/pages/sitemap.xml.ts` endpoint to meet the contract URL. | Built-in `sitemap.xml` generator from routes + collection `lastmod`; also support splitting at 50k URLs. | P0 |
| RSS | `@astrojs/rss`: `rss({title, description, site, items:[{title, pubDate, description, link, content, categories, author}], customData, stylesheet, trailingSlash})`, returns a `Response`; requires `site`. | `content.rss(...)` in `bloodstro.content`. RFC-822 dates, absolute URLs, XML escaping, `<atom:link rel=self>`. | P0 |
| Image optimization | See next section. | | P1 |
| Fonts (7.x) | `fonts: [{provider: fontProviders.google()|fontsource()|local(), name, cssVariable, weights, styles, subsets, formats, display, fallbacks, optimizedFallbacks}]`, `<Font cssVariable preload />`, downloaded at build, hashed, preload links, metric-adjusted fallback faces. | Local font provider + preload tag (P2). | P2 |
| Prefetch | `prefetch: true | {prefetchAll, defaultStrategy: 'tap'|'hover'|'viewport'|'load'}`; per-link `data-astro-prefetch="hover|tap|viewport|load|false"`; programmatic `prefetch(url, {eagerness: 'immediate'|'eager'|'moderate'|'conservative', ignoreSlowConnection})` from `astro:prefetch`; `<link rel=prefetch>` or `fetch` fallback; skips Save-Data/2g by default; works with `<ClientRouter>`. | ~1 KB loader with hover/viewport/tap; `rel=prefetch`. | P1 |
| View transitions | `<ClientRouter />` (SPA-style client router with fetch+swap, native View Transitions API when present, fallback `animate|swap|none`). Directives `transition:name`, `transition:animate` (`fade`, `slide`, `initial`, `none`, custom), `transition:persist` (+ `persist-props`). Lifecycle events: `astro:before-preparation`, `astro:after-preparation`, `astro:before-swap`, `astro:after-swap`, `astro:page-load`, and `data-astro-reload`, `data-astro-history`. The router source is 30 KB unminified (`astro/dist/transitions/router.js`); bundled size not measured here. Also CSS-only native cross-document transitions via `@view-transition { navigation: auto }`. | Cheapest high-value route: emit `@view-transition { navigation: auto }` (zero JS; cross-document view transitions are Chromium-only at the time of writing, per MDN). Full client router with persist (P2). | P1 |
| Dev toolbar | Audit, inspect islands, settings, app API. | N/A | N/A |

## 9. Images

| Feature | Astro behavior | Match | Pri |
|---|---|---|---|
| Components | `<Image src alt width height format quality densities sizes loading decoding priority inferSize layout fit position background>`, `<Picture formats=[avif,webp] fallbackFormat>`, `getImage({src,...})`, SVG imports as components. | Build-time resize/convert is heavy; decide scope: P1 = copy+hash+`width/height` attrs from file header; P2 = resize + webp/avif. | P1 |
| Service | Sharp by default; `noop` passthrough service; custom service API; endpoint `/_image` (dev + SSR, remote with `image.domains/remotePatterns`); `limitInputPixels`; SVG rasterize off by default. | Native decode/encode needs C libs; Blood FFI possible. | P2 |
| Responsive images (5.10+) | `image.layout` `constrained|fixed|full-width|none`, `breakpoints`, auto `srcset/sizes`, CSS `object-fit`. | Later. | P2 |
| Content collections | `image()` in schema validates local image paths relative to the file. | Later. | P2 |

## 10. Integrations and extensibility

| Feature | Astro behavior | Match | Pri |
|---|---|---|---|
| Integration API | `astro.config` `integrations: [fn()]` returning `{name, hooks}`. Hooks: `astro:config:setup` (updateConfig, addRenderer, addClientDirective, addMiddleware, injectRoute, injectScript, addWatchFile, addDevToolbarApp), `astro:route:setup`, `astro:routes:resolved`, `astro:config:done`, `astro:server:setup/start/done`, `astro:build:start/setup/ssr/generated/done`, custom hooks. | Blood has no dynamic loading, so extensions = compile-time packages: a trait with the same hook points (`config_setup`, `routes_resolved`, `build_done`, `inject_route`). Needed in practice for sitemap/rss/mdx to be "integrations". | P1 |
| `astro add` | Installs and wires integrations. | `bloodstro add` writing a dep into `package.blood`. | P2 |
| Container, testing | Vitest via `getViteConfig`, `astro/container`. | `blood test` + `render_to_string`. | P1 |
| Editor tooling | Language server (`@astrojs/language-server`), VS Code extension, Prettier plugin, TS plugin. | tree-sitter grammar for `.bstro` (the repo has `sync-tree-sitter.yml`). | P2 |
| TypeScript | Three base tsconfigs (`base|strict|strictest`). | N/A | N/A |

## 11. Minimum observable HTML/HTTP contract (what the benchmark and the demo compare)

Facts **[observed]** from the Astro twin, useful as a checklist for HTML equivalence:

* `<!doctype html><html lang="en">`, `<head>` with charset, viewport, title, description, canonical, OG tags, RSS alternate link, icon.
* Scoped CSS: every element in a component carries `data-astro-cid-<8 chars>`.
* Posts: Shiki `<pre class="astro-code github-dark" ...>`; headings get `id` slugs; TOC built from `h2/h3`.
* SSR responses: `content-type: text/html`, no `content-encoding`, no `cache-control` on HTML, plus middleware headers.
* Redirect `/posts/:slug`: SSR 301 + `Location`; static meta-refresh page with status 200.
* `/404` and unknown paths: 404 with the 404 page body in SSR; static host decides (nginx used here maps to `/404.html`).
* Assets under `/_astro/` (fingerprinted, 8-char hash) with 5 to 8 separate CSS files per build.

## 12. Parity gaps ranked for the Bloodstro team

1. **Router + prerender + dynamic params**, `getStaticPaths`, `paginate`, redirects, 404, endpoints, middleware (section 3, 7). Without these there is no site.
2. **Content pipeline**: glob loader, frontmatter schema validation, markdown→HTML with slugged headings, Shiki-style highlighting, MDX with imported components, `render()`→headings, RSS, sitemap (sections 4, 5, 8).
3. **`.bstro` compiler**: escaping, slots (named + fallback), `class:list`, scoped CSS with stable hash, hoisted+deduped styles and scripts (section 2).
4. **Islands**: `<bloodstro-island>` + loader with load/idle/visible/media/only, props JSON, SSR HTML inside (section 6).
5. **Fingerprinted assets + precompression + immutable cache headers + ETag** (sections 7, 8). Astro lacks precompression, so this is a place to win.
6. **Incremental build via content digest cache** (sections 4, 8): Astro does not skip unchanged pages (**[observed]**), a clear win if done.
7. **Dev loop**: fast rebuild + live reload; error overlay with source locations (section 1).
8. Next tier: prefetch, view transitions (CSS `@view-transition` first), env schema, route cache with swr/tags, sessions, security (`checkOrigin`), image pipeline, actions, i18n, server islands, integration hooks.
