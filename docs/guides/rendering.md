# Rendering modes

Bloodstro renders a page either at build time (prerendered, written to an HTML file) or per request
(on demand, by the native server binary). The `output` setting picks the default; each page can opt out.

| `output` | default for pages | `bloodstro build` writes |
|---|---|---|
| `.Static` (default) | prerendered | `dist/`: HTML, `/_bs/` assets, `public/` files, plus `.gz` / `.br` copies when precompression is enabled |
| `.Server` | on demand | `dist/server` (one native binary) and `dist/client/` (prerendered pages and assets) |

## Static output

```bstro file=src/pages/stat.bstro group=static
---
import Layout from "../layouts/Base.bstro"
let q = ctx.query_param("q") ?? "none"
---
<Layout title="Static">
  <h1>q={q}</h1>
  <p>Static pages are written once by the build. This paragraph is long enough for the build to store a
  compressed copy beside the HTML file; files under 256 bytes are left alone.</p>
</Layout>
```

```blood file=bloodstro.config.blood group=static
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { precompress: true }
}
```

```expect
FILE dist/stat/index.html
contains: <h1>q=none</h1>

EXISTS dist/stat/index.html.gz

EXISTS dist/stat/index.html.br

GET /stat?q=ignored
contains: <h1>q=none</h1>
```

A prerendered page sees no request: query parameters, headers and cookies are empty. `bloodstro preview`
serves `dist/` like a static host. Static precompression is **off by default**; set `precompress: true` in
`bloodstro.config.blood` (or pass `bloodstro build --precompress`, or `BLOODSTRO_PRECOMPRESS=1`) and every
text file of 256 bytes or more is also stored precompressed as `.gz` and `.br` (with the `brotli` command
when installed, otherwise a built-in encoder) when that is smaller, for hosts that can serve those directly.
Server output always writes precompressed copies and negotiates `br`/`gzip`.

## Server output

```blood file=bloodstro.config.blood group=server
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
```

```bstro file=src/pages/dyn.bstro group=server
---
import Layout from "../layouts/Base.bstro"
let q = ctx.query_param("q") ?? "none"
---
<Layout title="Dynamic"><h1>q={q}</h1></Layout>
```

```bstro file=src/pages/about.bstro group=server
---
export prerender = true
import Layout from "../layouts/Base.bstro"
---
<Layout title="About"><h1>Built once</h1></Layout>
```

```expect
GET /dyn?q=live
contains: <h1>q=live</h1>

FILE dist/client/about/index.html
contains: <h1>Built once</h1>

GET /about
contains: <h1>Built once</h1>
```

`export prerender = true` in the frontmatter builds that page at build time even in server output (the
server sends the file); `export prerender = false` renders a page on demand. This is Astro's
`export const prerender`, and like Astro 5+ there is no separate `hybrid` mode.

On-demand pages are rendered by compiled Blood code inside `dist/server`. There is no JavaScript
runtime: one binary serves pages, endpoints, redirects, the 404 page, and the files of `dist/client`
(ETag and 304, HEAD, `br`/`gzip` negotiation from the precompressed files, `Cache-Control: immutable`
for `/_bs/*`, `application/wasm` for islands). It forks one process per CPU (at most 8) that share the
port; `--shards N` overrides that.

```expect group=server
GET /about
header: Etag: "
```

## Content in server output

File-backed content collections are rendered once at build time and compiled into the binary, so
on-demand pages that list posts do not read `src/content` at run time (live collections loaded with
`get_live_collection` run their loader at request time instead). The server does not need the source tree.

## Choosing

- Static output for sites whose pages are known at build time (blogs, docs, marketing). Any static host
  can serve `dist/`.
- Server output when pages depend on the request (search results, per-user pages, form posts), or for
  routes too many to prerender. Mark the pages that do not depend on the request `export prerender = true`.

`bloodstro build --output server` builds the server variant of a static project without editing the
config.
