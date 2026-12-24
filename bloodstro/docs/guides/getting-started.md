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
| `bloodstro dev [--port N]` | rebuild on change, restart the server, reload the browser over SSE |
| `bloodstro build [--output server\|static]` | compile, prerender, write `dist/` (and `dist/server` for server output) |
| `bloodstro preview [--port N]` | serve `dist/` (static) or run `dist/server` (server) |
| `bloodstro check` | compile every page and type-check the generated Blood, errors mapped back to `.bstro` lines |
| `bloodstro new <dir>` | create the starter project |

## Develop with live reload

`bloodstro dev` builds the site, starts it with a small reload script injected into every page, and
watches `src/`, `public/` and the config. On a change it rebuilds (incrementally: only changed pages are
recompiled), restarts the server and the open browser tabs reload through an event stream at `/_bs/dev`.
There is no hot module replacement; the whole page reloads.

```sh run in=project prints="reloaded"
bloodstro dev --port 4436 > dev.log 2>&1 &
pid=$!
trap 'kill $pid' EXIT
for i in $(seq 240); do curl -s -o /dev/null http://127.0.0.1:4436/ && break; sleep 0.5; done
curl -s http://127.0.0.1:4436/ | grep -q "EventSource('/_bs/dev')"
sed -i 's/<h1>Hello Bloodstro<\/h1>/<h1>Edited<\/h1>/' src/pages/index.bstro
for i in $(seq 200); do curl -s http://127.0.0.1:4436/ | grep -q "<h1>Edited</h1>" && break; sleep 0.1; done
curl -s http://127.0.0.1:4436/ | grep -q "<h1>Edited</h1>"
grep "rebuilt in" dev.log
echo reloaded
```

The first start compiles the whole site (several seconds); an edit to one page was visible about 0.8 s
later on the test machine (`rebuilt in 700 ms` in the log).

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
`dist/about/index.html`, a compressed copy beside it (`index.html.gz`, `.br`), and fingerprinted assets under
`dist/_bs/`.

## Where to next

- [Routing](routing.md), [Components](components.md), [Islands](islands.md)
- [Deployment](deployment.md)
- Coming from Astro: [Migrating](migrating-from-astro.md), [Parity](parity.md)
