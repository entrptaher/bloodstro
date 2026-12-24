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

The output mode can be overridden for one build with `bloodstro build --output server|static` or the
environment variable `BLOODSTRO_OUTPUT`.

`output`, `base` and `inline_limit` are read by the CLI from the config text, so write them as plain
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
`integrations`, `vite`, `markdown.*` (Markdown options are fixed), `image`, `i18n`, `env`, `session`,
`security`, `prefetch`, `scopedStyleStrategy` (always `where`), `compressHTML`. Some exist as library code
in `bloodstro/extras` (i18n, env, CSP, cookies, images, prefetch, client router) that the CLI does not
wire up yet; see [Parity](parity.md).
