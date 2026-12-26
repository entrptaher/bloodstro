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

Bloodstro is built from this repository; there is nothing to install from a registry. It needs the Blood
toolchain on `PATH` (0.0.19, the version `bloodstro/package.lock` pins), plus clang and wasm-ld.

From the repository root:

```text
export PATH="$HOME/.blood/bin:$PATH"          # Blood 0.0.19
bash bloodstro/cli/scripts/build.sh           # builds bloodstro/cli/out/bloodstro
export PATH="$PWD/bloodstro/cli/out:$PATH"
bloodstro new my-site && cd my-site
bloodstro dev                                 # http://127.0.0.1:4321, live reload
bloodstro build                               # dist/
```

## Documentation

- [docs/README.md](../docs/README.md): guides for routing, components, layouts, styles and scripts, islands,
  content collections, Markdown and MDX, endpoints, middleware, redirects, configuration, rendering modes,
  deployment and migrating from Astro.
- [docs/guides/parity.md](../docs/guides/parity.md): every Astro 7.5.3 feature with its state (works, partial,
  missing) and the snippet or conformance test that proves it.
- [GAPS.md](GAPS.md): known gaps and Blood limitations, grouped by area.

## Repository layout

| Directory | Package | Contents |
|---|---|---|
| `rt/` | `bloodstro.rt` | runtime: request context, router, server, static files, pagination, streaming, dev reload |
| `cli/` | `bloodstro.cli` | the `bloodstro` binary and the `.bstro` compiler |
| `content/` | `bloodstro.content` | Markdown, frontmatter, collections, MDX, RSS, sitemap, highlighting |
| `islands/` | `bloodstro.islands` | island SSR wrapper, browser loader, wasm client library |
| `extras/` | `bloodstro.extras` | images, code blocks, minify, compression, security headers, router/prefetch scripts, i18n/env/cookies libraries |
| `db/` | `bloodstro.db` | Astro DB parity: typed schema, query builder, `bsdb` driver, sessions |
| `loaders/` | `bloodstro.loaders` | remote content loaders, remote images and font providers |
| `vendor/` | | third-party Blood sources kept byte for byte, with their licenses |
| `conformance/`, `editor/` | | black-box conformance tests against Astro; VS Code extension |
| `../docs/` | | the user guides, the parity checklist and the snippet checker |

`rt`, `islands`, `content`, `cli` and `extras` are the workspace members (`bloodstro/workspace.blood`); the
CLI copies `db` and `loaders` into a generated project when its sources use them.

The demo site is [`../bloodstro-demo`](../bloodstro-demo), its Astro twin is `../astro-compare`, and
benchmarks against Astro are in [`../bench/RESULTS.md`](../bench/RESULTS.md).

## Testing

```text
bash bloodstro/cli/scripts/test.sh    # unit tests (rt, islands, content, cli) and the end-to-end fixture
bash docs/check.sh                    # every documentation snippet, including the one on this page
bash bloodstro/conformance/run.sh     # black-box conformance suite against Astro 7.5.3
```

`test.sh` builds the CLI first. Each package also documents its own tests in its README
([rt](rt/README.md), [cli](cli/README.md), [content](content/README.md), [islands](islands/README.md),
[extras](extras/README.md), [db](db/README.md), [loaders](loaders/README.md)).

## Contributing

See [CONTRIBUTING.md](../CONTRIBUTING.md). Blood is pre-alpha, so gaps in the language and its packages are
worked around in this tree and recorded in [GAPS.md](GAPS.md).
