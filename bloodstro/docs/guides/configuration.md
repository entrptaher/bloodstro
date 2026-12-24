# Configuration reference

`bloodstro.config.blood` at the project root is a Blood module that returns a `bloodstro.rt.Config`.
It plays the role of `astro.config.mjs`. Every field has a default, so set only what you need.

```blood file=bloodstro.config.blood group=full
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://example.com"
        base: ""
        output: .Static
        trailing_slash: .Ignore
        redirects: [bloodstro.rt.Redirect { from: "/old", to: "/" }]
        port: 4321
        host: "127.0.0.1"
        inline_limit: 0
        compress_html: true
        view_transitions: false
        prefetch: ""
        security_headers: false
        hsts_max_age: 0
    }
}
```

| Field | Type, default | Meaning | Astro |
|---|---|---|---|
| `site` | `str`, `""` | absolute origin, used by `ctx.absolute_url`, canonical links, RSS and sitemaps | `site` |
| `base` | `str`, `""` | path prefix the site is served under, e.g. `/docs`; use `ctx.url(path)` for links | `base` |
| `output` | `OutputMode`, `.Static` | `.Static`: prerender everything to `dist/`. `.Server`: render on demand, build `dist/server` ([Rendering](rendering.md)) | `output` |
| `trailing_slash` | `TrailingSlash`, `.Ignore` | `.Ignore`, `.Always`, `.Never`; server output redirects (308) to the canonical form | `trailingSlash` |
| `redirects` | `Vec<Redirect>`, `[]` | `Redirect { from, to, status = 301 }` in route syntax ([Redirects](redirects.md)) | `redirects` |
| `port` | `u16`, `4321` | default port of the built server (`dist/server`); `--port` overrides it | `server.port` |
| `host` | `str`, `"127.0.0.1"` | listen address; `"0.0.0.0"` to accept outside connections (containers) | `server.host` |
| `inline_limit` | `u64`, `0` | stylesheets up to this many bytes are inlined in `<head>` instead of linked | `build.inlineStylesheets` |
| `compress_html` | `bool`, `true` | minify prerendered HTML (whitespace, comments; `pre`, `textarea`, `script`, `style` untouched) | `compressHTML` |
| `view_transitions` | `bool`, `false` | add the client router to every page: same-origin links swap pages without a full reload, using the View Transitions API | `<ClientRouter />` |
| `prefetch` | `str`, `""` | prefetch links: `"tap"`, `"hover"`, `"viewport"` or `"load"`; per link `data-bs-prefetch="..."` or `"false"` | `prefetch.defaultStrategy` + `prefetchAll` |
| `security_headers` | `bool`, `false` | server output: add `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, COOP and CORP to every response | (none; Astro has `security.csp`) |
| `hsts_max_age` | `u64`, `0` | with `security_headers`, also send `Strict-Transport-Security` with this max-age (leave 0 on plain HTTP) | |

The output mode can be overridden for one build with `bloodstro build --output server|static` or the
environment variable `BLOODSTRO_OUTPUT`.

`output`, `base`, `inline_limit`, `compress_html`, `view_transitions`, `prefetch`, `security_headers` and
`hsts_max_age` are read by the CLI from the config text, so write them as plain
literals (`output: .Server`, `base: "/docs"`), not computed values. Put `inline_limit` on its own line:
`Config { inline_limit: 4096 }` on one line is currently read as 0 (see [Troubleshooting](troubleshooting.md)). The other fields are evaluated by the
compiled site and may be any Blood expression.

```expect
FILE dist/index.html
contains: Hello Bloodstro

FILE dist/old/index.html
contains: http-equiv="refresh"
```

## `inline_limit`

```blood file=bloodstro.config.blood group=inline
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        inline_limit: 4096
    }
}
```

```expect
FILE dist/index.html
contains: <style>
lacks: rel="stylesheet"
```

## `compress_html`

```blood file=bloodstro.config.blood group=minify
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        compress_html: true
    }
}
```

```bstro file=src/pages/ws.bstro group=minify
---
---
<p>
   spaced     out
</p>
<!-- dropped -->
<pre>  kept   </pre>
```

```expect
FILE dist/ws/index.html
contains: <p>spaced out</p>
lacks: dropped
contains: <pre>  kept   </pre>
```

## `view_transitions` and `prefetch`

```blood file=bloodstro.config.blood group=router
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        view_transitions: true
        prefetch: "hover"
    }
}
```

```expect
FILE dist/index.html
contains: <meta name="view-transition" content="same-origin">
contains: <script type="module" src="/_bs/bs-router.
contains: <meta name="bs-prefetch" content="hover">
contains: <script type="module" src="/_bs/bs-prefetch.

EXISTS dist/_bs/bs-router.*.js
```

The router fires `bs:before-preparation`, `bs:before-swap`, `bs:after-swap` and `bs:page-load` on
`document`. Opt a link out with `data-bs-reload`; keep an element across pages with
`data-bs-persist="id"` (the router and prefetch scripts are browser-tested in `bloodstro/extras/test/browser`). `transition:name` / `transition:animate` directives are not translated; name
elements with the CSS property `view-transition-name` instead.

## `security_headers`

```blood file=bloodstro.config.blood group=sec
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        output: .Server
        security_headers: true
        hsts_max_age: 3600
    }
}
```

```expect
GET /
header: X-Content-Type-Options: nosniff
header: X-Frame-Options: SAMEORIGIN
header: Cross-Origin-Opener-Policy: same-origin
header: Strict-Transport-Security: max-age=3600
```

## `base`

```blood file=bloodstro.config.blood group=base
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { site: "https://example.com", base: "/docs" }
}
```

```bstro file=src/pages/about.bstro group=base
---
---
<a href={ctx.url("/")}>home</a> <a href={ctx.absolute_url("/about")}>abs</a>
```

```expect
FILE dist/about/index.html
contains: <a href="/docs/">home</a>
contains: <a href="https://example.com/docs/about">abs</a>
```

## `--output` override

```sh run in=project prints="dist/server"
bloodstro build --output server >/dev/null 2>&1
ls -d dist/server dist/client
```

## Not available

These Astro keys have no equivalent: `srcDir`, `publicDir`, `outDir` (fixed to `src/`, `public/`,
`dist/`), `build.format` (always `dir/index.html`), `build.assets` / `assetsPrefix` (always `/_bs/`),
`integrations`, `vite`, `markdown.*` (Markdown options are fixed), `image` (service options), `i18n`,
`env`, `session`, `security.checkOrigin` / `security.csp`, `scopedStyleStrategy` (always `where`), `fonts`,
`logger`, `cache`. Some exist as library code in `bloodstro/extras` (i18n, env schema, CSP hashes, cookies)
that the CLI does not wire up yet; see [Parity](parity.md).
