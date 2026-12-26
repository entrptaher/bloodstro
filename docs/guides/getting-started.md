# Getting started

Bloodstro is a web framework in the style of Astro, written in Blood. Pages are `.bstro` files (HTML plus a
Blood frontmatter block), they render to static HTML by default, and interactive parts are small islands
compiled to WebAssembly.

## Requirements

| Needs | Why |
|---|---|
| Linux x86-64 or arm64 (glibc 2.27+) or macOS 15+ on Apple Silicon | what the Blood toolchain supports |
| Clang 16+ | Blood links native code with it |
| `wasm-ld` | only for projects with islands (they compile to `wasm32`) |
| `brotli` command (optional) | smaller `.br` files in `dist/` (a built-in encoder is used otherwise) |

## 1. Install Blood

```text
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh && sh install.sh
export PATH="$HOME/.blood/bin:$PATH"
```

Bloodstro is built against Blood 0.0.19. Check the install:

```sh run prints="blood 0.0.19"
blood --version
```

## 2. Build bloodstro

The framework lives in one Blood workspace with the members `rt`, `islands`, `content`, `cli` (and `extras`).
The `cli` package produces the `bloodstro` binary. From the framework checkout:

```text
bash cli/scripts/build.sh        # writes cli/out/bloodstro
export PATH="$PWD/cli/out:$PATH"
```

`build.sh` builds in a private copy of the workspace so another member cannot break the compiler build.
Check that the binary runs:

```sh run prints="bloodstro 0.1.0"
bloodstro version 2>&1
```

## 3. Create a project

```sh run in=project prints="Hello Bloodstro"
find . -path ./.bloodstro -prune -o -type f -print | sort
cat src/pages/index.bstro
bloodstro build
cat dist/index.html
```

`bloodstro new my-site` writes this layout:

```text
my-site/
  bloodstro.config.blood     site url, output mode, redirects, ports
  public/                    copied verbatim to the root of dist/
  src/
    pages/                   every file here is a route
    layouts/Base.bstro       a component with a <slot />
    styles/global.css
```

Commands, run inside the project (or pass the directory as the second argument):

| Command | What it does |
|---|---|
| `bloodstro dev [--port N]` | rebuild on change, hot-swap styles/islands or swap a server worker on the same port, notify the browser over SSE (`--background`, `bloodstro dev stop\|status\|logs`) |
| `bloodstro build [--output server\|static]` | compile, prerender, write `dist/` (and `dist/server` for server output) |
| `bloodstro preview [--port N]` | serve `dist/` (static) or run `dist/server` (server) |
| `bloodstro check` | compile every page and type-check the generated Blood, errors mapped back to `.bstro` lines |
| `bloodstro new <dir> [--template minimal\|blog\|docs\|app]` | create a starter project (default template: `minimal`) |

## Starter presets

`bloodstro new` ships four batteries-included presets. Pick one with `--template <name>` (or `--template=<name>`;
the flag may come before or after `<dir>`):

| Template | What you get |
|---|---|
| `minimal` (default) | layout, page, stylesheet and the `/design/` tokens — the smallest starting point |
| `blog` | typed Markdown collection in `src/content/blog`, sorted index and `/blog/<slug>` pages, `/rss.xml`, sitemap config and link prefetch (`@astrojs/rss` / `@astrojs/sitemap` style, built in) |
| `docs` | sidebar layout, docs collection in `src/content/docs` with `/docs/<slug>` routes, view transitions router and link prefetch |
| `app` | `output: .Server`, `src/middleware.blood` adding `X-Request-Id`, a JSON GET/POST endpoint at `/api/hello`, `security_headers: true` and a 1 MiB body limit |

```sh run in=project prints="presets ok"
bloodstro new blog-site --template blog
(cd blog-site && bloodstro build && test -f dist/rss.xml && grep -q "First post" dist/blog/first-post/index.html)
bloodstro new --template docs docs-site
(cd docs-site && bloodstro build && grep -q "sidebar" dist/docs/getting-started/index.html)
echo "presets ok"
```

Add `--docker` to any preset to switch `output` to `.Server` and write a `Dockerfile`, `.dockerignore` and a systemd
unit. Once a project exists, [plugins and `bloodstro add` recipes](plugins.md) add sitemaps, robots routes, Alpine,
Partytown and more.

## Develop with live reload

`bloodstro dev` builds the site, starts it with a small reload script injected into every page, and
watches `src/`, `public/` and the config. On a change it rebuilds incrementally and notifies open browser
tabs through an event stream at `/_bs/dev`. Stylesheet-only edits swap the CSS without a reload, island-only
edits re-mount the island, and other edits reload the page. Server-side changes swap a new server worker
onto the same listening port (zero-downtime handoff) rather than dropping the port.

```sh run in=project prints="reloaded"
bloodstro dev --port 4436 > dev.log 2>&1 &
pid=$!
trap 'kill $pid' EXIT
for i in $(seq 600); do curl -s -o /dev/null http://127.0.0.1:4436/ && break; sleep 0.5; done
for i in $(seq 100); do curl -s http://127.0.0.1:4436/ | grep -q "EventSource('/_bs/dev')" && break; sleep 0.2; done
curl -s http://127.0.0.1:4436/ | grep -q "EventSource('/_bs/dev')"
sed -i 's/<h1 class="bs-display">Hello Bloodstro<\/h1>/<h1 class="bs-display">Edited<\/h1>/' src/pages/index.bstro
for i in $(seq 900); do curl -s http://127.0.0.1:4436/ | grep -q 'bs-display">Edited</h1>' && break; sleep 0.2; done
curl -s http://127.0.0.1:4436/ | grep -q 'bs-display">Edited</h1>'
for i in $(seq 300); do grep -q "rebuilt in" dev.log && break; sleep 0.1; done
grep "rebuilt in" dev.log
echo reloaded
```

The first start compiles the whole site (several seconds); later edits rebuild incrementally and the
log prints `rebuilt in <ms> ms` (dev timings on a shared machine vary; the sub-0.5 s warm budget applies to
production `bloodstro build`, not dev — see [Parity](parity.md)).

## 4. Your first page

Add `src/pages/about.bstro`. The `---` fenced block is Blood code that runs on every render; the markup
below it is the template. `{expr}` is HTML-escaped.

```bstro file=src/pages/about.bstro build
---
import Layout from "../layouts/Base.bstro"
let team = ["Ada", "Grace", "<Linus>"]
---
<Layout title="About">
  <h1>About us</h1>
  <ul>{team.map { name => <li>{name}</li> }}</ul>
</Layout>
```

```expect
FILE dist/about/index.html
contains: <h1>About us</h1>
contains: <li>Ada</li>
contains: <li>&lt;Linus&gt;</li>
```

The page is served at `/about`. With the default output (`static`) `bloodstro build` writes it to
`dist/about/index.html` and fingerprinted assets under `dist/_bs/`. Compressed `.gz`/`.br` copies are
written only with `precompress: true` (or `--precompress`); small CSS is inlined and larger CSS is linked as
`/_bs/p.<hash>.css`.

## Where to next

- [Routing](routing.md), [Components](components.md), [Islands](islands.md)
- [Deployment](deployment.md)
- Coming from Astro: [Migrating](migrating-from-astro.md), [Parity](parity.md)
