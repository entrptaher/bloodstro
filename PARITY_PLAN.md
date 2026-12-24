# Parity round 2: every `partial`/`missing` row in bloodstro/docs/guides/parity.md and bench/ASTRO_FEATURES.md

Rules: RESUME.md applies. Each item = implementation + test that fails before and passes after + a conformance check in
bloodstro/conformance (add it in your own area file under `bloodstro/conformance/areas/<owner>_*.py`; the runner picks up all area files)
+ tick here with the commit hash. If Blood cannot express it, mark `[~]` with the reason and add it to GAPS.md.
"Astro behavior" = docs.astro.build for v7.5.3 and the installed package at astro-compare/node_modules/astro; diff real Astro output where cheap.
First re-verify each row: some were fixed in round 1 (spread, dynamic tags, rewrite, build.format, 500, getStaticPaths props); tick those with the proof.

## runtime (owner: rt-agent; files: bloodstro/rt/**, bloodstro/extras/** (wiring into rt), conformance/areas/rt_*.py)
- [~] streaming SSR: flush head before slow work; chunked responses; streaming endpoint responses (Blood http buffers the whole response until the handler returns; see GAPS.md)
- [ ] middleware `next()`, `sequence()`, response body replacement, typed `locals` (rt done in c9a52cf, rt_middleware 5/5 with rt/patches/02-gen-on-request.py; waiting for compiler-agent to apply it)
- [x] (cf6f430; rt_session 18/18) sessions (`ctx.session` get/set/delete/regenerate/destroy; memory + file driver; signed cookie id)
- [ ] actions (`/_actions/*`, typed input via @derive(std.Json), form + JSON, errors, `ctx.call_action`) incl. progressive-enhancement form posts (rt done in 2e51875, rt_actions 17/17 with rt/patches/03-gen-actions.py; waiting for compiler-agent to apply 02+03)
- [x] (11122c6; rt_server 23/23) security: `checkOrigin` for cross-origin form POSTs (default on, like Astro), max body size option, CSP wiring from extras
- [x] (158cb28; rt_i18n 35/35 vs live Astro) i18n routing wired (config locales/defaultLocale/prefixDefaultLocale/fallback, `ctx.current_locale`, `ctx.preferred_locale(s)`, locale URL helpers, fallback rewrite)
- [x] (a3cf28e; rt_env 4/4 vs Astro, one gap in GAPS.md) typed env wired (`env` schema in config, server/client/public/secret, validation at build and start, `ctx.env`)
- [x] (11122c6; rt_server 23/23) logger (levels, `--verbose`/`--silent`, request log line in dev)
- [x] (81e427a; rt_cache 17/17 vs live Astro) route caching (Astro 7 `cache` / response cache headers helper, in-memory cache for on-demand routes with TTL + revalidate)
- [x] (11122c6; rt_server 23/23) `HOST`/`PORT` env vars for the server binary; `Astro.clientAddress` equivalent; `ctx.cookies` set/delete with options
- [x] (6f45fdc) paginate shape: `data`, `start`, `end`, `total`, `current_page`, `size`, `last_page`, `url.{current,prev,next,first,last}`; Astro-like URL pattern option
- [x] (331e736; rt_server_islands 7/7, compiler_serverisland) server islands runtime (`/_server-islands/*` endpoint rendering a component with encrypted props)

## compiler (owner: compiler-agent; files: bloodstro/cli/src/{parse,codegen,gen,css,front,ast}.blood + unit tests, conformance/areas/compiler_*.py)
- [x] ternary `?:` and other expression forms Astro templates allow (Blood `if` expression already works; add `a ? b : c` sugar) (f894f7b)
- [~] `slots.render(name, args)` and slots with function children (d4fc072; matches Astro for args used as values; args cannot drive expressions because Blood cannot store closures, see GAPS.md)
- [x] `transition:name`, `transition:animate`, `transition:persist` directives wired to extras router (741d03f)
- [x] client directive options: `client:visible={{rootMargin}}`, `client:idle={{timeout}}`, `client:only` fallback slot, custom client directives via config (741d03f)
- [x] `server:defer` server islands codegen (fallback slot, props encryption) with rt-agent's endpoint (fc00b8f; fallback slot, sealed flat-JSON props, `render_server_island` endpoint, static output rejected; conformance compiler_serverisland 5/5 needs BLOODSTRO_KEY set until rt-agent fixes the multi-worker key race, see REQUESTS.md)
- [x] script bundling: resolve relative `import` in hoisted scripts, bundle + minify per page, code-split shared chunks (shell out to esbuild only if a pure-Blood path is impractical; record the decision), TypeScript in `<script lang="ts">` via the same path (pure-Blood JS lexer/rewriter/minifier + registry bundler with shared chunks, ?raw/?url/css/json imports: cli/src/jsbundle.blood, jslex.blood; decision: only `lang="ts"` shells out to esbuild (ESBUILD env or PATH), a TS type stripper is impractical in Blood; known limit: top-level await in a script that also has local imports) (ffc1e78)
- [x] full route priority rules (segment count, prerendered before on-demand, endpoints before pages) with tests (15f03bc)
- [x] `import.meta.glob`-style helper and `?raw`/`?url` asset imports equivalents in frontmatter (cb2f444; build-time `import_glob`/`import_glob_raw`/`import_raw`/`import_url` and `import x from "f?raw|?url"` in frontmatter, cli/src/assetimport.blood; eager only, files under src/)

## content (owner: content-agent; files: bloodstro/content/**, bloodstro/extras/src/{img,code}*.blood, conformance/areas/content_*.py)
- [x] data collections: JSON, YAML, TOML loaders, `file()` loader (one file, many entries), custom loader functions, `reference()` between collections, `image()` schema helper (2ad067f; proof: ONLY=content_data conformance 8/8)
- [x] images in Markdown `![](./x.png)` optimized through extras img (width/height, srcset, lazy) (d4de82d; proof: ONLY=content_images 4/4; needs one-line gen.blood patch, see REQUESTS)
- [~] markdown plugin hooks (remark/rehype equivalent: Blood functions over the md AST/HTML, configured in config), heading ids customizable (81e5772; hooks + heading ids done for pages-in-code and collections, ONLY=content_hooks 1/1; config-driven hooks for page .md files cannot run user code in the CLI, see GAPS.md)
- [x] syntax highlighting: more languages (at least js, ts, jsx, tsx, json, bash, sh, rust, go, python, css, html, yaml, toml, md, diff, sql, blood) and Shiki-compatible theme names/css-variables output (bcfb4de; ONLY=content_highlight 36/36)
- [x] live collections (on-demand loaders at request time) (7a9dac5; ONLY=content_live 4/4; loader runs in the page, results validated by get_live_collection)
- [~] image service: `/_bs/image` on-demand endpoint (server output), remote images with allowlist, lossy WebP if feasible, `layout` option + generated CSS, SVG components (fbbe612, c70804b; layout + CSS + SVG component + allowlist + endpoint lib byte-match Astro, ONLY=content_imgsvc 5/5; open: mounting /_bs/image, remote fetch (no TLS client), lossy WebP (no encoder); see GAPS.md)
- [~] fonts API (local + downloaded providers at build time, preload, fallback metrics) (99aba57; local provider matches Astro incl. metric fallbacks, ONLY=content_fonts 1/1; downloaded providers and woff/woff2 metrics open, see GAPS.md)

## build + CLI (owner: build-agent; files: bloodstro/cli/src/{main,build,project,scaffold,islands,util,post}.blood, cli/scripts/**, cli/fixtures/**, workspace.blood, package.lock, STATUS.md, conformance/areas/build_*.py)
- [~] COLD BUILD TIME and BUILD MEMORY: seed (05479d8) took the demo of that time from 25.4 s wall / 47 s CPU / 941 MB to 3.4-4.3 s wall / 8.5-9 s CPU / 555 MB; the demo has since grown to 27 routes and 6 islands (13-15 s CPU, 555-565 MB). Memory below about 550 MB is blocked by blood 0.0.19: any new declaration re-stages every package (GAPS.md, cli/BUILD_PERF.md "Seed and staging"). Remaining CPU work is tracked in round 3 (requests to compiler-agent and platform-agent).
- [x] CLI parity: `--host [addr]`, `--open [path]`, `--root`, `info`, `sync` (82e092e), `--config` (7d8db55, CLI side; gen.blood switch to `config_file(root)` requested from compiler-agent, until then the `--config` check fails). Proof: `ONLY=build_cli python3 bloodstro/conformance/run.py` 10/10 + `--config` with the gen patch (11/11); 7 of 8 checks fail on the pre-82e092e binary. `add <integration>` moved to round 3 platform.
- [ ] integration API: hooks ... MOVED to round 3 platform (platform-agent).
- [x] `bloodstro dev` HMR for CSS (swap stylesheet without reload) and island re-mount without full reload: 743a924 (dev.blood classify_change) + rt 636663b (client). Proof: `ONLY=build_dev_hmr python3 bloodstro/conformance/run.py` 3/3 on HEAD in Chromium (style edit keeps window state and island count, island edit re-mounts only that island, markup edit reloads); 1/3 with the old client.
- [ ] adapters: static, standalone server, Docker recipe, systemd unit ... MOVED to round 3 platform (platform-agent).

## after all (owner: lead)
- [ ] refresh bloodstro/docs/guides/parity.md from the code (verified), docs/check.sh, conformance full run
- [ ] benchmark on an idle machine, regenerate charts/screenshots, push

# Parity round 3 (from _work/parity-audit.md, lead-approved; start after your round-2 items are ticked or [~])
Same rules as round 2. Owners as in RESUME.md; demo items belong to demo-agent (owns bloodstro-demo/** and astro-compare/src/**).


## round 3: rt (rt/**, extras wiring, conformance/areas/rt_*.py)
- [ ] Middleware `next()`, `sequence()`, response replacement: `rt_middleware.py` runs three chained handlers and compares header order and short-circuit body with the same chain on Astro
- [ ] Actions `/_actions/<name>`: `rt_actions.py` posts JSON and form data to an input-validated action, checks 200 result, 400 `ActionInputError` with field errors, and a form POST without JS redirecting back with the result in `ctx.action_result()`
- [~] (http buffers responses until the handler returns, see GAPS.md) Streaming SSR: `rt_stream.py` reads the first chunk of a page whose body awaits 500 ms and gets `<head>` in under 100 ms
- [x] (158cb28; rt_i18n 35/35) Conformance for existing i18n code: `rt_i18n.py` diffs `prefixDefaultLocale`, `fallback` (redirect and rewrite), `redirectToDefaultLocale`, `getRelativeLocaleUrl`, `getPathByLocale`, `getLocaleByPath` against an Astro build of the same config
- [x] (cf6f430; rt_session 18/18) Conformance for sessions: `rt_session.py` sets, reads, regenerates and destroys a session across requests with the memory and file drivers, and a tampered cookie id gets a new session
- [x] (81e427a; rt_cache 17/17) Conformance for route cache: `rt_cache.py` checks `HIT`/`STALE`/`MISS` with `maxAge`, `swr`, tag invalidation and disabled-in-dev
- [x] (331e736; rt_server_islands 7/7) Server islands endpoint: `rt_server_islands.py` fetches `/_server-islands/<Name>` with encrypted props and gets the component HTML; tampered props give 400
- [x] (5c28909; rt_ctx 4/4 vs live Astro; status_text/generator limits in GAPS.md) `ctx.generator`, `origin_pathname`, `route_pattern`, `status_text`, `cookies.has`, typed cookie reads: `rt_ctx.py` prints each for a dynamic route and equals the Astro values
- [ ] `security.allowedDomains` and `ctx.csp.insert_script_src/style_src/directive`: `rt_security.py` ignores a spoofed `X-Forwarded-Host` and shows the inserted directive in the CSP header
- [ ] `render_to_string(component, props)` (Container API): unit test output equals the built page's HTML for the same component
- [ ] Public env for templates (`astro:env/client` equivalent): `PUBLIC_*` fields readable in `.bstro`, secret fields rejected at compile time (with compiler), validated at start with a clear error
- [ ] `src/fetch.blood` advanced-routing hook with `pages`, `middleware`, `actions` handlers: `rt_fetch.py` shows a user handler wrapping the page handler adds a header
- [x] (5552577 with build-agent 5ce2561; rt_server 28/28) Dev `server.headers`, `allowedHosts`: `rt_server.py` checks the header on static and on-demand responses and a 403 for a foreign Host
- [ ] Client router `navigate()`, `bs:*` event docs, programmatic `prefetch(url, {eagerness})`: browser test navigates and prefetches once per hover
- [ ] Remove the duplicate `rt/src/x_*.blood` copies of `extras/src/*` (or generate one from the other): `bloodstro/cli/scripts/perf.sh cold` shows lower CPU/RSS and a diff check proves a single source

## round 3: compiler (cli/src/{parse,codegen,gen,css,front,ast}.blood, conformance/areas/compiler_*.py)
- [~] `server:defer` codegen with fallback slot calling `rt.server_island`: `compiler_islands.py` renders the placeholder, the loader script and the fallback HTML, matching Astro's `<server-island>` shape (fc00b8f; conformance is `compiler_serverisland.py` 5/5, not compiler_islands.py: start marker `<!--[if astro]>server-island-start<![endif]-->`, fallback, one loader helper, sealed URL, endpoint HTML, tamper 400, static build error. Differs from Astro 7.5.3: no non-fallback slots into the island (build error, GAPS.md), query is `p` only)
- [x] Script bundling with relative imports and TS: `compiler_scripts.py` builds a page whose `<script>` imports `./x.ts` and a shared module used by two pages, and checks one hashed shared chunk plus minified output (ffc1e78; `compiler_scripts.py` 9/9: ./x.ts, shared chunk preloaded by two pages, minified, CSS import; TS needs esbuild)
- [x] `import.meta.glob`-style helper and `?raw`/`?url`/`?inline` imports: `compiler_assets.py` reads a glob of 3 files and a raw import, equal to Astro (cb2f444; check is `compiler_glob.py` 7/7 vs Astro: 3-file glob, raw, url; `?inline` not implemented)
- [~] `slots.render(name, args)` and function-child slots: `compiler_expr.py` renders a callback slot with args (d4fc072; check is `compiler_slots.py` 4/4 vs Astro; args are values only, see GAPS.md)
- [x] `scopedStyleStrategy` `attribute|class|where` (config read from project): `compiler_styles.py` compares selectors with Astro for each (6e5f753; compiler_styles 9/9 vs Astro builds of all three strategies; needs rt Config.scoped_style_strategy, requested from rt-agent)
- [x] `define:vars` on `<style>` scoped to the element, as Astro does: `styles.py` fixture (ef9db0f; check is `compiler_styles.py` 6/6 vs an Astro build; cli/fixtures/e2e.sh line 69 needs the new expected text, requested from build-agent)
- [x] `.html` pages: `compiler_routes.py` serves `src/pages/x.html` verbatim (cfd3ba5; compiler_routes 13/13 incl. html_page_verbatim vs an Astro build)
- [~] Island props with `Date`, `Map`, `Set`, `URL`, `BigInt`, and named slots into client islands: `_islands_browser.py` checks values round-trip [~] not done: Blood has no Date/Map/Set/URL/BigInt value types to serialize (props are flat JSON str/number/bool), and named slots into client islands need an islands-runtime slot element that does not exist (islands.md: slots into islands unsupported). Recorded in GAPS.md.
- [~] Template access to `ctx.generator/route_pattern/origin_pathname` and public env: compile test with a missing/secret name gives a `.bstro` line-mapped error blocked: needs rt Ctx fields (rt-agent round-3 item `ctx.generator, origin_pathname, route_pattern...`) and public env; the compiler maps `ctx.<field>` already, so it works as soon as rt adds them. Not started. [rt dependency, not started in compiler] rt Ctx has no generator/route_pattern/origin_pathname fields yet; the compiler passes `ctx.<field>` through unchanged, so templates work once rt-agent adds them; the missing/secret-name compile error needs rt's env field table. Revisit when rt ticks its ctx and public-env items.
- [~] `transition:animate` custom objects (`slide`, `initial`, `none`) and `transition:persist-props`: `compiler_transition.py` compares CSS/attrs with Astro (5a4d94c; fade/slide with `duration` match Astro, compiler_transition 16/16; arbitrary animation objects and persist-props not supported, see GAPS.md)
- [~] `<Debug>`, `<ResponsiveImage>`, `<ResponsivePicture>`, `<Font>` tags registered as built-ins: `compiler_expr.py` renders each blocked: `<Debug>` renders through Shiki `<Code>` with `JSON.stringify` of an arbitrary value, `ResponsiveImage/Picture/Font` need content-agent's get_image layout and Fonts API (both unticked). Not started. [not done] needs content-agent's `get_image` layout/Fonts API for ResponsiveImage/Picture/Font, and `<Debug>` is Shiki `<Code>` over `JSON.stringify` of an arbitrary value; Blood has no generic value-to-JSON. Revisit after the content items.
- [~] Compile-time: report `blood` check time per generated unit and emit fewer, smaller units: unit test pins generated line count for the demo within a budget (lead sets the number from `perf.sh`) waiting for the lead's line budget from `perf.sh` (see item text). Not started. (3b8388a; unused bs_attrs helpers (slot_render, strs) are no longer generated, unit test pins the always-present part under 110 lines; the larger asks from build-agent (content_store as data, dev strings file) wait for its file format, see REQUESTS.md)

## round 3: content (content/**, extras/src/{img,code}*, conformance/areas/content_*.py)
- [x] Commit and test the data loaders (JSON/YAML/TOML, `file()`, custom loaders, `reference()`, `image()`): `content_data.py` shows each loader result equals the Astro content layer for the same fixture (2ad067f; ONLY=content_data 8/8 compares with the Astro content layer)
- [~] `getEntries`, filter-callback `getCollection`, `Entry.collection/digest/file_path`, `remarkPluginFrontmatter`: `content_data.py` equality check (2dce3a3; getEntries, filter callback, entry.collection/digest/file_path equal Astro in content_data 10/10; `remarkPluginFrontmatter` not done)
- [x] Sitemap index (`sitemap-index.xml`, `sitemap-0.xml`) with `filter`, `lastmod`, i18n alternates: output diff against `@astrojs/sitemap` is empty (d02031f; ONLY=content_sitemap 2/2 byte-equal to @astrojs/sitemap; `filter` is the caller filtering the page list)
- [x] MDX `components` overrides in `<Content/>`: `content_mdx.py` renders custom `h1`/`a` (222a940; `export const components = { h1: X }` in .mdx, ONLY=content_mdx 1/1 vs @astrojs/mdx; `<Content components={}/>` at the use site not expressible)
- [~] Remark/rehype-style hooks as Blood functions over the md AST, configured in config: `content_markdown.py` adds an external-link attribute and a custom heading id (81e5772; ONLY=content_hooks 1/1 vs Sätteri plugins; config-driven hooks for page .md need CLI work, GAPS.md)
- [~] Shiki-compatible output: `wrap`, line highlight and `[!code ++]` transformers, `excludeLangs`; `content_highlight.py` fixtures (324da10; `wrap` done and equal to Astro (content_highlight 37/37); transformers and excludeLangs not done, see GAPS.md)
- [~] `get_image()` function, `noop` service, `inferSize`, `layout` with CSS: `content_images.py` shape equality with Astro's `getImage` result (d02031f get_image + layout CSS, ONLY=content_imgsvc 6/6; `noop` service and `inferSize` not done)
- [~] On-demand `/_bs/image` with remote allowlist: `content_images.py` fetches a resized image and a disallowed host gives 403 (fbbe612 imgsvc.respond + allowlist unit-tested; not mounted at /_bs/image, no remote fetch, no conformance fetch check yet; GAPS.md)
- [~] Fonts API (local and downloaded, preload, fallback metrics): `content_fonts.py` checks `@font-face`, preload link and `size-adjust` fallback (99aba57; ONLY=content_fonts 1/1 local provider; downloaded providers open)
- [x] Live collections: `content_live.py` fetches entries at request time with cache hints (7a9dac5; ONLY=content_live 4/4)
- [x] RSS options (`stylesheet`, `customData`, `trailingSlash`, `content`): diff against `@astrojs/rss` (868f68d; ONLY=content_rss 2/2 byte-equal to getRssString)

## round 3: build (cli/src/{main,build,project,scaffold,islands,util,post}.blood, scripts, fixtures, workspace.blood, conformance/areas/build_*.py)
- [ ] Cold build under 5 s CPU and 450 MB peak RSS on the demo: `scripts/perf.sh cold` prints both numbers and a check fails above budget; keep the seed
- [ ] Warm one-page rebuild under 0.5 s: `perf.sh edit`. PROGRESS (62f6988): dev rebuilds whose generated sources are unchanged skip blood (185-208 ms, e2e 'unchanged generated sources skip blood build'); a real text edit still costs blood about 1.06 s until compiler-agent emits dev static markup into a strings file (format agreed in REQUESTS.md), then the same skip covers text edits.
- [x] CLI flags `--host`, `--open`, `--config`, `--root`, `--mode`, `--logLevel`, `build --force`: `build_cli.py` checks each. --host/--open/--root (82e092e), --config (7d8db55 + compiler 9c532e6), --mode (081308e; .env.<mode> reaches pages once rt applies cli/scripts/patches/rt-mode.patch), build --force/--timings/--verbose/--silent (7b702dd; Astro 7.5.3 has --verbose/--silent, no --logLevel flag), build --outDir (ed40c89). Proof: `ONLY=build_cli python3 bloodstro/conformance/run.py` 17/17 (rt-mode patch applied for the --mode check).
- [ ] `add`, `info`, `sync`, `create-key`: `build_cli.py` runs each in a scratch project. PROGRESS: info, sync (82e092e), create-key (7b702dd) checked in build_cli; add waits for platform-agent's integration API.
- [x] Dev HMR for CSS and island re-mount: checked by conformance/areas/build_dev_hmr.py (no page reload on a CSS edit, island re-mount, reload otherwise), 3/3 on HEAD (743a924 + rt 636663b); see the round-2 row.
- [ ] Refresh `docs/guides/parity.md` rows for the features above with proofs (lead task)


## round 3: platform (owner: platform-agent)
- [~] (b2be850; 6 unit tests in project.blood + `build_config.py` 1/1) Real config evaluation (replace text scan in `project.blood parse_cfg`): unit tests with braces and comments in values. Reads literals only: comment/string/raw-string/char/nesting-aware tokenizer, top-level fields of the first `Config { }` literal, top-level `const` names; computed values (calls, arithmetic, `let` bindings, env reads) are not evaluated, see GAPS.md
- [~] (325c695; `build_config.py` 12/12 in a private tree with the patch scripts applied) Config keys `srcDir`, `publicDir`, `outDir`, `cacheDir`, `build.assets`, `assetsPrefix`, `serverEntry`, `inlineStylesheets`: `build_config.py` fixtures. Reading, validation and helpers are committed; the edits in gen/main/build/dev/islands/assetimport/jsbundle and rt `Config` fields are idempotent scripts in `islands/patches/platform-*.py`, requested from compiler-, build- and rt-agent in REQUESTS.md. Until they run, the repo checks fail for those keys. Image optimizer URLs and rt's immutable-cache rule keep `/_bs/` (GAPS.md)
- [~] (a77bcc1; `build_integrations.py` 8/8 vs an Astro 7.5.3 build, in a private tree with `islands/patches/platform-*.py` applied) Integration hooks (`config:setup`, `config:done`, `server:setup`, `build:start`, `build:done`, `routes:resolved`, `injectRoute`, `injectScript`, `addMiddleware`): `build_integrations.py` loads a Blood module that injects a route and a script. Wiring edits in gen/main/dev and the rt `integrations` field wait on compiler-, build- and rt-agent (REQUESTS.md). `before-hydration` scripts go on every page, one injected middleware only, `page-ssr`/`updateConfig`/`addRenderer` not supported (GAPS.md)
- [~] (1fe95cc; `build_deploy.py` 6/6 in a private tree with `islands/patches/platform-deploy.py` applied) `_headers`/`_redirects` emit, Dockerfile and systemd unit generators: `build_deploy.py` parses output and builds the image if docker is present. The docker build is skipped here (daemon not reachable for this user), the Dockerfile is checked structurally
- [x] (9257c73; `build_island_api.py` 2/2 in Chromium on the real demo, `islands/test/browser/run.sh` 14/14 for both loaders) Island client API `focus`, clipboard write, keydown/scroll listeners (islands/client; the API itself is f7f092d): browser test in demo `CopyCode`
- [~] (1fe95cc; `build_deploy` 6/6) Adapters: static, standalone node-like server, Docker recipe, systemd unit generator: `bloodstro add static|standalone|docker|systemd`; the standalone server itself is `dist/server` (rt). Waits on the main.blood patch (REQUESTS.md)
- [~] (1fe95cc; `build_integrations` 9/9) Integration API round-2 row: `bloodstro add <integration>` installs one (recipe `robots`, or a module already in integrations/). Waits on the main.blood patch

## round 3: demo (bloodstro-demo/, shown next to astro-compare)
- [x] Server-island page (user-specific greeting with `server:defer` and a fallback) beside the Astro twin; both pages return equal static shell HTML (62250b4, `/island`, `demo_island.py` 4/4 on server builds)
- [ ] Actions page: contact form with validation and progressive enhancement; same inputs produce the same error text
- [x] i18n section `/en`, `/fr` with fallback and a language switcher using `locale_url` (04a75a2, `demo_i18n.py` 4/4 with a CLI built from HEAD; default locale unprefixed: `/hello`, `/fr/hello`, fallback fr->en)
- [~] Sessions page (visit counter) and route-cache page (`/api/time.json` with `swr`), with `X-Cache` visible (sessions: 920cda1, `/session`, `demo_session.py` 4/4; route cache: 721b57e, `/cache`, `demo_cache.py` 1/4, X-Astro-Cache headers pile up on HIT: FRAMEWORK_BUGS #18, rt-agent)
- [ ] Middleware chain with `sequence` (request id, auth gate, timing header)
- [x] Data collections page (JSON authors + YAML tags with `reference()`), and a TOML-config page (7d264d0, `/data`, `demo_data.py` 3/3; TOML palette on the same page)
- [x] Image gallery page using `<Picture>` with markdown images and `get_image()` (f65f8ef, `/gallery`, `/gallery/notes`, `demo_gallery.py` 5/5)
- [x] Fonts page with a local font via the Fonts API and preload (394eb16, `/fonts`, `demo_fonts.py` 3/3)
- [x] View-transition showcase (`transition:name`, `persist`, `animate`) between list and detail (54c89e7, `demo_transitions.py` 6/6)
- [x] Script page with a bundled TypeScript-style module and `import.meta.glob` (ea46251, `demo_scripts.py` 3/3)
- [x] Sitemap index and env-driven (`PUBLIC_*`) footer (footer: f5a93ba, `demo_env.py` 1/1; sitemap: f65f8ef, `demo_sitemap.py` 3/3 byte-equal to @astrojs/sitemap)
- [ ] Bench page listing build CPU/RSS per phase generated from `perf.sh`, next to the Astro numbers

## round 4: compiler (from _work/parity-audit.md sections 2 and 3; cli/src/{parse,codegen,gen,css,front,ast}.blood, conformance/areas/compiler_*.py)
- [x] Template syntax sweep against Astro: `compiler_template.py` renders about 30 snippets (attribute value forms, `style={{obj}}`, `class:list` nesting, boolean and enumerated attributes, spread, fragments `<>`/`<Fragment>`, named/fallback slots, `set:html`/`set:text`, comments, entities, `is:raw`, nested ternary/`&&`/`.map` with index) and each equals the Astro 7.5.3 build of the same template (bd0047f; 34 snippets, 2 real bugs found and fixed: `draggable={false}` now writes `draggable="false"`, `<script is:inline type=...>` keeps its attributes)
- [x] `getStaticPaths` params with spaces, UTF-8 and reserved characters: `compiler_routes.py` builds a `[slug]` page with "hello world", "café", "a+b", "x&y" and the written files and served URLs equal the Astro build (a59c1c1; compiler_routes 18/18, file lists equal Astro's for spaces, UTF-8, `+ & %`, and `?`/`#` written as %3F/%23)
- [ ] `inlineStylesheets` `always|auto|never` (config key read from the project): `compiler_styles.py` checks `<style>` versus `<link>` for each mode against Astro
- [x] `prerenderConflictBehavior` `warn|error|ignore`: `compiler_routes.py` builds two pages that collide and checks the build log or failure like Astro (2729360; compiler_routes 21/21 vs Astro for warn/error/ignore; needs rt Config field `prerender_conflict_behavior: str = "warn"`, requested)
- [~] Reserved route names: not applicable. Directories and files starting with `_` are never routes (Astro and Bloodstro alike), so a page cannot be placed under `/_bs`, `/_actions` or `/_server-islands`; only a `[...rest]` page could shadow them and the framework routes win.

# Parity round 5: Astro integrations ecosystem (from _work/integrations-audit.md; same rules)
db items: see "round 5: db" (db-agent; merge the audit list there).

## round 5: build
- [ ] Tailwind integration (`integrations: [tailwind]` or auto-detect `@import "tailwindcss"` in a CSS file): `bloodstro build` runs the standalone `tailwindcss` binary (`TAILWINDCSS` env or PATH) over the project, output is fingerprinted and minified through `minify_css`, dev rebuilds with `--watch`; test: a page with `class="text-3xl font-bold"` ships CSS containing `.text-3xl` and `.font-bold`; with the binary missing the build fails with an install hint (as `jsbundle.blood:111`). PROGRESS (961880f): standalone binary via TAILWINDCSS/PATH, scan excludes .bloodstro/dist, --minify like the Astro build, stale bundles pruned; `ONLY=build_tailwind` 4/4 vs an Astro + @tailwindcss/vite twin once compiler-agent applies cli/scripts/patches/gen-css-source.py (1/4 without). Dev reruns it on every rebuild (no separate --watch process).
- [ ] `client:only` for React/Preact/Vue (no SFC)/Solid-precompiled: `bloodstro` bundles the component and framework with `esbuild --bundle --jsx=automatic` (`ESBUILD` env), emits `<bloodstro-island client="only">` + a mount stub; test: a `.tsx` counter component imported with `client:only="react"` builds, the page contains no server-rendered markup for it and a Chromium test increments it.
- [ ] Server rendering of framework islands via a worker process (optional, needs `node`): `renderer` config points at a JS file; `bloodstro build` sends `{component, props}` as JSON over stdin to one `node` process and inlines the returned HTML; test: React `renderToString` output appears in the built HTML and hydration with `client:load` succeeds; with no `node` on PATH the build reports which component needs it.

## round 5: platform
- [~] (07667f3; `build_ecosystem.py`: head snippet and `~partytown/` files equal @astrojs/partytown 2.1.9) Partytown integration: vendored `@qwik.dev/partytown` 1.0.6, `partytown_setup` in an integrations module (`bloodstro add partytown`). The `<script type="text/partytown">` check waits on compiler-agent (REQUESTS.md)
- [x] (418ff68; `build_deploy.py` 12/12) Static adapters: `adapter: "netlify"|"vercel"|"cloudflare"`: `_redirects` and `_headers` equal @astrojs/netlify and cloudflare, `.vercel/output/config.json` + `static/` equal @astrojs/vercel for a fixture with static, dynamic (308) and rest redirects; `_routes.json` is not written (@astrojs/cloudflare 15 has none for static output)
- [~] (9ac04b0; `build_deploy`: new project + `add sitemap` builds the files @astrojs/sitemap writes, second run changes nothing) `bloodstro add <feature>`: sitemap, prefetch, partytown, alpine, netlify, vercel, cloudflare, docker, systemd; mdx and rss are built in (message), tailwind and markdoc are refused (GAPS.md); no `blood pkg add` lines (nothing is installed)
- [x] (9ac04b0; `build_deploy` "new --docker": two-stage Dockerfile, `systemd-analyze verify`, builds; `docker build` skipped when the daemon is not reachable) Docker and systemd recipe: `bloodstro new --docker`
- [x] (9fbe744; `build_ecosystem`: x-data counters work on /, after a router navigation and after Back, in Chromium) Alpine integration: vendored alpinejs 3.17.6 as a module script (`bloodstro add alpine`)
- [~] (96ec1f0; `build_ecosystem` hooks cases) Hooks: `add_client_directive`, `add_dev_toolbar_app`, `update_config` visible in the output; `inject_script` for `page-ssr` is refused with a message (no per-page server module)
- [x] (96ec1f0; `build_ecosystem` dev toolbar case in Chromium) Dev toolbar: vendored `islands/vendor/bs-toolbar.js`, Inspect lists islands, Audit, Settings, integration apps; `dev_toolbar: false` turns it off

## round 5: content
- [~] Markdoc: `.mdoc` files in collections with tags (`{% callout type="note" %}`), variables, partials, `if` and annotations, tags mapped to Blood components via `markdoc.config` in Blood; test: a fixture `.mdoc` renders the same HTML as Astro's Markdoc for 10 sample documents (goldens). (4957f35; ONLY=content_markdoc 10/10 vs @markdoc/markdoc goldens, `.mdoc` in collections via Loader.markdoc; tags render to configured HTML elements, mapping tags to Blood components needs compile-time codegen (GAPS.md); no functions, no `{% table %}`)
- [~] Loader API: a Blood `Loader` trait (`load(ctx) -> Vec<Entry>`, `ctx.store`, digest-based change detection, `ctx.logger`, `ctx.watcher` in dev) and `defineCollection({ loader })` equivalent; test: a loader returning 3 entries from a local JSON file populates a collection, the second build with no change reports 0 updated. (b0e0911; ONLY=content_loader 3/3: 3 entries, second build 0 updated, entries equal Astro file(); a loader is a Blood fn over `mut LoaderContext` (no trait objects needed); `ctx.watcher` in dev not wired (CLI))
- [ ] HTTP loaders (generic JSON API, RSS/Atom via `pkg/xml`, GitHub releases, Notion, Airtable, PocketBase) shipped as an optional package `bloodstro.loaders`; test: against a local `pkg/http` fixture server for each shape.
- [ ] RSS extras: `stylesheet` (XSL), `pagesGlobToRssItems`, HTML sanitiser for `content`; test: output matches `@astrojs/rss` golden for a fixture, a `<script>` in content is removed.
- [ ] MDX parity: apply markdown hooks and `extendMarkdownConfig` to MDX; test: a `source` hook changes both `.md` and `.mdx` output.
- [ ] Lossy WebP encoder (VP8) in `extras/src/img.blood` and EXIF orientation: test: a rotated JPEG fixture comes out upright; `format: "webp", quality: 60` output is smaller than the lossless version and decodes with `pkg/image`.
- [ ] AVIF via optional `avifenc`: `format: "avif"` runs the binary when present, falls back to webp with a warning; test with the binary mocked via env var.
- [ ] Sitemap auto-wiring: with `site` set and `sitemap: SitemapOptions {...}`, `build:done` writes `sitemap-index.xml` + `sitemap-N.xml` from the route list excluding endpoints and `filter`; test: a fixture with 3 pages, a draft and an `/admin` filter yields exactly 2 `<url>` entries.

## round 5: rt
- [ ] Prefetch parity: `prefetch()` API, `data-bs-prefetch="false"` opt-out, Speculation Rules strategy; test: Chromium shows a `<script type="speculationrules">` and a prefetch request on hover.
- [ ] Embeddable handler: `bloodstro.rt.handle(req) -> resp` so the app can mount inside another Blood `http` server (the `@astrojs/node` `middleware` equivalent); test: an outer router serves `/app/*` from it.
- [ ] Image service extension point: `ImageService` trait so users replace the encoder (`image.service.entrypoint` equivalent); test: a custom service marks every output with a header.

## round 5: compiler
- [ ] Framework island syntax: `<Counter client:only="react" />` in `.bstro` with `.tsx/.vue/.jsx` imports is recognised and handed to the build (no JSX parsing in the compiler); test: compile error text for a missing esbuild names the tool.
- [ ] Alpine pass-through: `x-data`, `@click`, `:class` attributes are accepted in `.bstro` templates unchanged; test: attributes appear verbatim in the output.
- [ ] `bloodstro check --watch --minimumFailingSeverity --output json`: test: JSON diagnostics with file, line, col for a seeded error.

## round 5: demo
- [ ] DB demo: guestbook page using `db/config.blood`, `seed.blood`, a form action that inserts a row; test: Chromium posts a message and sees it after reload.
- [x] Docs-theme demo: a Starlight-like template (sidebar, TOC, `Aside`, `Tabs`, search) built with Bloodstro; test: build produces a search index and the search box finds a heading. (ce4ff33, `/docs`, `demo_docs.py` 6/6; Blood search index, no Pagefind)
- [ ] Tailwind demo and React `client:only` demo using the esbuild/tailwindcss shell-outs; test: both build and run in Chromium.

## round 5: db (owner: db-agent)
Reference: Astro 7 removed `@astrojs/db` (docs now say "removed since v7.0"); the reference is the last release, @astrojs/db 0.21.3, installed at `~/.cache/bs-db/astro-db`. Areas: `conformance/areas/db_*.py`, run with `~/.cache/bs-db/conf.sh db_<area>`.
- [x] 1. Schema: `db/config.blood` with `define_db`/`define_table`, column types text/number/boolean/date/json, primary_key/optional/unique/default/references, indexes and foreign keys, typed row structs via `@derive(sql.Row)`; test: `bloodstro/db/src/ddl_tests.blood` and `db_schema` (DDL text identical to @astrojs/db's for a schema with every column kind).
- [~] 2. Local dev database `.bloodstro/content.db` created from the schema, `db/seed.blood` run on dev start and build, tables recreated each start (Astro's behaviour); test: `db_local` (7/7: dump equals a real @astrojs/db project's). `bsdb prepare` done; the dev/build hook is requested from build-agent (REQUESTS), tick when it is wired and `bloodstro build` of a fixture seeds the db.
- [~] 3. Query API in pages, endpoints and actions: select/insert/update/delete with typed rows and bound parameters (no `ctx` hook needed: the db is process-wide like `astro:db`); test: `db_query` (same 46 printed lines as drizzle on a real @astrojs/db project, hostile text bound) and `query_tests.blood`. Needs the packaging patch `db/patches/gen-uses-db.py` applied by compiler-agent (REQUESTS); verified with a private patched CLI.
- [ ] 4. CLI: `bloodstro db push`, `db execute <file>`, `db shell --query`, `--remote` with `BLOODSTRO_DB_REMOTE_URL` (SQLite file or PostgreSQL); test: `db_cli`.
- [ ] 5. Build time: prerendered pages query the DB, on-demand pages query at request time; test: `db_build`.
