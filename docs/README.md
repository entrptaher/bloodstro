# Bloodstro documentation

Bloodstro is an Astro-style web framework written in [Blood](https://github.com/anomalyco/blood):
`.bstro` components, file-based routing, Markdown and MDX content collections, islands compiled to
WebAssembly, static output or a single native server binary.

## Start here

- [Integration verification](INTEGRATION_STATUS.md) covers accounts, payments, live content and the demo sites.
- [Install](guides/install.md): install the `bloodstro` CLI and its prerequisites
- [Getting started](guides/getting-started.md): create a project (`minimal`, `blog`, `docs`, `app` starter presets), dev server, your first page
- [Configuration reference](guides/configuration.md): every field of `bloodstro.config.blood`

## Build a site

- [Routing](guides/routing.md): pages, dynamic routes, `get_static_paths`, pagination, 404, priority, trailing slashes
- [Components](guides/components.md): `.bstro` syntax, frontmatter, `ctx`, expressions, attributes, props, slots
- [Layouts](guides/layouts.md): page shells, nesting, Markdown layouts
- [Content collections](guides/content-collections.md): typed frontmatter, queries, RSS
- [Markdown and MDX](guides/markdown-mdx.md): Markdown pages, highlighting, MDX components
- [Islands and client directives](guides/islands.md): Blood islands in wasm, `client:load|idle|visible|media|only`
- [Styles and scripts](guides/styles-and-scripts.md): scoped CSS, global CSS, `define:vars`, hoisted scripts
- [Built-in components](guides/built-in-components.md): `<Code>`, `<Image>`, `<Picture>`
- [Endpoints](guides/endpoints.md): JSON/XML/any response, methods, prerendering
- [Middleware](guides/middleware.md): `before` / `after`, locals, early responses
- [Redirects](guides/redirects.md): config redirects, static redirect pages, `ctx.redirect`
- [Rendering modes](guides/rendering.md): static vs server output, `export prerender`
- [Plugins and integrations](guides/plugins.md): `bloodstro add` recipes, integration hooks, `IntegrationApi`, starter presets
- [Integrations](guides/integrations.md): build-time loaders (Contentful, Strapi, Payload and others), the database, sessions, native Blood accounts and Blood Shop

## Ship and maintain

- [Deployment](guides/deployment.md): static hosts and nginx, the single binary, Docker
- [Migrating from Astro](guides/migrating-from-astro.md): file and API mapping, JavaScript to Blood
- [Astro parity](guides/parity.md): every Astro 7.5.3 feature with works / partial / missing
- [Troubleshooting](guides/troubleshooting.md): known problems and workarounds

## How these docs are checked

Every code block in these pages is executed by `docs/check.sh`; see [CONTRIBUTING.md](../CONTRIBUTING.md)
for how to run it. The snippet checker needs ports 4431 to 4438 free.
