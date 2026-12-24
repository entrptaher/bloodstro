# Bloodstro

An [Astro](https://astro.build)-style web framework written in [Blood](https://github.com/anomalyco/blood), a pre-alpha systems language that compiles to native code and WebAssembly.

Pages are server-rendered HTML. Interactive parts are islands written in Blood and compiled to wasm. A site builds to static files, or to one native server binary.

> **Status: pre-alpha, work in progress.** Blood itself has no backward compatibility before 1.0, and its TLS and crypto are unaudited. Do not use either in production. [`bloodstro/STATUS.md`](bloodstro/STATUS.md) lists what works, with the command that proves each item. [`bloodstro/GAPS.md`](bloodstro/GAPS.md) lists known gaps and Blood limitations.

## What it looks like

A `.bstro` component has a Blood frontmatter block and an HTML template:

```
---
import Layout from "../layouts/Base.bstro"
import Counter from "../islands/Counter.bstro"
let title = "Hello"
---
<Layout title={title}>
  <h1>{title}</h1>
  <Counter client:visible start={0} />
  <style>h1 { color: rebeccapurple }</style>
</Layout>
```

`{expr}` is HTML-escaped by default, and `<style>` is scoped to the component. `client:*` marks a component as a wasm island.

## Features

These were verified by `bloodstro/cli/fixtures/e2e.sh` and the demo's tests. See `STATUS.md` for the full list and its current state.

- **Routing:**
  - File-based routes: `[slug]`, `[...rest]`, `get_static_paths`, pagination.
  - Redirects, a custom 404 page, endpoints and middleware.
- **Components:**
  - Props, default and named slots with fallback, and layouts.
  - Directives: `class:list`, `set:html`, `define:vars` and `is:global`.
  - Scoped CSS emitted as one fingerprinted stylesheet per page, and hoisted, deduplicated scripts.
- **Content:**
  - Markdown, with GFM, heading ids, a table of contents and build-time syntax highlighting.
  - Typed frontmatter, content collections, MDX pages, RSS and sitemap.
- **Islands:** `client:load`, `client:idle`, `client:visible`, `client:media` and `client:only`. Hydration adopts the server-rendered DOM nodes instead of re-creating them.
- **Output:**
  - Static: `dist/` with precompressed `.br` and `.gz` files.
  - Server: a single native binary that serves with ETag, 304, HEAD, immutable caching for `/_bs/` assets, and br/gz negotiation.
- **Dev:** `bloodstro dev` rebuilds incrementally, restarts the server, and reloads the browser over SSE. There is no HMR.
- **Extras** (`bloodstro/extras`):
  - Image optimization.
  - View-transitions client router and prefetch.
  - i18n and typed env.
  - CSP and security headers, an HTML minifier, and gzip and brotli encoders.
  - Some of these are not yet wired into the build.
- **Editor** (`bloodstro/editor`): a TextMate grammar, a VS Code extension, and a small LSP server.

## Repository layout

| Path | Contents |
|---|---|
| [`bloodstro/rt`](bloodstro/rt) | Runtime: request context, router, server, static assets, prerender ([README](bloodstro/rt/README.md)) |
| [`bloodstro/cli`](bloodstro/cli) | The `bloodstro` command and the `.bstro` compiler. `cli/fixtures` holds the end-to-end test site |
| [`bloodstro/content`](bloodstro/content) | Markdown, frontmatter, collections, highlighting, MDX, RSS and sitemap ([README](bloodstro/content/README.md)) |
| [`bloodstro/islands`](bloodstro/islands) | Island SSR markup, browser loader, wasm ABI and client library ([README](bloodstro/islands/README.md)) |
| [`bloodstro/extras`](bloodstro/extras) | Images, client router, prefetch, i18n, env, security, minify and compression ([README](bloodstro/extras/README.md)) |
| [`bloodstro/editor`](bloodstro/editor) | Grammar, VS Code extension and LSP |
| [`bloodstro/docs`](bloodstro/docs) | User documentation. Every snippet is executed by `docs/check.sh` |
| [`bloodstro/conformance`](bloodstro/conformance) | Black-box tests of Astro behaviors against the built CLI |
| [`bloodstro-demo`](bloodstro-demo) | "Field Notes", a blog demo built with Bloodstro ([README](bloodstro-demo/README.md)) |
| [`astro-compare`](astro-compare) | The same site built with Astro 7.5.3, for comparison |
| [`bench`](bench) | Benchmark harness and results ([README](bench/README.md), [results](bench/RESULTS.md)) |
| [`CONTRACT.md`](CONTRACT.md) | The design contract between the packages |

## Getting started

Requirements:
- Linux x86-64 (Haswell or newer) or macOS on Apple Silicon.
- Clang 16+.
- `wasm-ld` for islands (on Ubuntu, `apt install clang lld`).
- Python 3 and Node only for the test and benchmark scripts.

```bash
# 1. Install Blood (read the script first; it verifies SHA-256 checksums)
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
sh install.sh
export PATH="$HOME/.blood/bin:$PATH"

# 2. Build the CLI
bash bloodstro/cli/scripts/build.sh          # -> bloodstro/cli/out/bloodstro

# 3. Create and run a site
bloodstro/cli/out/bloodstro new mysite
cd mysite
../bloodstro/cli/out/bloodstro dev          # or: build, preview, check
```

Commands: `bloodstro new | dev | build [--output static|server] | preview | check`.

### Tests

```bash
bash bloodstro/cli/scripts/test.sh            # compiler/runtime unit tests + end-to-end fixture
(cd bloodstro/islands && blood test)           # islands native tests
bash bloodstro/islands/test/browser/run.sh     # headless Chromium island tests
bash bloodstro/conformance/run.sh              # Astro-behavior conformance suite
bash bloodstro/docs/check.sh                   # run every documentation snippet
```

## Compared with Astro

The same site, with the same URLs and identical content files, is built twice:
- `bloodstro-demo/` with Bloodstro.
- `astro-compare/` with Astro 7.5.3.

`bench/` measures both on one machine. The full tables with commands and machine details are in [`bench/RESULTS.md`](bench/RESULTS.md).

> The benchmark harness is being reworked for fairness: identical nginx config, repeated runs with ranges, true cold caches, and proof that SSR pages render per request. Treat the numbers below as provisional until `bench/final.sh` has been run.

Observed so far (6 vCPU Haswell VM):

| | Bloodstro | Astro 7.5.3 |
|---|---|---|
| Rebuild after editing one post (static) | 0.87 s | 2.28 s |
| Cold build, empty caches | 13.1 s | 2.9 s |
| SSR deploy size | 2.4 MB, one binary | 127 MB with `node_modules` |
| SSR server memory (peak under load) | 7 MB | 343 MB |
| Home page weight, brotli (HTML + CSS + JS + wasm) | 7.3 KB | 2.2 KB |

Astro is ahead on cold build time and page weight. Each Blood island is a wasm module of about 4–7 KB brotli. Astro's equivalent islands are a few hundred bytes of JS.

## License

MIT, see [LICENSE](LICENSE). Blood itself is separately MIT licensed by its authors.
