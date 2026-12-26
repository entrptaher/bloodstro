<p align="center">
  <img src="design/img/hero.svg" width="900" alt="Bloodstro: an Astro-style framework for Blood. Islands, SSR, wasm, one binary.">
</p>

<p align="center">
  <a href="#features"><img src="design/img/nav-features.svg" alt="features" height="34"></a>
  <a href="#get-started"><img src="design/img/nav-start.svg" alt="get started" height="34"></a>
  <a href="#really-fast"><img src="design/img/nav-fast.svg" alt="really fast" height="34"></a>
  <a href="#layout"><img src="design/img/nav-layout.svg" alt="layout" height="34"></a>
  <a href="#license"><img src="design/img/nav-license.svg" alt="license" height="34"></a>
</p>

an [Astro](https://astro.build)-style web framework written in [Blood](https://github.com/anomalyco/blood), a pre-alpha systems language that compiles to native code and WebAssembly.

pages are server-rendered html. the interactive bits are islands written in Blood and compiled to wasm. a site builds to static files, or to one native server binary.

> **status: pre-alpha, work in progress.** Blood itself has no backward compatibility before 1.0, and its TLS and crypto are unaudited. do not use either in production. [`bloodstro/STATUS.md`](bloodstro/STATUS.md) lists what works, with the command that proves each item. [`bloodstro/GAPS.md`](bloodstro/GAPS.md) lists known gaps and Blood limitations.

<img src="design/img/drip.svg" width="100%" alt="">

## what it looks like

a `.bstro` component is a Blood frontmatter block plus an html template:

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

`{expr}` is html-escaped by default, and `<style>` is scoped to the component. `client:*` turns a component into a wasm island.

here is the same site built twice, once with Bloodstro and once with Astro. same urls, same content files. spot the difference (the weight table below is where it shows).

<p align="center">
  <img src="design/shots/home-1280.webp" width="900" alt="Home page, Bloodstro on the left, Astro on the right, 1280 px wide">
</p>

<details>
<summary><b>more screenshots</b>: blog post, search, mobile (390 px)</summary>
<br>
<p align="center">
  <img src="design/shots/post-1280.webp" width="900" alt="Blog post, Bloodstro vs Astro, 1280 px"><br>
  <img src="design/shots/search-1280.webp" width="900" alt="Search page, Bloodstro vs Astro, 1280 px"><br>
  <img src="design/shots/home-390.webp" width="400" alt="Home page on mobile, Bloodstro vs Astro, 390 px">
  <img src="design/shots/post-390.webp" width="400" alt="Blog post on mobile, Bloodstro vs Astro, 390 px"><br>
  <img src="design/shots/search-390.webp" width="400" alt="Search on mobile, Bloodstro vs Astro, 390 px">
</p>
</details>

islands live (search filtering, counter, theme toggle), and the dev loop (save a file, the browser reloads over SSE):

<p align="center">
  <img src="design/shots/islands.webp" width="440" alt="Animation: typing in search, clicking the counter, toggling the theme">
  <img src="design/shots/dev-loop.webp" width="440" alt="Animation: editing a .bstro file and the page reloading">
</p>

<a name="features"></a>
<img src="design/img/strip-features.svg" width="100%" alt="features">

<p align="center"><img src="design/img/features.svg" width="860" alt="routing, components, content, islands, output, as stamps"></p>

verified by `bloodstro/cli/fixtures/e2e.sh` and the demo's tests. [`STATUS.md`](bloodstro/STATUS.md) has the full list and its current state.

| | |
|---|---|
| **routing** | file-based routes: `[slug]`, `[...rest]`, `get_static_paths`, pagination. redirects, a custom 404 page, endpoints and middleware |
| **components** | props, default and named slots with fallback, layouts. directives `class:list`, `set:html`, `define:vars`, `is:global`. scoped CSS emitted as one fingerprinted stylesheet per page, hoisted and deduplicated scripts |
| **content** | Markdown with GFM, heading ids, a table of contents and build-time syntax highlighting. typed frontmatter, content collections, MDX pages, RSS and sitemap |
| **islands** | `client:load`, `client:idle`, `client:visible`, `client:media`, `client:only`. hydration adopts the server-rendered DOM nodes instead of re-creating them |
| **output** | static: `dist/` with precompressed `.br` and `.gz`. server: a single native binary with ETag, 304, HEAD, immutable caching for `/_bs/` assets, and br/gz negotiation |
| **dev** | `bloodstro dev` rebuilds incrementally, restarts the server and reloads the browser over SSE. CSS-only edits swap stylesheets without a full page reload |
| **editor** | `bloodstro/editor`: a TextMate grammar, a VS Code extension and a small LSP server |

<details>
<summary><b>extras</b> (<code>bloodstro/extras</code>): images, router, i18n, security and more</summary>

- image optimization
- view-transitions client router and prefetch
- i18n and typed env
- CSP and security headers, an html minifier, gzip and brotli encoders

</details>

<a name="get-started"></a>
<img src="design/img/strip-started.svg" width="100%" alt="get started">

you need:
- Linux x86-64 (Haswell or newer), or macOS on Apple Silicon.
- Clang 16+.
- `wasm-ld` for islands (on Ubuntu, `apt install clang lld`).
- Python 3 and Node, only for the test and benchmark scripts.

```bash
# 1. install Blood (read the script first; it verifies SHA-256 checksums)
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
sh install.sh
export PATH="$HOME/.blood/bin:$PATH"

# 2. build the CLI
bash bloodstro/cli/scripts/build.sh          # -> bloodstro/cli/out/bloodstro

# 3. create and run a site
bloodstro/cli/out/bloodstro new mysite
cd mysite
../bloodstro/cli/out/bloodstro dev          # or: build, preview, check
```

commands: `bloodstro new | dev | build [--output static|server] | preview | check`.

<details>
<summary><b>tests</b></summary>

```bash
bash bloodstro/cli/scripts/test.sh            # compiler/runtime unit tests + end-to-end fixture
(cd bloodstro/islands && blood test)           # islands native tests
bash bloodstro/islands/test/browser/run.sh     # headless Chromium island tests
bash bloodstro/conformance/run.sh              # Astro-behavior conformance suite
bash docs/check.sh                   # run every documentation snippet
```

</details>

<a name="really-fast"></a>
<img src="design/img/strip-fast.svg" width="100%" alt="really fast?">

the same site, same urls, identical content files, built twice:
- `bloodstro-demo/` with Bloodstro.
- `astro-compare/` with Astro 7.5.3.

`bench/` measures both on one machine. the full tables, commands and machine details are in [`bench/RESULTS.md`](bench/RESULTS.md). the cards and the table below are generated from `bench/results/*.json` by [`design/gen_bench_svg.py`](design/gen_bench_svg.py). nothing is typed by hand.

> the benchmark harness is being reworked for fairness: identical nginx config, repeated runs with ranges, true cold caches, and proof that SSR pages render per request. treat these numbers as provisional until `bench/final.sh` has been run. 6 vCPU Haswell VM.

Bloodstro wins most rows. it loses the rest, and the cards say so: Astro builds cold faster, uses less memory to build, ships a smaller static `dist/`, and sends a lighter home page. each Blood island is a wasm module, and Astro's equivalent is plain js.

<p align="center">
  <img src="design/img/bench-build.svg" width="900" alt="Benchmark card: build times, Bloodstro vs Astro">
  <img src="design/img/bench-ssr.svg" width="900" alt="Benchmark card: SSR latency, Bloodstro vs Astro">
  <img src="design/img/bench-memory.svg" width="900" alt="Benchmark card: memory, Bloodstro vs Astro">
  <img src="design/img/bench-deploy.svg" width="900" alt="Benchmark card: deploy size, Bloodstro vs Astro">
  <img src="design/img/bench-weight.svg" width="900" alt="Benchmark card: page weight, Bloodstro vs Astro">
</p>

<details>
<summary><b>the same numbers as a table</b></summary>
<br>

<!-- bench:start -->
| | Bloodstro | Astro 7.5.3 | |
|---|---:|---:|---|
| build: cold build, empty caches | 13.1 s | 2.89 s | Astro 4.53× faster |
| build: rebuild, one post edited | 0.87 s | 2.28 s | **2.61× faster** |
| build: rebuild, nothing changed | 0.88 s | 2.03 s | **2.31× faster** |
| ssr: ttfb, median | 1.18 ms | 2.28 ms | **1.93× faster** |
| ssr: latency p50 under load | 36.7 ms | 48.7 ms | **1.33× faster** |
| ssr: latency p99 under load | 45.9 ms | 161 ms | **3.52× faster** |
| memory: ssr server, idle | 6.4 MB | 142 MB | **22.26× leaner** |
| memory: ssr server, under load | 6.9 MB | 343 MB | **49.43× leaner** |
| memory: cold build, peak | 939 MB | 450 MB | Astro 2.09× leaner |
| deploy: ssr deploy, all files | 2.5 MB | 133.4 MB | **53.79× smaller** |
| deploy: ssr dist only | 267.5 KB | 703.3 KB | **2.63× smaller** |
| deploy: static dist | 564.6 KB | 175.2 KB | Astro 3.22× smaller |
| weight: html + css + js + wasm | 13.2 KB | 2.2 KB | Astro 5.98× smaller |
| weight: html alone | 1.8 KB | 1.2 KB | Astro 1.45× smaller |
| weight: requests per page load | 3 | 5 | **1.67× fewer** |
| ssr: requests/s on `/` (higher is better) | 1,721 | 1,231 | **1.40× more** |
<!-- bench:end -->

</details>

<a name="layout"></a>
<img src="design/img/strip-layout.svg" width="100%" alt="repository layout">

| path | contents |
|---|---|
| [`bloodstro/rt`](bloodstro/rt) | runtime: request context, router, server, static assets, prerender ([README](bloodstro/rt/README.md)) |
| [`bloodstro/cli`](bloodstro/cli) | the `bloodstro` command and the `.bstro` compiler. `cli/fixtures` holds the end-to-end test site |
| [`bloodstro/content`](bloodstro/content) | Markdown, frontmatter, collections, highlighting, MDX, RSS and sitemap ([README](bloodstro/content/README.md)) |
| [`bloodstro/islands`](bloodstro/islands) | island SSR markup, browser loader, wasm ABI and client library ([README](bloodstro/islands/README.md)) |
| [`bloodstro/extras`](bloodstro/extras) | images, client router, prefetch, i18n, env, security, minify and compression ([README](bloodstro/extras/README.md)) |
| [`bloodstro/loaders`](bloodstro/loaders) | content loaders, including remote fetch and remote images |
| [`bloodstro/db`](bloodstro/db) | local SQLite and remote database driver, sessions ([README](bloodstro/db/README.md)) |
| [`bloodstro/editor`](bloodstro/editor) | grammar, VS Code extension and LSP |
| [`docs`](docs) | user documentation (every snippet is executed by `docs/check.sh`), [PARITY_PLAN.md](docs/PARITY_PLAN.md) and [guides/parity.md](docs/guides/parity.md) |
| [`bloodstro/conformance`](bloodstro/conformance) | black-box tests of Astro behaviors against the built CLI |
| [`bloodstro/STATUS.md`](bloodstro/STATUS.md) / [`GAPS.md`](bloodstro/GAPS.md) | what works, with proof commands, and known gaps / Blood limitations |
| [`bloodstro/CONTRACT.md`](bloodstro/CONTRACT.md) | the design contract between the packages |
| [`bloodstro-demo`](bloodstro-demo) | "Field Notes", a blog demo built with Bloodstro ([README](bloodstro-demo/README.md)) |
| [`astro-compare`](astro-compare) | the same site built with Astro 7.5.3, for comparison |
| [`bench`](bench) | benchmark harness, results and [SCOREBOARD.md](bench/SCOREBOARD.md) ([README](bench/README.md), [results](bench/RESULTS.md)) |
| [`design`](design) | brand, fonts, README graphics and the CSS design system ([README](design/README.md)) |

contributing: see [CONTRIBUTING.md](CONTRIBUTING.md) (build, tests, conformance, pull-request rules).
security: see [SECURITY.md](SECURITY.md) for reporting vulnerabilities and our security posture. changes are tracked in [CHANGELOG.md](CHANGELOG.md).

<a name="license"></a>
<img src="design/img/strip-license.svg" width="100%" alt="license">

MIT, see [LICENSE](LICENSE). Blood itself is separately MIT licensed by its authors.
