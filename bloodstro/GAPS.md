# Known gaps and limitations

What Bloodstro does not do, or does differently from Astro 7.5.3, and which of those come from Blood itself.
The feature-by-feature state is in [../docs/guides/parity.md](../docs/guides/parity.md); the build time and
memory measurements behind the build section are in [cli/BUILD_PERF.md](cli/BUILD_PERF.md).

## Language and toolchain

- Blood has no mutable global. Island state lives in `std.hot` boxes, and typed content entries cannot be
  cached across requests: the build-time content store is a data file the binary reads, and frontmatter JSON
  is decoded into `T` on every call.
- Blood cannot catch traps. A panic in an on-demand page ends the worker process that served it; the
  supervisor restarts worker shards, and the request that trapped gets a reset connection rather than a 500.
- Closures cannot be stored or returned, and fn-pointer and closure types cannot declare `needs`. This is
  what limits function slots, middleware steps and the `astro/fetch` steps (see below).
- Blood resolves a method `T.f` only when it is declared in `T`'s own package, so generated site code cannot
  add `StaticPath.with_prop` or `Ctx.prop` to rt types (`dot_call` is refused). `getStaticPaths` props go
  through the two rt functions instead.
- Blood has no string concatenation operator; builders use `std.bytes.Bytes` and `"$x"` interpolation.
- A `str` helper that takes one `str` and returns `str` is borrow-tied to its argument, so callers clone
  slices first. Test bodies cannot return early while holding a linear `TempDir`; they use
  `defer std.r#test.TempDir.close_quiet(move t)`.
- `std.json.Bad` reports only the innermost field name, with no dotted path and no byte-to-line map, so
  `ContentError` finds its line by searching the YAML for the top-level key. A nested-field error points at
  the nested field with the line of its parent key or the fence.
- A store accepts only the first `--store-branch` that uses it, so two projects cannot share one store
  (`this store belongs to another branch`). `bloodstro check` uses `<project>/.bloodstro/check-store`, and
  `docs/check.py` reuses one project path with a private store.
- `blood test` refuses a whole workspace run while a member has an empty `src` dir (`matched no files`), and
  at the workspace root while `extras` is a member whose `package.lock` lacks `image` (`dep has no locked
  entry`). Use `cli/scripts/test.sh`, or a package's `scripts/standalone.sh`.
- A `Dep { source: .Path }` needs a workspace that holds both packages, so `content/bench` and
  `islands/client` build in workspaces of their own. Symlinked `src` directories are refused by the store
  (`package path is a real directory`), so tooling copies instead.
- `blood check` and `blood test` run from a sub-package directory leave a `.blood/` store dir there;
  `islands/.gitignore` ignores them.

## Build time and memory

- **Incremental staging falls back to a full compile when declarations or the layout change.** A new
  top-level declaration re-stages every package: a new `pub fn` in an existing file leaves the bind pending,
  and a new file makes `blood build` return early on a changed layout. Mapping generated files onto fixed
  slot names therefore does not help, and a site's first build always re-stages. The upstream ask is to admit
  added declarations and added files incrementally under `blood build`.
- **Emit holds the whole closed program, so peak RSS stays high.** A compile with no staging fallback at all
  (one string literal edited) still peaks around 700 MB, because `emit` grows by about 525 MB and
  `emit_build_fn_shards` receives the whole `ClosedBundle`. The memory floor is emit, not staging: fixing
  staging alone would save about 1.6 s CPU and at most about 20 MB of the cold peak. The upstream ask is to
  bound emit memory by the shards being emitted.
- A cold build of the demo site peaks at about 940 MB against a 450 MB target. `BLOOD_JOBS`,
  `BLOOD_THREADS`, `BLOOD_QUERY_CACHE_MB` and `BLOOD_WORKERS` move it only between 507 and 563 MB, so the
  remaining memory is the size of the program Blood holds (generated site, rt, content, islands and the
  `http` package), not parallelism.
- A warm rebuild costs about 0.46 s when nothing changed, 0.19 s for a comment-only change and 1.06 s for a
  change in one page's static markup, because that markup is a string literal in compiled code. `bloodstro
  dev` writes static markup to `<cacheDir>/strings/<unit>.txt` so a text-only edit skips `blood build`;
  production builds keep the literals, since the server binary must not depend on the project's cache
  directory.
- An already built dependency costs nothing extra only for body edits: any added declaration re-stages every
  package it declares, whether or not its code is reached.

## The `.bstro` compiler

- **Function slots.** Blood cannot store closures, so a slot body is rendered once with argument markers and
  `slots.render(name, [args])` substitutes the HTML-escaped arguments. Arguments are `str` and can be written
  as values (`{a}`, `class={a}`) but cannot drive expressions in the slot body (no comparisons, no loops over
  an argument). Interpolation matches Astro's output.
- **Script bundling.** `<script lang="ts">` and imported `.ts` modules shell out to esbuild (`ESBUILD` or
  `PATH`); a TypeScript type stripper is not practical in Blood. Plain JS needs no tool. A script with local
  imports cannot use top-level `await`, because modules are wrapped in functions; a script without imports
  can.
- `define:vars` on `<style>` writes custom properties on `:root`, not on the element as Astro does.
- `compress_html: false` (Astro `compressHTML: false`) still compresses template text like the default
  `jsx` mode, because codegen compresses text at generation time, before the config is known.
  `compressHTML: true` (`html` mode) is not offered.
- `rt/src/minify.blood` is a copy of `extras/src/minify.blood` with the namespace rewritten, because rt
  cannot depend on extras. The other shared helpers are generated by `rt/scripts/sync-extras.sh`, and
  `rt/scripts/check-extras-sync.sh` fails when the copies drift.

## Routing, rendering and the request context

- **Streaming.** On-demand pages flush through `</head>` before slow body work. Text GET endpoints can
  send a prefix, intermediate writes and a final chunk with [the streaming API](rt/README.md#stream-a-text-endpoint).
  Page templates have no automatic flush at each body suspension. Binary streaming and backpressure are
  still missing. Middleware, prerendering and HEAD requests buffer the response.
- **Context.** `ctx.status_text` is kept on the context only; the status line always carries the standard
  reason phrase. `ctx.generator()` is `Bloodstro v<version>`. `ctx.route_pattern` is empty for pages served
  through the ordered dynamic catch-all when one segment mixes params.
- **Middleware steps.** A step passed to `sequence2..5` cannot declare `needs`, so it cannot read
  `std.sys.Clock`, `Fs` or `Random`; `on_request` itself may declare `needs` and can time or log around the
  whole chain. Astro steps are async functions with full access.
- **Fetch steps.** `src/fetch.blood` `pub fn fetch(mut ctx, next)` wraps the whole pipeline. The separate
  `astro/fetch` steps (`trailingSlash`, `redirects`, `sessions`, `middleware`, `actions`, `pages`, `i18n`,
  `cache`, `notFound`) are not offered, because the generated pipeline cannot hand user code a set of step
  values to recombine.
- **Embedding.** A site can be mounted inside an outer Blood `http` handler compiled into the same binary
  (`src/server.blood`), but a separately built host program cannot import a site: a site is generated code
  under `.bloodstro/gen`, not a package another project can depend on.
- **Actions.** An empty action result answers 204 with `Content-Type: text/plain; charset=utf-8`; Astro sends
  no `Content-Type`, because the Blood `http` package writes one on every response. Status and empty body
  match.
- **Env.** Direct literal template reads of missing or secret fields are compile errors for static schemas.
  Computed names and indirect reads can bypass the static check. Production requests that read a missing
  or invalid required secret through a typed accessor return HTTP 500 at response finalization. The handler
  can still run to completion. Check the returned option before performing side effects.
- `bloodstro preview` leaves its `dist/server` child running when only the parent process is killed.

## Content: Markdown, MDX, highlighting, collections

- `pkg/md` has no footnotes, smart punctuation, unique heading ids, external-link attributes or code
  highlighting. `content/src/markdown.blood` adds them as one HTML post-pass over `md.to_html_with(gfm)`.
- Raw HTML in Markdown is escaped by default, where Astro passes it through; `MarkdownOptions.allow_html`
  restores Astro's behavior. Dangerous URL schemes (`javascript:`) are refused in both modes.
- Highlighting is a set of line lexers, not TextMate grammars: `pkg/syntax` covers ten languages and
  `content/src/lex.blood` adds CSS/SCSS, HTML/XML, YAML, TOML/INI, Markdown, Go, Java, C#, Kotlin and Swift.
  Names and types that a TextMate grammar scopes by context (a `const` binding, TypeScript types) differ
  from Shiki. Blood has no grammar engine to fix this: `pkg/tree_sitter` holds a parser core with no
  grammars and no highlighter.
- Shiki transformers for notation diff and highlight, and `excludeLangs`, are `MarkdownOptions` flags; other
  transformers (focus, error level, word highlight) are not.
- MDX expressions and `export const` reach the `.bstro` compiler verbatim and must be Blood. JavaScript-only
  constructs (arrow functions, object literals, `export function`) are not translated.
- `mdx_to_bstro` assumes a compiler contract: `import X from "p.bstro"` lines, `let fm_<key>` and
  `let frontmatter_json: str = r#".."#` in the frontmatter block, `{"{"}` string-literal expressions in
  markup, and a layout component named `MdLayout` that receives `frontmatter_json`, `title` and
  `description`.
- **Markdown hooks.** Direct `.md` pages run the config's `markdown_hooks()` in the generated site.
  Source, HTML and heading ID hooks affect rendering. Frontmatter hooks update layout metadata and
  existing title and description props. Collection loaders use `Loader.hooks`. Direct `.mdx` pages
  still compile inside the CLI before the site's config functions are available.
- TOML frontmatter (`+++`) and TOML data files are parsed by `content/src/toml.blood`, a purpose-built
  converter, because adding `pkg/toml` needs a new lockfile entry and a network fetch.
- **Markdoc.** Collection tags support HTML elements, Blood functions and pure `src/markdoc/*.bstro`
  templates via `markdoc.config.blood`. Template components receive `MarkdocProps` and a default
  slot. Request context, imported components and page-level styles, scripts and islands are
  unavailable. Markdoc expressions support the built-in functions (`equals`, `and`, `or`, `not`,
  `default`). Custom expression functions remain unsupported.

## Islands

- `client/` is not `src/client/`: a wasm module may only contain one package's exports, and `src/` is
  compiled natively by the SSR package, which must not link wasm imports.
- An `extern service` can only be provided in a package that itself declares `ffi` (the `.Ffi` cap; `.Unsafe`
  is not grantable), so every island's wasm entry package declares `ffi: Ffi { symbols: ["bs_*"] }` and wraps
  each export in `provide { bsclient.Sys }`.
- `common: Link { ld_flags: ["--allow-undefined"] }` also applies to native test links, which clang rejects,
  so an island is two packages: `islands/examples/<n>` (logic and native tests) and
  `islands/examples/<n>/wasm` (exports and the link flag).
- Traits cannot declare `needs`, so island code never calls the DOM: the `Island` trait records operations
  into a `Ctx` byte stream that the runtime flushes through the single `bs_flush` import. Reads
  (`localStorage`, `matchMedia`, an input's value, `fetch`) are therefore asynchronous events.
- `blood test` cannot run extern-service code natively, so islands are tested against `bsclient.MemDoc`, a
  Blood interpreter of the same op stream, and for real in Chromium.
- A package that depends on `bloodstro.islands` must repeat the http caps in its `Dep`, or the manifest
  check refuses it.
- Island wasm output differs byte for byte between identical builds (same size, different hash), so the CLI
  keys its wasm cache on a digest of the island and client sources, not on the compiler's output.
- `--lto full` is a usage error for wasm32 and `--lto thin` produces output identical to no LTO, so island
  builds use `--opt z` and `wasm-opt -Oz` (`islands/tools/build.sh`).
- Props are flat JSON in an attribute: `Date`, `Map`, `Set`, `URL` and `BigInt` have no Blood value type.
  Named slots into client islands need a slot element in the islands runtime, which does not exist, so
  `<C client:load>` with children is not supported.
- **`server:defer`.** Props are flat JSON decoded into the component's `Props` (`@derive(std.Json)` is added
  to it), so a prop type must be JSON-able. A call that omits a required field is a 400 from the island
  endpoint at request time, not a compile error. Only `slot="fallback"` content is accepted; default and
  named slots are an error. Static output with a server island fails the build, so the page must be on
  demand.
- **`transition:animate`.** `"fade"`, `"slide"`, `"none"`, `"initial"` and `fade({ duration })` /
  `slide({ duration })` match Astro. Arbitrary animation objects (`{ forwards: { old: {...}, new: {...} } }`)
  and `transition:persist-props` are not supported: the persisted element is kept as a whole, so its props
  are never replaced.
- Browser tests use Python Playwright (no Node); esbuild (from `npx` or `$ESBUILD`) is the only Node tool and
  only minifies the loader.

## Extras: images, compression, fonts, CSS

- `pkg/brotli` and `std.compress.gzip` decode only, so extras writes its own gzip framing over std deflate
  and encodes brotli with the vendored `brotli_encode` (level 11, 4 MiB window). That encoder comes within
  0.3% of `brotli -q 11` on the demo's text files, at about 2.1 s for them, which is build time only. The
  previous in-package encoder (`brotli_with`, kept for its tests) is about 20% larger, and neither uses
  context modeling or the static dictionary.
- `pkg/image` has no AVIF and no lossy WebP encoder. Extras ships a lossy VP8 encoder
  (`extras/src/imgwebp.blood`: DC prediction and one key frame, no segments, larger files than libwebp at
  equal quality) and runs the optional external `avifenc` for AVIF (`BLOODSTRO_AVIFENC` or `PATH`), falling
  back to lossy WebP with a warning. EXIF orientation is applied before resizing.
- The image service and the font providers are library functions: `imgsvc.respond` and
  `bloodstro.loaders.images.respond_with_fetch` (remote hrefs over `pkg/http`, TLS included) are not mounted
  at `/_bs/image` for a site, and `bloodstro.loaders.fonts.google` / `fontsource` need an `http.Client` at
  build time, which sites do not wire yet. TTF/OTF/WOFF/WOFF2 metrics are read for fallbacks; weight and
  style are not inferred from the file, and family and file hashes differ from Astro's xxhash ids.
- The client router cannot be tested with Blood's own test runner; its browser tests use a Python
  `http.server` fixture site (`extras/test/browser/run.py`), not a Blood server.
- Tailwind CSS byte parity needs the optional standalone `lightningcss` binary (`$LIGHTNINGCSS` or `PATH`):
  Astro's CSS gets a second Lightning CSS minify in Vite with no browser targets, which drops copies such as
  `-webkit-text-decoration` and writes `(width>=40rem)`, and `cli/src/tailwind.blood` runs that pass when the
  binary exists. Without it the Tailwind binary's own targets stay. This is not a Blood limit: Lightning CSS
  is a Rust library with no Blood port.

## Integrations and deployment adapters

- Hooks the CLI runs: `config:setup`, `route:setup`, `routes:resolved`, `config:done`, `server:setup`,
  `server:start`, `server:done` (dev), `build:start`, `build:setup`, `build:ssr`, `build:generated`,
  `build:done`. An integration is a Blood module under `<root>/integrations/`, listed in the config; the CLI
  compiles the listed modules with a generated `main` into a runner binary in `<cacheDir>/integ` and runs it
  once per hook. Only `config:setup` may inject (routes, scripts, middleware).
- `inject_script('page-ssr')` runs stylesheet imports only (`import "<file>.css"`); anything else fails the
  build, because a Bloodstro page is compiled Blood with no per-page server module.
- `update_config` rewrites the config literal text and the build compiles the changed copy, so only keys
  that are literal fields can change.
- `add_renderer` is recorded in Astro's order (`astro:jsx` last) but does not install a renderer: UI
  framework islands are bundled by the CLI itself.
- `add_middleware` merges the integrations' middleware and the project's `src/middleware.blood` into one
  chain in Astro's order (`pre` integrations, the project, `post` integrations), up to five handlers.
- `before-hydration` scripts are written as one module asset for the islands loader, so they run on island
  pages only.
- `add tailwind` is supported through the Tailwind CLI; `add markdoc` is refused (there is no Markdoc
  renderer without Node) and `add mdx` / `add rss` only explain that they are built in.
- `_routes.json` is not emitted for Cloudflare, since static output has no worker. The Vercel adapter writes
  static output only, and `trailing_slash` other than `ignore` is not mapped to Vercel's option. Partytown
  `lib` and `resolveUrl` are not configurable (forward list only).
- **Framework islands** (`cli/src/fwbundle.blood`, `cli/src/ssr.blood`): Solid islands are `client:only`,
  because server rendering needs solid's hydration markers and a plain bundle does not produce them; Vue
  components cannot be single-file components; and islands on pages rendered on demand are mounted on the
  client, while prerendered pages get node-rendered HTML.

## Configuration and the CLI

- The CLI does not run `bloodstro.config.blood`: it reads the file with a Blood-aware tokenizer (comments,
  strings, raw strings, nested braces, top-level `const` names) and evaluates non-literal values by
  compiling `config()`. Running the config for every field would need a compile-and-run step before
  generation, which doubles the cold build cost.
- `build_assets` renames the fingerprinted directory for CSS, scripts, islands and imported assets, but the
  image optimizer (`/_bs/img` in `builtins.blood`) and rt's immutable `Cache-Control` rule still use `_bs`,
  and `assets_prefix` is not applied to optimized images either. `cache_dir` does not move
  `.bloodstro/config-path` or the `--silent` / `--timings` run flags, which are read before the config is
  known.
- `http.App` layers are not `Shareable` and layers can only be provided at `main`, so threads cannot share
  one app across reactors. The server runs worker processes instead: a supervisor owns the listening socket
  and runs no page code, and each worker inherits that socket (`--shards N`, else the CPU count, at most 8,
  one under `--dev`; see `rt/src/supervisor.blood`).
- `pkg/http` has no pause-accept API and no borrowed response body. Bloodstro works around the first by
  replacing a worker's listener descriptor with `dup2` (`rt/src/quiet.blood`) so the old worker stops
  accepting before it drains; upstream, a connection accepted in the same loop turn should not count as idle
  keep-alive. The second stays an upstream ask: a static file costs two full copies per request, but
  removing one of them alone measured below the bar for vendoring a patched `pkg/http`.

## Tooling: editor, docs, tests

- The VS Code client (`editor/src/client.js`) is packaged but not exercised in a real VS Code; there is no
  formatter, and diagnostics run only on open and save.
- `docs/check.py` executes the snippets in `docs/**/*.md` and `bloodstro/README.md` against one project path
  and a private store, because a store belongs to the first branch that uses it.
