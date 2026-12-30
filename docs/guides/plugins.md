# Plugins and integrations

Bloodstro's plugin model mirrors Astro's: an integration is a module with lifecycle hooks that inject routes,
scripts, middleware, client directives and static files, or adjust the config. It ships either inside a project
under `integrations/` or as one of the recipes built into `bloodstro add`.

## Browse the offline catalog

Run `bloodstro integrations` for the whole catalog. Search matches names, descriptions, categories,
setup instructions and hook names, ignoring ASCII letter case. Use `--root <dir>` to inspect another
project and `--json` to get an array for list or search, or an object for info.

```sh run in=project prints="catalog ok"
bloodstro integrations search cms | grep -q strapi
bloodstro integrations info cms-sync | grep -q worker
bloodstro integrations info mail-delivery | grep -q Resend
bloodstro integrations search totp | grep -q auth
bloodstro integrations search oauth | grep -q auth
bloodstro integrations info sitemap --json | grep -q sitemap_index_route
bloodstro integrations install robots
bloodstro integrations info robots | grep -q listed
echo "catalog ok"
```

- **Recipes and project modules** can be enabled with `bloodstro integrations install <name>`.
  This calls the existing `bloodstro add` installer. Review local code before enabling it.
- **Settings and deployment** entries use the same installer to change settings or write files.
  Netlify, Vercel and Cloudflare target static hosting. They do not generate serverless functions.
- **Built-ins and loaders** are already available. Inspect a loader such as
  `bloodstro integrations info contentful` to find its Blood function. See [remote content](integrations.md).
- **Examples** point to the [Stillroom source](../../examples/storefront/README.md). Try
  `bloodstro integrations info auth` for account login or `bloodstro integrations info blood-shop`
  for ecommerce. For an update worker, try `bloodstro integrations info cms-sync` and follow
  the [Reading room instructions](../../examples/cms-sync/README.md). For transactional email, see the
  [mail worker](../../examples/mail-delivery/README.md). Each example needs its own setup.
- **Renderers** show optional esbuild and package requirements. The catalog does not download
  packages from npm or run a package manager. Use [Blood islands](islands.md) for native components.

Listing, searching and inspecting are read-only and never execute project code. They scan
`integrations/` for `site.integrations.<name>` modules with recognized hooks, using the same
declaration check as the runner. Helper files with no hooks are omitted. Built-in names are reserved.
The `listed` marker means the namespace appears in the literal `integrations` list in
`bloodstro.config.blood`. It does not evaluate dynamic configuration or verify a build.
For a different config file use `bloodstro add <name> --config <path>` directly.

## Add a built-in recipe or setting (`bloodstro add`)

Run inside a project (or pass `[dir]` after the name):

`bloodstro add` edits `integrations` (or the named field) in `bloodstro.config.blood` in place and writes any
recipe files into `integrations/`. It is idempotent: running the same command twice leaves one config entry.

| Name | Effect (like the Astro equivalent) |
|---|---|
| `robots` | `integrations/robots*.blood` recipe and an injected `/robots.txt` route (`@astrojs/robots` style) |
| `sitemap` | `integrations/sitemap*.blood` recipe serving `/sitemap-index.xml` and `/sitemap-0.xml` (`@astrojs/sitemap` style; uses `site` from the config) |
| `alpine` / `alpinejs` | Alpine.js `x-data`, `x-on:*`, `x-bind:*` directives (`@astrojs/alpinejs` style) |
| `partytown` | Runs `<script type="text/partytown">` scripts in a web worker (`@astrojs/partytown` style) |
| `tailwind` | Writes `@import "tailwindcss";` into `src/styles/global.css` and notes if the `tailwindcss` binary (`TAILWINDCSS`) is missing |
| `mdx`, `rss`, `markdoc` | Says they are built in (`.mdx` pages, `bloodstro.content.rss`, `.mdoc` collections) — nothing to install |
| `prefetch` | Sets `prefetch: "hover"` in the config |
| `static` / `standalone` | Sets `output` to `.Static` or `.Server` |
| `netlify` / `vercel` / `cloudflare` | Sets `adapter` and emits that host's routing headers/output files on build |
| `docker` | Writes `Dockerfile` and `.dockerignore` for the standalone server |
| `systemd` | Writes a `<name>.service` unit for the standalone server |

```sh run in=project prints="robots=1"
bloodstro add robots
bloodstro add robots
bloodstro add sitemap
bloodstro build
test -f dist/robots.txt
test -f dist/sitemap-0.xml
echo "robots=$(grep -o site.integrations.robots bloodstro.config.blood | wc -l)"
```

## Write a project integration

A module `integrations/<name>.blood` declares `namespace site.integrations.<name>` and lists itself in
`bloodstro.config.blood` as `integrations: ["site.integrations.<name>"]`. Each hook it defines is a function
taking `mut api: bloodstro.islands.IntegrationApi` (add `needs`/`fails` if it touches the filesystem or fails).

| Astro hook | Blood function | When it runs |
|---|---|---|
| `astro:config:setup` | `config_setup` | before route generation and builds (inject routes/scripts/middleware/config here) |
| `astro:config:done` | `config_done` | after resolved config is available |
| `astro:routes:resolved` | `routes_resolved` | once page patterns are known (`api.routes` is filled) |
| `astro:server:setup` / `start` / `done` | `server_setup` / `server_start` / `server_done` | around `bloodstro dev` servers |
| `astro:route:setup` | `route_setup` | once per route (`api.route`, `api.component`) |
| `astro:build:start` | `build_start` | at the start of `bloodstro build` |
| `astro:build:setup` | `build_setup` | build setup (`api.target`, `api.routes`, `api.components`) |
| `astro:build:ssr` | `build_ssr` | server output only (`api.routes`) |
| `astro:build:generated` | `build_generated` | output generated, before `build:done` (`api.out_dir`) |
| `astro:build:done` | `build_done` | after output is written (`api.out_dir` is the build dir, `api.routes` is filled) |

`IntegrationApi` fields: `hook`, `root`, `site`, `base`, `output` (`"static"` or `"server"`), `out_dir`, `mode`,
`routes` (patterns, for `routes:resolved` and `build:done`), `assets_name`, `assets_dir` (write static files here to
serve them from the site root), `fw` (vendored files under `<fw>/islands/vendor`).

Main methods:
- `inject_route(pattern, entrypoint)` / `inject_route_with(pattern, entrypoint, prerender)` — entrypoint path is
  relative to the project root. A page of the project at the same route wins over an injected route.
- `inject_script(stage, js)` — `stage` is `bloodstro.islands.ScriptStage.HeadInline`, `.BeforeHydration` or `.Page`;
  `inject_script_file(url)` links an external script.
- `add_middleware(entrypoint, order)` — `entrypoint` is a `.blood` file with `before`/`after`; `order` is `"pre"` or `"post"`.
  Chain runs pre integrations, project `src/middleware.blood`, then post integrations.
- `add_source_file(rel, text)` — writes a file under `src/` (project files win on name clashes).
- `update_config(key, value)` — sets a field of `Config { .. }` by name (`"prefetch"`, `"\"hover\""`).
- `add_client_directive(name, entrypoint)` (`client:<name>`), `add_dev_toolbar_app(id, name, entrypoint)`,
  `add_watch_file(path)`, `copy_vendor(rel, dest)`, `vendor_text(rel)`, `log(msg)` and `fail(msg)`.

This integration injects a page and a `<head>` script; both appear in the built site and the dev/preview server:

```blood file=integrations/hello.blood group=plug
namespace site.integrations.hello

pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) {
    api.inject_route_with("/plugin-info", "integrations/hello_route.blood", true)
    api.inject_script(bloodstro.islands.ScriptStage.HeadInline, "window.__bsHello=1;")
    api.log("hello plugin configured")
}
```

```blood file=integrations/hello_route.blood group=plug
namespace site.integrations.hello_route

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    http.Response.text(200, "injected by hello plugin")
}
```

```blood file=bloodstro.config.blood group=plug
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://example.com"
        output: .Static
        integrations: ["site.integrations.hello"]
    }
}
```

```bstro file=src/pages/index.bstro group=plug
---
---
<html><head><title>Host</title></head><body><p>host page</p></body></html>
```

```expect
FILE dist/index.html
contains: __bsHello

GET /plugin-info
status: 200
contains: injected by hello plugin
```

## Starter templates and presets

`bloodstro new` ships four batteries-included presets (`--template <name>`):

| Template | Includes |
|---|---|
| `minimal` (default) | layout, page, design tokens, stylesheet — smallest starting point |
| `blog` | typed Markdown collection (`src/content/blog`), paginated-by-date index and slug pages, `rss.xml`, sitemap config and link prefetch |
| `docs` | sidebar layout, docs collection and dynamic chapter routes, view transitions router and link prefetch |
| `app` | `.Server` output, middleware with request-id headers, JSON GET/POST endpoint, security headers and body-size limit |

Every template accepts `--docker` to switch to a server output plus `Dockerfile` and a systemd unit. See
[Getting started](getting-started.md#starter-presets) for an executable build check of `blog` and `docs`.
