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
| `inline_limit` | `u64`, `0` | inline pruned CSS groups up to this many bytes; `0` means auto (groups under 4096 bytes inline) | `build.inlineStylesheets` |
| `inline_stylesheets` | `str`, `""` | `"always"`, `"never"` or `"auto"`; overrides `inline_limit` | `build.inlineStylesheets` |
| `compress_html` | `bool`, `true` | compress template text at codegen (Astro's `compressHTML: "jsx"` rule; `false` keeps line breaks/indentation) | `compressHTML` |
| `build_format` | `BuildFormat`, `.Directory` | `.Directory` (`x/index.html`), `.File` (`x.html`) or `.Preserve` | `build.format` |
| `scoped_style_strategy` | `ScopedStyleStrategy`, `.Where` | `.Where` (`:where(.bs-x)`), `.Class` (`.bs-x`) or `.Attribute` (data attribute) | `scopedStyleStrategy` |
| `precompress` | `bool`, `false` | write `.gz`/`.br` copies in static output (`--precompress` or `BLOODSTRO_PRECOMPRESS=1` do the same); server output always precompresses | (static precompressed files) |
| `view_transitions` | `bool`, `false` | add the client router to every page: same-origin links swap pages without a full reload, using the View Transitions API | `<ClientRouter />` |
| `prefetch` | `str`, `""` | prefetch shorthand (`"tap"`, `"hover"`, `"viewport"`, `"load"`); when `prefetch_all`/`prefetch_default_strategy` are unset, a non-empty value prefetches all links; per link `data-bs-prefetch` or `data-astro-prefetch` | `prefetch` |
| `prefetch_all`, `prefetch_default_strategy` | `bool`, `str` | flat fields for `prefetchAll` / `defaultStrategy`; setting either selects object semantics (default strategy `"hover"`) | `prefetch.prefetchAll`, `prefetch.defaultStrategy` |
| `client_prerender` | `bool`, `false` | Speculation Rules prerender hints for prefetched links (`<meta name="bs-prefetch-prerender">`) | `clientPrerender` bridge |
| `stream` | `bool`, `true` | stream on-demand pages (`<head>` flushed before slow body); disabled when middleware hooks run | SSR streaming |
| `prerender_conflict_behavior` | `str`, `"warn"` | conflict policy between prerendered and server routes | `prerenderConflictBehavior` |
| `security_headers` | `bool`, `false` | server output: add `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, COOP and CORP to every response | (none; Astro has `security.csp`) |
| `hsts_max_age` | `u64`, `0` | with `security_headers`, also send `Strict-Transport-Security` with this max-age (leave 0 on plain HTTP) | |
| `check_origin` | `bool`, `true` | server output: reject cross-site HTML form POSTs to on-demand routes with 403 | `security.checkOrigin` |
| `csp` | `Option<Csp>`, `.None` | Content Security Policy configuration and script/style hashes (`ctx.csp_insert_*` methods) | `security.csp` |
| `max_body_bytes` | `u64`, `0` | max request body in bytes (`0` = 1 MiB default; `413` above) | request body limit |
| `action_body_size_limit`, `server_island_body_size_limit` | `u64`, `1048576` | body limits for action posts and server-island requests | action / island body limits |
| `trust_proxy` | `bool`, `false` | trust proxy forwarding headers for client address | proxy trust |
| `allowed_domains` | `Vec<AllowedDomain>`, `[]` | trusted forwarded host/protocol/port domains | `server.allowedHosts` (forwarded host trust) |
| `server_headers` | `Vec<(str, str)>`, `[]` | extra response headers in `dev` and `preview` (static and on-demand) | dev/preview headers |
| `i18n` | `I18n` | `bloodstro.rt.i18n.I18n` with `default_locale` (`""` = off), `locales`, `prefix_default_locale`, `fallback`, `routing_manual`, etc. | `i18n` |
| `env_schema`, `env_dir`, `env_validate_secrets` | | `env_schema: Vec<bloodstro.rt.env.Field>` validated at build/start, dotenv directory (`.`), secret validation flag | `env.schema`, `envDir` |
| `session` | `SessionConfig` | `enabled: false`, `driver: "memory"` (`"file"`, `"sql"`, `"redis"`), `cookie_name: "bs-session"`, `ttl_seconds`, etc. | `session` |
| `cache` | `CacheConfig` | route cache (`enabled: false`, `rules: Vec<CacheRule>`, `max_entries: 1000`); pages can opt in via `ctx.cache_set` | route caching |
| `server_islands_route_prefix` | `str`, `"/_server-islands/"` | URL prefix for `server:defer` server islands | `serverIslandRoutePrefix` |
| `src_dir`, `public_dir`, `out_dir`, `cache_dir` | `str` | `"src"`, `"public"`, `"dist"`, `".bloodstro"` | `srcDir`, `publicDir`, `outDir`, `cacheDir` |
| `build_assets`, `assets_prefix`, `server_entry` | `str` | asset directory name (`"_bs"`), asset URL prefix (`""`), server entry name (`"server"`) | `build.assets`, `assetsPrefix` |
| `integrations` | `Vec<str>`, `[]` | Blood integration module namespaces under `integrations/` | `integrations` (npm packages in Astro) |
| `adapter` | `str`, `""` | host output files for `"netlify"`, `"vercel"` or `"cloudflare"` | adapter target |
| `log_level` | `LogLevel`, `.Info` | `.Debug`, `.Info`, `.Warn`, `.Error` or `.Silent` | logger level |
| `secret_key` | `str`, `""` | key sealing server-island props (`BLOODSTRO_KEY` env wins, else `<client dir>/../.bs-key`) | server island key |
| `dev_toolbar` | `bool`, `true` | dev toolbar in `bloodstro dev` | `devToolbar.enabled` |
| `sitemap` | `Option<SitemapConfig>`, `.None` | `.Some(bloodstro.rt.SitemapConfig { .. })` with `site` set writes `sitemap-index.xml` + `sitemap-N.xml` | `@astrojs/sitemap` |

The output mode can be overridden for one build with `bloodstro build --output server|static` or the
environment variable `BLOODSTRO_OUTPUT`.

All fields are evaluated by the compiled `bloodstro.config.blood` module and may be Blood expressions,
and one-line struct literals work too. The 25 CLI build-option keys in `cli_cfg_keys()` (`output`, `base`,
`site`, `inline_limit`, `compress_html`, `view_transitions`, `prefetch*`, `client_prerender`,
`security_headers`, `hsts_max_age`, `build_format`, `src_dir`/`public_dir`/`out_dir`/`cache_dir`,
`build_assets`, `assets_prefix`, `server_entry`, `inline_stylesheets`, `integrations`, `adapter`,
`trailing_slash`, `dev_toolbar`) also have their values evaluated from compiled config when they are not
literals. A few text-read settings (`precompress`, `scoped_style_strategy`, `build_redirects`) read the
config text (plus top-level `const` names); write `precompress: true` and `scoped_style_strategy: .Class`
as literals or `const` bindings.

```expect
FILE dist/index.html
contains: Hello Bloodstro

FILE dist/old/index.html
contains: http-equiv="refresh"
```

## Template environment fields

Declare public names in `env_schema` and read them with `ctx.env_str("PUBLIC_EDITION")` or the
matching typed accessor. With a literal schema, `sync`, `check` and `build` report the source
line of an unknown or secret field used directly in a template. A literal `ctx.get_secret` call
in a template is also rejected. Read secrets in a server endpoint and return only the derived
data that the browser needs.

The check cannot trace computed names, helper functions or dynamically constructed schemas.
Handle missing values before changing state. On the production server a failed typed read of
an invalid required secret causes a 500 response when the handler finishes.

## `inline_limit` and `inline_stylesheets`

CSS is pruned to the selectors a page group uses, merged and split into a shared file plus per-group files
(see `inline_stylesheets`). `inline_limit` inlines pruned groups up to its byte count (`0` = auto, under
4096 bytes). `inline_stylesheets: "always"` inlines bundled CSS regardless of size (an author-written
`<link rel="stylesheet" href="...">` in markup, like the starter layout's `/design/components.css`, is left
alone). This page has scoped `<style>` only and no starter layout link:

```bstro file=src/pages/index.bstro group=inline
---
---
<h1 class="a">Inline me</h1>
<style>
  .a { color: red; font-weight: bold }
</style>
```

```blood file=bloodstro.config.blood group=inline
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        inline_stylesheets: "always"
    }
}
```

```expect
FILE dist/index.html
contains: <style>
contains: color:red
lacks: rel="stylesheet"
```

## `compress_html`

With `compress_html: true` (default), element text is compressed when the template is compiled, using
Astro's `compressHTML: "jsx"` text rule: line breaks and surrounding indentation collapse (lines join with
one space), whitespace-only gaps between elements disappear, runs of spaces within one text line stay as
written, comments are kept as rendered, and `<pre>` content is untouched. There is no whole-document HTML
minify pass (`src/pages/*.html` files are served byte for byte). `compress_html: false` keeps line breaks.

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
contains: <p>spaced     out</p><!-- dropped --><pre>  kept   </pre>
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
`document` (and mirrors Astro's `astro:*` lifecycle events for `astro:transitions/client`). Opt a link out
with `data-bs-reload` or `data-astro-reload`; keep an element across pages with `transition:persist` or
`data-bs-persist="id"` (the router and prefetch scripts are browser-tested in `bloodstro/extras/test/browser`).
`transition:name="..."` and `transition:animate="..."` are supported: they emit `data-bs-ts` and
`view-transition-name` / view-transition animation CSS.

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

## Config module functions

`bloodstro.config.blood` can export more than `config()`:

- `pub fn markdown() -> bloodstro.content.MarkdownConfig` (`syntax_highlight`, `shiki_config` JSON string,
  `gfm`, `smartypants`, ...). Non-default options render through Astro's own installed Markdown processor
  in node at build time to match its HTML byte for byte.
- `pub fn markdown_hooks() -> bloodstro.content.MarkdownHooks` supplies Blood `source`, `html`,
  `heading_id` and `frontmatter` hooks for direct `.md` routes. With just this function configured,
  the built-in Blood renderer processes the page. A frontmatter hook takes the original body
  without the YAML header and the current JSON object, then returns updated JSON. Hooks run in
  order. The layout receives the result in `frontmatter_json`. If the page declares `title`
  or `description`, the corresponding layout props reflect the updated values. Collection
  loaders use `Loader.hooks` and expose the metadata in `remark_plugin_frontmatter`.
  Direct `.mdx` routes skip config hooks.
- `pub fn image() -> bloodstro.extras.imgsvc.ImageConfig` — image service defaults (`layout`, `object_fit`,
  `object_position`, `breakpoints`, `service`, `dangerously_process_svg`) and the on-demand image endpoint
  (`endpoint_route` default `"/_image"`, `domains`, `remote_patterns`).
- `pub fn fonts() -> Vec<bloodstro.extras.fonts.FontFamily>` — font families for `<Font>` / `@font-face`.

The extra text key `build_redirects: false` (Astro `build.redirects: false`) is stripped from the config
literal before `Config` is built — it is not a `Config` struct field.

## Still not available

- `vite` config passthrough and `getViteConfig` — not available: Bloodstro uses its own compiler and
  bundling, with esbuild for TypeScript/framework islands, not Vite.
- `build.concurrency` — not a `Config` field.
- Astro's legacy `remarkPlugins` / `rehypePlugins` / `remarkRehype` config booleans/strings — Bloodstro sets
  the `MarkdownConfig.remark_plugins`/`rehype_plugins`/`remark_rehype` fields and answers with Astro 7.5.3's
  own "install `@astrojs/markdown-remark`" compatibility error, matching Astro 7.5.3 without that package.
  Use `markdown_hooks()` for Blood functions instead.
