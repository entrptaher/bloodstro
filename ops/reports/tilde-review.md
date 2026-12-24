# `[~]` review (tilde-reviewer)

Scope: the 40 lines that start `- [~]` in PARITY_PLAN.md (line numbers below), plus line 146, which is `- [ ]` but carries an inline `Solid [~]`. GAPS.md entries are matched to them; GAPS-only entries are in section 5.
Read-only review: no builds, no servers. Blood reference is `_ref/blood` (0.0.19, same version as the toolchain in use).
Class: **A** true Blood limit, no reasonable workaround. **B** workaround or different design exists. **C** unfinished work, or the stated limit does not exist.
Owners follow RESUME.md. "rt" = rt-agent, "comp" = compiler-agent, "cont" = content-agent, "plat" = platform-agent, "build" = build-agent, "demo" = demo-agent, "db" = db-agent.

## 0. Blood facts used (all verified in `_ref/blood`)

| Fact | Where |
|---|---|
| Closures are second-class: inline only, may be passed as a function argument, cannot be stored or returned | docs/guide/language.md:42 |
| Fn-pointer/closure types carry no `needs` row | rt GAPS (middleware steps); no syntax for it in docs/guide/effects.md |
| Streaming response: `Outcome.Pull { head, flight }` with `Exchange.pull(meta, flight, out) -> PullStep {More, Wait, Done}`; `Wait` suspends until `ServerHandle.wake`; also `Outcome.Sse`, `Outcome.Pipe`, `BodyPlan.Worker` | pkg/http/server/exchange.blood:123-160, 173-197; `serve_exchange` / `Exchange.FromApp` at :218-250 |
| Chunked writer exists at the lower level (`begin_chunks`/`write_chunk`/`finish_chunks`) but appends to the same `tx` buffer, so GAPS is right about `http.App` handlers | pkg/http/h1/response.blood:783-810 |
| HTTPS client with system trust roots: `http.Client.Live`, bundle `http.Client.Host`; `fetch_once` over TLS 1.3; SSRF checks (`is_private`) built in | pkg/http/client/live.blood:831,857; pkg/http/h1/fetch.blood:1-40; pkg/http/README.md:8,62,205 |
| `Date`, `Duration`, `Timestamp` | std/time.blood:24,195,210 |
| `Url` | std/url.blood:38 |
| `BigInt` | std/bigint.blood:17 |
| `Map`, `OrderedMap`, `SecureMap`, `Set` | std/map.blood:20; std/map/table.blood:515 |
| `std.Json` trait with derive (`@derive(std.Json)`), also on `std.Map`, `std.Set`, `Duration` | std/json.blood:254; std/json_derive_tests.blood:1467,3169 |
| `@derive(std.Show)` | docs/guide/language.md:40 |
| Process spawn with pipes (`std.sys.Process.run`, `Child`, `PipeEnds`) | std/sys/process.blood:99-114,449,475 |
| File watcher (inotify) | pkg/watch/README.md:1-12 |
| Deflate/gzip decode in std; Brotli decode in pkg | std/compress/deflate.blood; pkg/brotli/README.md:3-8 |
| Image probe (size without decode), lossy VP8 *decoder*, lossless-only WebP *encoder* | pkg/image/probe.blood:46; pkg/image/README.md:26; pkg/image/vp8/; pkg/image/webp/encode.blood |
| Regex including a backtracking PCRE engine; tree-sitter runtime (needs `.bstb` tables); line lexer for 10 languages | pkg/regex/README.md; pkg/tree_sitter/README.md:3; pkg/syntax/README.md:3 |
| Process-wide mutable state through `std.hot` boxes (u64 handle) | std/hot.blood:1-30 |
| Adding a function to an existing file forces `fallback_full_stage` in the compiler's query driver | compiler/drive/session/execute.blood:385-388 |

## 1. Table

| # | PARITY_PLAN line / item | Owner | Class | Evidence | Concrete next step |
|---|---|---|---|---|---|
| 1 | L10 + L60 streaming SSR | rt (+ comp for flush points) | B | GAPS says the http buffer is only written after the handler returns: true for `http.App` (h1/response.blood:783-810). But `Outcome.Pull` + `Exchange.pull` + `serve_exchange` stream and resume across reactor turns (exchange.blood:139-197, 218-250). | Serve through `Exchange.FromApp` with an override of `handle` and `pull`. Generate pages as step functions (`step(n) -> chunk`, flush after `</head>`); keep per-flight state in a `std.hot` box keyed by `FlightId`. |
| 2 | L25 + L78 `slots.render(name, args)`, function children | comp | B | GAPS: "cannot store closures" is true, but a closure can be passed as an argument: rt already does it (`render_to_string(mut ctx, render: (mut HtmlBuf, mut Ctx) -> () fails E)`, rt/src/container.blood:15). | Compile a function-slot body to a closure argument of the child component fn `(mut Buf, str, str) -> ()`; `slots.render` calls it. Args become real values, so they can drive expressions and loops. |
| 3 | L36 + L93 markdown hooks for page `.md` | cont + comp | B | GAPS: `mdx_compile` runs inside the CLI and cannot call user Blood. Hooks already work at library level (`render_markdown_hooked`). Platform already compiles and runs a user runner binary for integrations (`<cacheDir>/integ`, ~1 s warm). | Do not run hooks in the CLI. Generate page code that calls `render_markdown_hooked(src, config.hooks)` at prerender time (or request time for on-demand). Same codegen route as `.mdx`. |
| 4 | L39 + L96 `/_bs/image`, remote allowlist | cont (lib), comp (route), build (grants) | C | GAPS: "no TLS client". `http.Client.Live`/`Client.Host` exist with TLS 1.3 and system roots (client/live.blood:831,857). `imgsvc.respond` is done and unit-tested but unmounted. | Mount `imgsvc.respond` as a generated route; fetch remote images through `http.Client` with the existing allowlist. gen.blood must add the http caps and `Client.Host` (same ask as item 28). |
| 5 | L39/L95 lossy WebP | cont | B | pkg/image has lossless VP8L encoder only (README.md:26) but a full VP8 decoder (vp8/*) with tables and predictors. | Option 1: write an intra-only VP8 encoder in `extras` reusing `vp8/tables.blood`, `predict.blood`. Option 2: optional `cwebp` binary via `std.sys.Process.run`, like esbuild. |
| 6 | L40 + L97 fonts: downloaded providers, woff/woff2 metrics | cont | B | GAPS: "needs network at build time". The HTTPS client exists. WOFF is zlib (std deflate decode); WOFF2 is Brotli (`pkg/brotli` decode) and head/hhea/OS2/cmap tables are untransformed, only glyf/loca/hmtx may be transformed. | Download with `http.Client` at build, cache under `cacheDir`. Add `woff_to_sfnt` and `woff2_tables` for metric extraction only (no glyf rebuild unless hmtx transformed). |
| 7 | L43 cold build time / memory | build + A upstream | A (memory), C (CPU) | Peak RSS floor is the compiler: any new top-level declaration forces `fallback_full_stage` (execute.blood:385-388), confirmed by cli/BUILD_PERF.md. CPU (13-15 s) is own work: 6 islands ≈ 5 s. | Upstream ask in section 4. CPU: finish the ONE wasm module patch (`islands/patches/platform-one-wasm.py`, REQUESTS "NOT APPLIED") and the content_store-as-data request. |
| 8 | L69 `src/fetch.blood` separate step handlers | rt + comp | B | GAPS: closures second-class, so steps cannot be handed out as values. Not needed: expose each Astro step as a plain `pub fn` the user's `fetch(ctx, next)` calls in any order; `sequence2..5` already takes named fn pointers. | Split the generated pipeline into `bloodstro.rt.steps.{trailing_slash,redirects,sessions,middleware,actions,pages,i18n,cache,not_found}(mut Ctx, ...) -> Option<Response>`; patch 04-gen-fetch.py then emits calls. |
| 9 | L72 remove duplicate `x_*` copies | rt | C | The plan line already records that `check-extras-sync.sh` proves a single source and perf showed no CPU/RSS gain (22.96 s/982 MB vs 23.02 s/967 MB). | Tick `[x]` with that evidence and reword the acceptance test (no performance claim). |
| 10 | L75 `server:defer` non-fallback slots, `s` query | comp + rt | C | GAPS: "default/named slots are an error". Astro 7.5.3 sends rendered slots in the encrypted request; slot HTML is a string at the call site, no closure needed. | Render slots to strings at the call site, pass them in the sealed payload (`p` and `s`), emit them in the island endpoint. |
| 11 | L82 island props `Date/Map/Set/URL/BigInt` | comp + plat (islands) | C | Claim "Blood has no Date/Map/Set/URL/BigInt types" is false: std/time.blood:24, std/map.blood:20, std/map/table.blood:515, std/url.blood:38, std/bigint.blood:17; `std.Json` derives on Map/Set. | Encode props in Astro's tagged form (`[type, value]`: Date=1, Map=5, Set=6, BigInt=7, URL=...) and decode in `bloodstro-islands.js`. Compiler picks the tag from the Blood type. |
| 12 | L82 named slots into client islands | plat (islands/src) + comp | C | GAPS: needs an islands-runtime slot element. Astro uses `<astro-slot name>` children. Nothing in Blood prevents it. | Emit `<astro-slot name="x">` for each slot, add the element to the islands runtime, pass the slot map to the island mount. |
| 13 | L83 template `ctx.generator/route_pattern/origin_pathname`, public env | comp | C | Plan line is stale: rt ticked these (PARITY_PLAN.md:65 `[x]` 5c28909, rt_ctx 4/4). Remaining: missing/secret env name compile error. | Re-run, then implement the compile error from rt's env field table (`x_env.blood`). `Ctx.generator` text is a policy choice (rt/src/ctx.blood:311). |
| 14 | L84 `transition:animate` custom objects, `persist-props` | comp | C | No limit. The compiler already parses `fade({ duration })`; animation objects are literal data → CSS keyframes. Persist-props is client JS in the islands/router script. | Parse `{ forwards: { old: {...}, new: {...} }, backwards: ... }` into `<style>` keyframes (Astro's `createAnimationScope` shape). Implement `transition:persist-props` in the router script (replace props on swap). |
| 15 | L85 `<Debug>` | comp | C | GAPS: "Blood has no generic value-to-JSON". `std.Json` derive and `std.Show` derive exist (std/json.blood:254). | `<Debug {a} {b}>` → `std.Json` when the value's type derives it, else `std.Show`, rendered through the Code component. |
| 16 | L85 `<ResponsiveImage>/<ResponsivePicture>/<Font>` | comp + cont | C | Blocked by item 4/6, which are not Blood limits (get_image layout is done: d02031f). | Register tags once `get_image` layout (done) and fonts `<Font>` helper (content) are linked; test is `compiler_expr.py`. |
| 17 | L86 report check time per unit, fewer/smaller units | comp + build | C | Plan line says it waits on a lead-set budget. `perf.sh` gives numbers. | Lead sets the budget from `perf.sh`; comp pins the line count in the unit test. |
| 18 | L90 `remarkPluginFrontmatter` | cont | C | `MarkdownHooks` already has `source/html/heading_id`; the rest is a hook output field. | Add `frontmatter: fn(...) -> Map` to `MarkdownHooks`, merge into `Entry.data.remarkPluginFrontmatter`, expose in `render()`. |
| 19 | L94 Shiki transformers (`[!code ++]`, line highlight), `excludeLangs` | cont | C | GAPS: `MarkdownOptions` is `Copy` with no list field, no `@shikijs/transformers` oracle. Notation transformers are a post-pass over lines; flags need no list. | Add flags (`notation_diff`, `notation_highlight`, `notation_focus`, `notation_error`) and a `exclude_langs` bitmask or fixed-size array; install `@shikijs/transformers` in `astro-compare` for goldens. |
| 20 | L95 `get_image`: `noop` service, `inferSize` | cont | C | `pkg/image` `probe` reads size without decoding (probe.blood:46). | `noop` = pass-through of the source and its probed size; `inferSize` = probe for remote/local sources. |
| 21 | L111 real config evaluation | plat | B | GAPS: running the config would double cold cost. Platform already builds and runs a runner binary for integrations (~1 s warm). | Fall back to the runner only when the tokenizer sees a non-literal value (call, arithmetic, `let`, env read); keep the tokenizer path for literal configs. |
| 22 | L112 config keys `srcDir` … `serverEntry` | plat + comp + build + rt | C | Patch requests are DONE per REQUESTS.md:64-66 (bb98c37, ed40c89, e53733b). The plan line still says "until they run". | Re-run `build_config.py` on HEAD, tick. Remaining real work from GAPS: `_bs` hard-coded in image optimizer and rt immutable-cache rule. |
| 23 | L113 integration hooks | plat + comp + build + rt | C | REQUESTS.md:78-80 DONE (5d483e9, 319b6ae, e53733b). Hooks marked unsupported in GAPS (`page-ssr`, `updateConfig`, `addRenderer`, per-page `before-hydration`, `route:setup`, `build:setup`) are all client/config-text work. | Re-run `build_integrations.py`. Then per-page `before-hydration` (emit only on pages that have islands), chain >1 middleware via rt `sequence`. |
| 24 | L114 `_headers`/`_redirects`, Dockerfile, systemd | plat | C | Only blocker is the host: the docker daemon is unreachable for this user. Not a Blood limit. | Keep the structural check; make `build_deploy.py` skip the image build explicitly when the daemon is absent, then tick. |
| 25 | L116 adapters + `bloodstro add static/standalone/docker/systemd` | plat + build | C | Waits on main.blood patch; REQUESTS.md:85 DONE (319b6ae). | Re-run `build_deploy.py`, tick. |
| 26 | L117 `bloodstro add <integration>` | plat + build | C | Same patch as item 25 (main.blood); DONE in REQUESTS.md:79. | Re-run `build_integrations.py` 9/9 on HEAD, tick. |
| 27 | L121 actions page, several bad fields | rt (demo for page) | C | FRAMEWORK_BUGS #24: field rules report one field only. Pure rt logic. | Collect all field errors in `actions.blood` validation (same message order as Astro `fieldErrors`), then re-run `demo_actions.py` 11/11. |
| 28 | L123 route cache page | rt, demo | C | FRAMEWORK_BUGS #18 is "PARTLY FIXED (e53733b)"; REQUESTS.md says "#18 confirmed fixed with demo endpoint change" (353d41f). | Re-run `demo_cache.py` to confirm 4/4, tick. |
| 29 | L138 reserved route names | comp | C | The line says "not applicable" (both frameworks skip `_` paths). Nothing to build. | Reword as a negative check in conformance and tick `[x]`. |
| 30 | L146 Solid hydration markers | build (fwbundle/ssr) | B | Solid needs its compiler for `hydratable: true` SSR output. The node worker already exists (a5c4387). | Add `babel-preset-solid` (`generate: "ssr", hydratable: true`) through the same esbuild/node worker; client side `hydrate`. Mark Solid islands non-`only`. |
| 31 | L149 Partytown `<script type="text/partytown">` | comp | C | REQUESTS.md:98: the parser drops non-module/js/ts `<script type=...>`. Parser work only. | Keep scripts whose `type` is not `module`/`js`/`ts` verbatim (also `application/ld+json`). |
| 32 | L151 `bloodstro add`: tailwind, markdoc; vercel functions; `_routes.json`; `trailing_slash` | plat | C | `add tailwind` is refused, but cli/src/tailwind.blood compiles `@import "tailwindcss"` through the standalone binary. Markdoc is built in (content_markdoc 10/10). | `add tailwind`: install the standalone CLI hint + sample CSS; `add markdoc`: print "built in" like mdx; emit `_routes.json` for cloudflare static; map `trailing_slash` to Vercel `trailingSlash`. Vercel functions need a Node entry (B, optional). |
| 33 | L154 hooks `add_dev_toolbar_app` / `inject_script("page-ssr")` | plat + comp | C | GAPS: "no per-page server module". Astro's `page-ssr` is a script included in every page's head module graph; the layout head can carry it. | Emit page-ssr scripts as inline module scripts on every page (same path as `before-hydration`). |
| 34 | L158 Markdoc → Blood components, functions, `{% table %}` | cont + comp | B | GAPS: "needs compile-time codegen". CLI already compiles `.mdx` to `.bstro`. | Compile `.mdoc` tags mapped to components to `.bstro` the same way; implement functions (`equals`, `and`, `or`, `not`, `default`, `debug`) and `{% table %}` in the renderer. |
| 35 | L159 loader `ctx.watcher` in dev | cont + build | C | `pkg/watch` (inotify) exists. | Wire `pkg/watch` in dev server to re-run `Loader.load` and call `ctx.watcher` callbacks. |
| 36 | L160 HTTP loaders usable from a site | cont + comp | C | GAPS/REQUESTS: gen.blood must copy `_fw/loaders`, add http grants, and provide `http.Client.Host`. All present in Blood (client/live.blood:857). | gen.blood patch + conformance area against a local `http.server` fixture. |
| 37 | L169 embeddable handler (separate host program) | rt + comp | B | GAPS: "a separately built host program cannot import a generated site". Blood path deps exist (`Dep { source: .Path }`). | `bloodstro build --lib` writes `.bloodstro/gen` as a package with `pub fn handle(req) -> resp`; a host adds it as a path dep. Same-binary mode (rt_embed 9/9) stays. |
| 38 | L185 local dev DB | db + build | C | REQUESTS.md:145 reports `db_build 5/5` and the wiring (748225d). Plan line is stale. | Run `db_local` 7/7 + `db_build` 5/5 on HEAD, tick. |
| 39 | L186 query API | db + comp | C | `gen.blood` already references `bloodstro.db` (9 hits); `db_query` unverified on HEAD. | Run `db_query` on HEAD; if green, tick; otherwise apply `db/patches/gen-uses-db.py` (REQUESTS.md:104 not marked DONE). |

All 40 `- [~]` lines and line 146 are covered: L10→1, L25→2, L36→3, L39→4,5, L40→6, L43→7, L60→1, L69→8, L72→9, L75→10, L78→2, L82→11,12, L83→13, L84→14, L85→15,16, L86→17, L90→18, L93→3, L94→19, L95→20, L96→4, L97→6, L111→21, L112→22, L113→23, L114→24, L116→25, L117→26, L121→27, L123→28, L138→29, L146→30, L149→31, L151→32, L154→33, L158→34, L159→35, L160→36, L169→37, L185→38, L186→39.

## 2. Per-owner action lists (B and C items)

### rt-agent
- [ ] Serve through `http.Exchange` (`Exchange.FromApp` + `handle` override) and stream pages with `Outcome.Pull` and a flush after `</head>`: `rt_stream.py` reads the first chunk of a page whose body awaits 500 ms and gets `<head>` in under 100 ms; full body equals the buffered page byte for byte.
- [ ] Streaming endpoint responses (`Outcome.Pull`/`Outcome.Sse` for a `ReadableStream`-style endpoint): `rt_stream.py` receives 3 chunks 200 ms apart as 3 reads.
- [ ] Split the pipeline into plain `bloodstro.rt.steps.*` functions (`trailing_slash`, `redirects`, `sessions`, `middleware`, `actions`, `pages`, `i18n`, `cache`, `not_found`): `rt_fetch.py` shows a user `fetch(ctx, next)` that calls `steps.pages` after its own `steps.middleware` and adds a header, and one that skips `steps.actions`.
- [ ] Remove the performance claim from the L72 acceptance test and tick: `check-extras-sync.sh` green is the only check.
- [x] Report all failing action fields (FRAMEWORK_BUGS #24): `demo_actions.py` 11/11 with several bad fields equal to Astro `fieldErrors`. (cca033d action_validated; f17a264: 10/10 non-browser, Chromium check in the visual phase)
- [x] Re-run `demo_cache.py` and tick L123 if 4/4. (f17a264: 3/3 non-browser, Chromium button in the visual phase; L123 ticked since b024d57)
- [ ] `bloodstro build --lib` support in rt (`pub fn handle`), no `main`: a second Blood package with a path dep mounts `/app/*` from it (`rt_embed.py` extended).
- [ ] Server-island payload carries slots (`s`) and the island endpoint renders them: `compiler_serverisland.py` adds a default-slot case equal to Astro.

### compiler-agent
- [ ] Compile function-slot bodies to closure arguments of the child component fn: `compiler_slots.py` case where an arg drives `{a.len() > 2 ? ..}` and a loop over an argument equals Astro.
- [ ] Emit page code as `step(n)` chunks with a flush marker after `</head>` (flag-gated): unit test pins the chunk list of a two-chunk page.
- [ ] `server:defer` with default and named slots: `compiler_serverisland.py` 5/5 plus a slot case with `s` in the query, equal to Astro 7.5.3.
- [ ] Tagged island props for Date/Map/Set/URL/BigInt: `_islands_browser.py` (BS_VISUAL) and a compile test that the emitted props string equals Astro's for each type.
- [ ] Named slots into client islands (`<astro-slot name>`): `compile` test equals Astro's HTML; browser check under BS_VISUAL.
- [ ] `transition:animate` animation objects and `transition:persist-props`: `compiler_transition.py` adds both, equal to Astro, 16/16 plus new cases.
- [ ] `<Debug>` through `std.Json`/`std.Show`: `compiler_expr.py` renders a struct, a vec and a number equal to Astro's `<pre class="astro-debug">`.
- [ ] Register `<ResponsiveImage>`, `<ResponsivePicture>`, `<Font>`: `compiler_expr.py` renders each equal to Astro once content's get_image layout and fonts helpers are linked.
- [ ] Missing/secret env name in a template gives a `.bstro` line-mapped error: compile test.
- [ ] Keep `<script type="text/partytown">` and other non-module `type`s verbatim: `build_ecosystem` Partytown check passes.
- [ ] Hook-aware markdown page codegen (calls `render_markdown_hooked(src, config.hooks)` at prerender): `content_hooks` on a page `.md` file adds the external-link attribute and a custom heading id.
- [ ] `.mdoc` with component tags compiles to `.bstro`: `content_markdoc.py` renders a `{% callout %}` mapped to a Blood component equal to Astro.
- [ ] gen.blood: copy `_fw/loaders`, add http caps and `http.Client.Host`; mount `imgsvc.respond` at `/_bs/image`: `content_images.py` fetches a resized image, a disallowed host gives 403.
- [ ] Pin generated line count for the demo within the lead's `perf.sh` budget: unit test (lead supplies the number).
- [ ] Support `bloodstro build --lib`: package emitted under `.bloodstro/gen` builds as a path dep.

### content-agent
- [ ] Mount-ready `imgsvc.respond` plus remote fetch via `http.Client`: `content_images.py` remote image within the allowlist returns a resized image, outside it returns 403.
- [ ] `get_image` `noop` service and `inferSize` (via `image.probe`): `content_images.py` shape equals Astro's `getImage` result for both.
- [ ] Lossy WebP encoder (intra-only VP8, or optional `cwebp`): decoded output of a 800x533 photo is within PSNR 30 dB and smaller than the JPEG q80 file.
- [ ] Downloaded font providers at build (google, fontsource) with cache: `content_fonts.py` against a local `http.server` fixture checks `@font-face`, preload link, `size-adjust`.
- [ ] WOFF and WOFF2 metric extraction (head/hhea/OS2/cmap/hmtx): `content_fonts.py` fallback face for a woff2 family equals Astro's `size-adjust`.
- [ ] `remarkPluginFrontmatter` through `MarkdownHooks.frontmatter`: `content_data.py` 11/11.
- [ ] Shiki notation transformers and `excludeLangs` via flags: `content_highlight.py` adds `[!code ++]`, `[!code --]`, `{1,3}` highlight, excluded lang; goldens from `@shikijs/transformers` installed in astro-compare.
- [ ] Markdoc functions and `{% table %}`: `content_markdoc.py` 10/10 plus two new goldens.
- [ ] `ctx.watcher` through `pkg/watch` in dev: `content_loader.py` dev check — editing the source file updates one entry.
- [ ] HTTP loaders usable from a site: a site build uses each loader shape against a local fixture server.

### platform-agent
- [x] (06cbe02) Re-run `build_config.py`, `build_integrations.py`, `build_deploy.py` on HEAD, tick L112/L113/L114/L116/L117 with the new counts.
- [x] (f01073e) Evaluate configs by running a runner binary when a non-literal value appears: `build_config.py` case with `let base = "x"; Config { site: base }` and an env read gives the evaluated value.
- [x] (2ff594b, 8c171f7) Per-page `before-hydration` (only on pages with islands) and chaining several `addMiddleware`: `build_integrations.py` two middleware, one page without an island.
- [x] (6543140) `page-ssr` scripts emitted on every page: `build_ecosystem` hooks case shows the script, no refusal message.
- [x] (0124c36) `add tailwind` (writes sample CSS, checks `tailwindcss` binary) and `add markdoc` (built-in message): `build_deploy.py` new project builds with Tailwind CSS when the binary exists, skips cleanly otherwise.
- [x] (c38bab3; Astro writes no _routes.json for static, checked) `_routes.json` for cloudflare static; Vercel `trailingSlash` mapping: `build_deploy.py` parses both.
- [x] (c38bab3) Make `build_deploy.py` skip the docker image build explicitly when no daemon: reports SKIP, not pass.
- [ ] Island runtime: `<astro-slot>` element and tagged props decoder: `_islands_browser.py` round-trips a Date, a Map, a Set, a BigInt, a URL.

### build-agent
- [ ] Solid islands server-rendered through the node worker with `hydratable: true`: `ONLY=build_frameworks` Solid HTML equals an Astro + @astrojs/solid twin, hydration without errors (BS_VISUAL).
- [ ] Apply `islands/patches/platform-one-wasm.py` or give the reason: `perf.sh cold` shows the island build share below 2 s CPU for the 6 demo islands. Status (build-agent): platform-agent removed the one-wasm patch (d49e3c4) in favour of per-page modules; their islands.blood part is applied in 16a0a72 (with wasm-slim), and the gen.blood part is waiting on compiler-agent. Measured before it: islands take 2.80 s CPU in blood across 5 wasm builds (the first, 1.06 s, includes a full re-stage). The target is not met yet; re-measure once gen.blood calls build_page_modules.
- [ ] Cold build CPU: content_store as data and dev strings file (REQUESTS, build-agent asks): `perf.sh cold` demo CPU drops below 10 s, memory unchanged.
- [ ] Dev loader watcher wiring with content-agent: `bloodstro dev` rebuilds the changed entry only.

### db-agent
- [x] Re-run `db_local` and `db_build` on HEAD, tick L185 if 7/7 and 5/5. (clean HEAD 892ef64, unpatched CLI: db_local 5/5 (the area has 5 checks), db_build 5/5)
- [x] Re-run `db_query` and `query_tests.blood` on HEAD, tick L186 or file the exact failing check. (clean HEAD 892ef64: db_query 2/2, unit 23/23)

### demo-agent
- [x] Re-run `demo_actions.py` after rt's field-error fix: 11/11. (f17a264: 10/10 + browser check gated)
- [x] Re-run `demo_cache.py` after rt's check: 4/4. (f17a264: 3/3 + browser check gated)

### compare-agent / design-agent
- nothing.

## 3. Class counts

41 plan lines (40 `[~]` plus L146), each counted once in its primary class. L39 mixes C (mount, remote fetch) and B (lossy WebP) and is counted B.

| Class | Lines | Count |
|---|---|---|
| A | L43 (memory half; the CPU half is C) | 1 |
| B | L10, L25, L36, L39, L40, L60, L69, L78, L93, L97, L111, L146, L158, L169 | 14 |
| C | L72, L75, L82, L83, L84, L85, L86, L90, L94, L95, L96, L112, L113, L114, L116, L117, L121, L123, L138, L149, L151, L154, L159, L160, L185, L186 | 26 |

## 4. Class A: upstream asks

1. **Build memory floor (L43).** Blood 0.0.19 makes a new top-level declaration in an existing package fall back to `fallback_full_stage` (compiler/drive/session/execute.blood:385-388), so a site's first compile always re-stages every package (+285-309 MB). Smallest ask: incremental staging of *added* declarations, i.e. let `checkout_edit` accept an added `pub fn`/new file in a package whose other declarations are unchanged.
2. **`needs` on function-pointer/closure types (GAPS rt middleware).** Steps passed to `sequence2..5` cannot read `std.sys.Clock`/`Fs`/`Random`. Smallest ask: allow a `needs { ... }` row on `fn(...)` and closure parameter types, checked at the call site. Workaround today (outside the [~] list): rt snapshots time/random into `Ctx` before the chain.
3. No other `[~]` item is a true limit. The three limits that GAPS states as "Blood cannot" and are accurate but do not block an item: stored closures (item 8 and 2 use plain functions / closure arguments), catching traps (supervisor restarts), and mutable globals (`std.hot` boxes).

## 5. GAPS.md entries with no `[~]` line

| Entry | Claim | Class | Note |
|---|---|---|---|
| content: no TextMate/tree-sitter highlighter | "Blood has no package for it" | B | `pkg/tree_sitter` is a GLR runtime plus query engine for `.bstb` tables; grammars must be generated offline (tree-sitter CLI, optional). `pkg/regex` has a PCRE engine usable for a TextMate engine. No Shiki-accuracy item is listed in the plan. |
| content: no string concat | true | n/a | `Bytes` and `"$x"` work. |
| extras: brotli encoder 24% larger than `brotli -q 11`, no AVIF | pkg lacks encoders | B | Context modeling and the static dictionary can be written in extras; AVIF via optional `avifenc`. |
| extras: `.mdx` expressions must be Blood | design | n/a | |
| core: no mutable global, can't cache typed content across requests | claim too strong | B | `std.hot` boxes give process-wide state (std/hot.blood:1-30). |
| core: trap in on-demand page ends the shard | true (no catch) | A (limit) | Workaround: supervisor (already in). Upstream ask only if wanted: a catchable trap boundary around a handler. |
| tailwind `add` refused | stale | C | See item 32. |
| astro:env missing secret not thrown | Blood accessors cannot throw | B | Make the page return 500 when `ctx.env_str` hits a missing secret (rt `x_env.blood`), as Astro does. |
| actions 204 Content-Type | http package always writes one | A (minor) | Upstream ask: allow `ResponseWriter` to omit `Content-Type`. Cosmetic. |
| ctx.status_text | http writes standard reason phrase | A (minor) | Upstream ask: a status-text override on the response writer. Cosmetic. |
| `.md` page `{x}` braces, define:vars, etc. | bugs | C | Tracked in REQUESTS. |

## 6. Counts and top-10

**Counts: A 1, B 14, C 26 (41 plan lines, L146 included).**

Ten items whose completion gains the most user-visible parity (feature visible in an Astro site that Bloodstro currently lacks or has stale):

1. Re-verify and tick the platform patches (L112, L113, L114, L116, L117, L151): config keys, integrations, adapters and `add` are largely landed per REQUESTS but still counted partial.
2. Streaming SSR (L10, L60): the only user-visible runtime behaviour Astro has and Bloodstro lacks.
3. Astro DB tick-off and `db_query` re-run (L185, L186): a whole feature area.
4. Image service mount, remote images, `noop`/`inferSize`, `Responsive*` tags (L39, L95, L96, L85): `<Image>` and remote images are everyday Astro.
5. Fonts API downloaded providers (L40, L97): the default Astro fonts story.
6. Markdown hooks for page `.md` (L36, L93): remark/rehype plugins are the most common markdown customisation.
7. Function slots with args (L25, L78): component library compatibility.
8. HTTP loaders usable from a site (L160) plus `ctx.watcher` (L159): content loaders are Astro's content layer.
9. Config evaluation (L111): real configs compute values.
10. Island props types and named slots (L82), then server:defer slots (L75).

Next candidates: Shiki transformers (L94), Markdoc component mapping (L158), embeddable handler (L169), Solid SSR (L146).
