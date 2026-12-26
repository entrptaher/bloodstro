# Changelog

All notable changes to Bloodstro are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.1.0] - 2026-12-26

### Added

- Static site generation (`build --output static`) and native SSR server output (`build --output server`),
  plus on-demand hybrid pages and endpoints.
- Islands architecture with Blood-compiled WebAssembly components and `client:*` directives, including
  framework integrations (React, Vue, Svelte, Solid, Preact, Alpine-style directives via integrations).
- Content layer with Markdown, MDX, Markdoc, content collections, schemas, local and remote loaders, RSS and
  sitemap generation.
- Client router, view transitions, prefetching, `<Image>` optimization (including remote allowlisting and
  AVIF via `avifenc`), fonts, i18n, and environment variable handling.
- Dev server with hot module replacement for CSS and island re-mounting, plus `add`, `info`, `sync`, `check`,
  `create-key` and background `preview`/`dev` lifecycle commands.
- SQLite and remote Hrana database support, sessions, actions, and middleware.
- Editor tooling: `.bstro` grammar and VS Code extension with LSP.
- Security hardening tested against Astro's published security advisories (`GHSA-*`) side by side with Astro
  7.5.3, documented in [SECURITY.md](SECURITY.md).
- Conformance suite comparing Bloodstro against real Astro 7.5.3, benchmark harness (`bench/`) and the
  twin "Field Notes" showcase sites (`bloodstro-demo/`, `astro-compare/`).

### Known limitations

- Pre-alpha: depends on the Blood compiler, which has no backward compatibility before 1.0 and unaudited
  TLS/crypto. Not recommended for production use with sensitive data.
- Cold build time and peak memory remain higher than Astro on small static sites; see
  [docs/guides/parity.md](docs/guides/parity.md) and [bench/RESULTS.md](bench/RESULTS.md) for measured numbers.
