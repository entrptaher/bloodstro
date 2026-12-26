# Bloodstro

An Astro-style web framework written in [Blood](https://github.com/anomalyco/blood). Pages are `.bstro`
components (HTML with a Blood frontmatter block), routes come from files, Markdown and MDX are content,
interactive islands are Blood compiled to WebAssembly, and a site builds either to static files or to one
native server binary.

```bstro file=src/pages/hello.bstro group=readme
---
import Layout from "../layouts/Base.bstro"
let langs = ["Blood", "HTML", "CSS"]
---
<Layout title="Hello">
  <h1>Hello from Bloodstro</h1>
  <ul>{langs.map { l => <li>{l}</li> }}</ul>
</Layout>
```

```expect
FILE dist/hello/index.html
contains: <h1>Hello from Bloodstro</h1>
contains: <li>Blood</li><li>HTML</li><li>CSS</li>
```

## Quick start

```text
export PATH="$HOME/.blood/bin:$PATH"      # Blood 0.0.19
bash cli/scripts/build.sh                 # builds cli/out/bloodstro
cli/out/bloodstro new my-site && cd my-site
bloodstro dev                             # http://127.0.0.1:4321, live reload
bloodstro build                           # dist/
```

Documentation: [docs/README.md](../docs/README.md). What matches Astro and what does not:
[docs/guides/parity.md](../docs/guides/parity.md).

## Repository layout

| Directory | Package | Contents |
|---|---|---|
| `rt/` | `bloodstro.rt` | runtime: request context, router, server, static files, pagination, dev reload |
| `cli/` | `bloodstro.cli` | the `bloodstro` binary and the `.bstro` compiler |
| `content/` | `bloodstro.content` | Markdown, frontmatter, collections, MDX, RSS, sitemap, highlighting |
| `islands/` | `bloodstro.islands` | island SSR wrapper, browser loader, wasm client library |
| `extras/` | `bloodstro.extras` | images, code blocks, minify, compression, security headers, router/prefetch scripts, i18n/env/cookies libraries |
| `docs/` | | this documentation and its checker |
| `conformance/`, `editor/` | | conformance tests against Astro; VS Code extension |

Status of each feature with its proof command: [STATUS.md](STATUS.md). Known language and library gaps:
[GAPS.md](GAPS.md). The demo site is `../bloodstro-demo`, benchmarks against Astro are in `../bench/RESULTS.md`.

## Testing

```text
bash cli/scripts/test.sh     # core unit tests and the end-to-end fixture
bash docs/check.sh           # every documentation snippet
```
