# Bloodstro documentation

Bloodstro is an Astro-style web framework written in [Blood](https://github.com/anomalyco/blood):
`.bstro` components, file-based routing, Markdown and MDX content collections, islands compiled to
WebAssembly, static output or a single native server binary.

## Start here

- [Getting started](guides/getting-started.md): install Blood, build `bloodstro`, create a project (`minimal`, `blog`, `docs`, `app` starter presets), dev server

## Core concepts

- [Routing](guides/routing.md): pages, dynamic routes, `get_static_paths`, pagination, 404, priority, trailing slashes
- [Components](guides/components.md): `.bstro` syntax, frontmatter, `ctx`, expressions, attributes, props, slots
- [Layouts](guides/layouts.md): page shells, nesting, Markdown layouts
- [Styles and scripts](guides/styles-and-scripts.md): scoped CSS, global CSS, `define:vars`, hoisted scripts
- [Islands and client directives](guides/islands.md): Blood islands in wasm, `client:load|idle|visible|media|only`
- [Content collections](guides/content-collections.md): typed frontmatter, queries, RSS
- [Markdown and MDX](guides/markdown-mdx.md): Markdown pages, highlighting, MDX components
- [Endpoints](guides/endpoints.md): JSON/XML/any response, methods, prerendering
- [Middleware](guides/middleware.md): `before` / `after`, locals, early responses
- [Redirects](guides/redirects.md): config redirects, static redirect pages, `ctx.redirect`
- [Built-in components](guides/built-in-components.md): `<Code>`, `<Image>`, `<Picture>`
- [Configuration reference](guides/configuration.md): every field of `bloodstro.config.blood`

## Guides

- [Rendering modes](guides/rendering.md): static vs server output, `export prerender`
- [Deployment](guides/deployment.md): static hosts and nginx, the single binary, Docker
- [Migrating from Astro](guides/migrating-from-astro.md): file and API mapping, JavaScript to Blood
- [Plugins and integrations](guides/plugins.md): `bloodstro add` recipes, integration hooks, `IntegrationApi`, starter presets
- [Troubleshooting](guides/troubleshooting.md): known problems and workarounds
- [Astro parity](guides/parity.md): every Astro 7.5.3 feature with works / partial / missing

## How these docs are checked

Every code block in these pages is executed by `docs/check.sh`: Bloodstro files are written into a fresh
`bloodstro new` project and built (or must fail with the quoted message), `expect` blocks assert on the
built files or on HTTP responses from `bloodstro preview`, and `sh run` blocks run as shell scripts.
Blocks tagged `text`, `nginx`, `ini` or `dockerfile` are listings and are not run on their own (the nginx
and Docker files are run by the shell blocks next to them).

```text
bash docs/check.sh              # all pages; exit status 1 if any snippet fails
bash docs/check.sh routing      # only snippets whose page:line contains "routing"
DOCS_DEBUG=1 bash docs/check.sh deployment   # trace shell snippets
```

Requirements: `python3`, `curl`, `nginx` (deployment page) and Docker (deployment page; `sudo -n docker`
is used when the docker socket is not accessible). Ports 4431 to 4438 must be free.
