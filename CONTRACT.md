# Bloodstro: an Astro-parity framework written in Blood

Goal: a real framework (not a stub) with the architecture and feature set of Astro, written in Blood
(https://github.com/anomalyco/blood, toolchain 0.0.19), plus a demo site and an Astro twin to benchmark against.
Targets: very fast builds, very fast pages, minimal client JS (islands), SSR and static output.

## Environment (already set up on this server)
- `export PATH=$HOME/.blood/bin:$PATH`  (blood 0.0.19). clang 21 and wasm-ld are installed. `sudo` works.
- Blood repo clone for reading: /home/ubuntu/dev/_ref/blood  (skills/blood/SKILL.md, docs/guide/*, pkg/*, pkg/http/README.md,
  pkg/http/html.blood, pkg/md, pkg/yaml, pkg/syntax, pkg/watch, docs/targets.md for wasm).
  READ skills/blood/SKILL.md and skills/blood/references/language.md BEFORE writing Blood. The syntax differs from Rust.
- Working probe that builds and serves SSR HTML with pkg/http: /home/ubuntu/dev/probe/hello (copy its package.blood
  deps+grants block: `Dep http` with caps, plus three `Grant`s).
- Inner loop: `blood test`. Finish gate: `blood check`, `blood lint`, `blood build <entry> -o out`.
- Astro 7.5.3 is installed at /home/ubuntu/dev/astro-compare (node 26, npm 11).
- Blood is pre-alpha. If a language/library gap blocks you, work around it in Blood, and record the gap in
  /home/ubuntu/dev/bloodstro/GAPS.md (append one line per gap; do not rewrite the file).
- No fakes. Every feature you claim must have a test or a command that proves it. No stubs returning constants.

## Layout and ownership (edit ONLY your own directory)
```
/home/ubuntu/dev/bloodstro/            workspace.blood (members rt, islands, content, cli)  [owner: core]
  rt/        package bloodstro.rt        runtime: ctx, router, server, static files, caching, dev reload, endpoints, middleware  [core]
  cli/       package bloodstro.cli       the `bloodstro` binary: new, dev, build, preview, check; .bstro compiler; codegen  [core]
  islands/   package bloodstro.islands   island SSR wrapper (Blood) + browser loader JS + wasm island ABI  [islands]
  content/   package bloodstro.content   markdown/frontmatter/collections/MDX->bstro/RSS/sitemap  [content]
/home/ubuntu/dev/bloodstro-demo/       the demo site, uses the framework  [demo]
/home/ubuntu/dev/astro-compare/        the same site in Astro 7 + analysis  [astro]
/home/ubuntu/dev/bench/                benchmark harness and results  [astro]
```

## The `.bstro` component format (Astro's `.astro` equivalent)
```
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
Pages are `src/pages/**/*.bstro|*.md|*.mdx|*.blood(endpoints)`. Routing: `index`, `[slug]`, `[...rest]`, `[[opt]]`-free,
`getStaticPaths()` for dynamic static routes, `export prerender` toggles, 404 page, endpoints returning any Response,
middleware (`src/middleware.blood`), redirects in config, `bloodstro.config.blood` (site, base, output: static|server, trailing slash).

## Generated code (cli → rt contract)
- Every `.bstro` compiles to one Blood function in `<project>/.bloodstro/gen/<mangled>.blood`:
  `pub fn render(mut out: http.HtmlBuf, mut ctx: bloodstro.rt.Ctx, props: Props, slots: bloodstro.rt.Slots)`
  (core owns the exact signature; islands/content call only what core documents in rt/README.md).
- Islands: generated code calls `bloodstro.islands.open(mut out, name, directive, props_json, ssr_html)` /
  `...close(mut out)`. The islands package owns that function, the `<bloodstro-island>` markup, and the JS loader asset.
- Content: `bloodstro.content.collection(name) -> Vec<Entry>`; `Entry { id, slug, data (typed via @derive(std.Json)),
  body_html, headings, raw, mtime }`; `content.mdx_to_bstro(src) -> str` converts MDX to a .bstro source string for the cli to compile.
- Output of `bloodstro build`: `dist/` (static HTML, fingerprinted assets `/_bs/<hash>.js|css|wasm`, precompressed `.br`/`.gz`),
  and for output=server a single native binary `dist/server` that also serves `dist/client` statics with ETag and
  `Cache-Control: immutable` for fingerprinted assets.
- Dev: `bloodstro dev` rebuilds incrementally (store-backed `blood build`), restarts the server, and pushes a reload over SSE.
  (No HMR in the browser; live reload is the target.) Report real timings.

## Demo site spec (shared by Blood demo and Astro twin, same URLs and equivalent HTML)
"Field Notes" blog/portfolio:
- `/` landing: hero, latest 3 posts, tag cloud.   `/about`   `/blog` (paginated: `/blog`, `/blog/page/2`, 5 per page)
- `/blog/[slug]`: 12 markdown posts + 2 MDX posts (MDX uses an imported component, e.g. <Callout/>), code blocks highlighted at build time, table of contents, reading time.
- `/tags/[tag]`   `/rss.xml`   `/sitemap.xml`   `/api/posts.json` (endpoint)   `/404`   `/search` page with a client:idle search island over `/api/posts.json`.
- Components: Base layout (head/SEO/OpenGraph), Header, Footer, PostCard, TagList, Callout.
- Islands: Counter (client:visible), ThemeToggle (client:load), Search (client:idle). Islands are Blood compiled to wasm32 with a tiny JS loader.
- Scoped CSS, one global stylesheet, fingerprinted assets, view of 404, redirect `/posts/* -> /blog/*`, middleware adds `X-Powered-By: bloodstro` and a request id.
- Content must be identical text on both sides (the astro agent writes the content files once; the demo copies them).

## Benchmarks (owner: astro agent; real numbers only, with machine info and commands)
Cold build, warm/incremental rebuild, dev-server start, and per-page rebuild; static-serve and SSR throughput+latency (oha or wrk, 64 conns, 30 s);
TTFB; page weight (HTML, CSS, JS, wasm, total and gzip/brotli); Lighthouse-style metrics via headless Chromium if installable; memory (RSS) of servers; binary/deploy size.
Compare against Astro 7.5.3 (node adapter for SSR, static for SSG). Publish /home/ubuntu/dev/bench/RESULTS.md. Do not cherry-pick; report where Astro wins.
