# Bloodstro architecture and component contract

Goal: a real framework with the architecture and feature set of Astro, written in Blood
(https://github.com/anomalyco/blood, toolchain 0.0.19), plus a demo site and an Astro twin to benchmark against.
Targets: fast builds, fast pages, minimal client JS (islands), SSR and static output.

## Prerequisites

- Blood 0.0.19 on `PATH` (`export PATH=$HOME/.blood/bin:$PATH`), clang and wasm-ld.
- Blood standard packages: `http`, `md`, `yaml`, `syntax`, `watch` and wasm target support (see `docs/targets.md` in the Blood repo).
- Node 26 for Astro twin comparisons (`astro-compare/`) and esbuild (`ESBUILD` or on `PATH`).
- Inner loop: `blood test`. Finish gate: `blood check`, `blood lint`, `blood build <entry> -o out`.
- Blood is pre-alpha. Work around language and library gaps in Blood and record them in [GAPS.md](GAPS.md).

## Repository layout

```text
bloodstro/                workspace.blood (members rt, islands, content, cli, extras)
  rt/                     package bloodstro.rt        runtime: ctx, router, server, static files, caching, dev reload, endpoints, middleware
  cli/                    package bloodstro.cli       the `bloodstro` binary: new, dev, build, preview, check; .bstro compiler; codegen
  islands/                package bloodstro.islands   island SSR wrapper (Blood) + browser loader JS + wasm island ABI
  content/                package bloodstro.content   markdown/frontmatter/collections/MDX->bstro/RSS/sitemap
  extras/                 package bloodstro.extras    image optimization, fonts, compression, highlighting helpers
  db/                     package bloodstro.db        Astro DB parity: typed schema, query builder, `bsdb` driver, sessions
  loaders/                package bloodstro.loaders   remote content loaders, remote images, font providers
bloodstro-demo/           Field Notes demo site built with the framework
astro-compare/            the same site in Astro 7.5.3, used as the reference twin
bench/                    benchmark harness and committed results
docs/                     user guides and the parity checklist
```

`db` and `loaders` are not workspace members: the CLI copies them into a generated project when its sources use them.

## The `.bstro` component format (Astro's `.astro` equivalent)

```text
---
import Layout from "../layouts/Base.bstro"
import Card from "../components/Card.bstro"
import Counter from "../islands/Counter.bstro"      // island component (has a client entry)
struct Props { title: str, items: Vec<str> }          // optional; Blood struct
let { title, items } = props                           // frontmatter is Blood code run on every render
let now = std.sys.Clock.now()
---
<Layout title={title}>
  <h1>{title}</h1>
  <ul>{items.map { i => <li>{i}</li> }}</ul>
  {cond && <p>shown</p>}
  <Card href="/x" class:list={["a", {b: flag}]}><slot /></Card>
  <Counter client:visible start={0} />
  <style>h1 { color: red }</style>        // scoped by default, hoisted and fingerprinted
  <script>console.log("bundled")</script>  // hoisted client script
  <Fragment set:html={trusted} />          // set:html is the only unescaped path
</Layout>
```
Rules: `{expr}` is HTML-escaped by default. Slots: default and named (`<slot name="x" />`, `slot="x"`).
Directives: `client:load|idle|visible|media|only`, `set:html`, `set:text`, `class:list`, `is:global`, `define:vars`.
Pages are `src/pages/**/*.bstro|*.md|*.mdx|*.blood(endpoints)`. Routing: `index`, `[slug]`, `[...rest]`,
`get_static_paths()` for dynamic static routes, `export prerender = true|false` toggles, 404 page, endpoints returning
any Response, middleware (`src/middleware.blood`), redirects in config, `bloodstro.config.blood` (site, base,
output: `.Static|.Server`, trailing slash).

## Generated code (cli -> rt contract)
- Every `.bstro` compiles to Blood modules under `<project>/.bloodstro/gen/` and a generated server main; the exact entry points
  are emitted by `cli/src/gen.blood` and described in `rt/README.md`.
- Islands: generated code emits `<bloodstro-island>` markup via the islands runtime; the islands package owns the loader asset
  and the client ABI.
- Content: collections return typed entries (`@derive(std.Json)` data, rendered `body_html`, headings, raw source);
  MDX is converted to `.bstro` source and compiled by the CLI.
- Output of `bloodstro build`: `dist/` (static HTML, fingerprinted assets under `/_bs/`, precompressed `.br`/`.gz`), and for
  `output: .Server` a native server binary serving on-demand routes plus `dist/client` statics with ETag and immutable
  `Cache-Control` for fingerprinted assets.
- Dev: `bloodstro dev` rebuilds incrementally (store-backed `blood build`), restarts the server, and reloads connected browsers.

## Demo site ("Field Notes", Bloodstro demo and Astro twin share URLs and content)
- `/` landing, `/about`, `/blog` with `/blog/page/2` pagination, `/blog/[slug]`, `/tags/[tag]`, `/rss.xml`, `/sitemap.xml`,
  `/api/posts.json`, `/404`, `/search`, plus feature showcase pages documented in `bloodstro-demo/README.md`.
- Content files and images are shared or mirrored between both twins so comparisons diff equivalent output.

## Benchmarks
Cold build, warm rebuild, dev-server start, and page rebuild; SSR throughput/latency (wrk, 64 connections); memory (RSS);
page weight (HTML, CSS, JS, wasm, brotli/gzip); Lighthouse via headless Chromium where available.
Compare against Astro 7.5.3 (Node adapter for SSR, static for SSG). Results are written under `bench/` (see `bench/RESULTS.md`).

## Documentation

The user guides are in [../docs/](../docs/README.md), the feature-by-feature parity checklist is
[../docs/guides/parity.md](../docs/guides/parity.md), and the known gaps are in [GAPS.md](GAPS.md).
