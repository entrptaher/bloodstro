# Changelog

All notable changes to Bloodstro are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- The offline `bloodstro integrations` catalog supports search, local hook discovery and installation of supported recipes.
- Stillroom adds local verification, password recovery, authenticator sign-in, recovery codes and private order receipts. Reading room refreshes a typed collection with a native Blood worker.
- Stillroom supports GitHub OAuth sign-in after password-confirmed linking. Members with MFA still need their second factor.
- An optional Blood worker sends Stillroom codes through Resend to approved recipients. Delivery defaults to off.
- Field Notes adds an Earth gallery, bilingual atlas, searchable handbook, guestbook dashboard and interactive component playground under [the examples index](bloodstro-demo/README.md#explore-the-examples).
- Text endpoints can publish intermediate response chunks. Templates report direct secret or unknown literal environment reads at their source line.
- Markdoc collections render tags through Blood functions and pure template components. Direct Markdown pages apply configured frontmatter hooks. File loaders can watch external inputs during development.

### Fixed

- Static builds reuse the site program for text edits. The build profiler can measure generated file sizes and check times.
- Hoisted imports resolve under custom source directories. Concurrent sitemap callback builds use separate compiler databases.
- Invalid required production secrets fail the request that reads them. An unsuccessful Sätteri render can be retried after installing the missing dependency.

## [0.1.1] - 2026-12-30

### Added

- Build-time Contentful, Strapi and Payload readers and a Dispatch magazine example with recorded responses.
- The standalone server supports `--in-process` for direct serving without a shell supervisor.
- [Stillroom](examples/storefront/README.md), a server-rendered example with native Blood accounts,
  SQLite sessions and optional Blood Shop integration for a catalog, baskets and test checkout.

### Fixed

- Requests carrying credentials bypass the route cache. Remote Hrana transactions now use independent streams.

- A restarted server ignores earlier route cache snapshots, including files written before the
  credential bypass fix. Stop old workers and discard any old `.bs-cache.json` before deploying.
- The client router uses the browser HTTP cache for prefetch. Responses marked `no-store` are fetched
  again on navigation, so signing out no longer leaves a private page in a JavaScript map.

- The installer always installs and uses the pinned Blood 0.0.19 toolchain, even when another Blood
  version is already on `PATH`, and a build from source no longer picks up that other version. The
  build, test, seed, e2e, conformance and docs-check entry points prefer that toolchain too.
- `npx` runs the `install.sh` that ships in the package instead of downloading one, it checks for
  Node 18+, `bash`, `git` and `curl` before installing, and it no longer reports success when the
  install failed.
- The prebuilt binary, its checksums and the framework tree now come from a single release, and an asset
  without a published checksum is no longer installed unverified.
- A release binary whose checksum cannot be verified at all (the sums cannot be downloaded, or the
  machine has no `sha256sum` or `shasum`) is no longer installed silently; `BLOODSTRO_ALLOW_UNVERIFIED=1`
  opts in.
- The documented Linux requirement is glibc 2.34 or newer, which is what the prebuilt CLI is linked
  against; on an older Linux the installer builds the CLI from source.
- `install.sh` no longer builds whatever `bloodstro/` happens to be in the current directory when it is
  piped in (`curl | sh`), the launcher it writes quotes its paths, a framework tree that is already at
  the release tag is left alone, and `BLOODSTRO_HOME` builds the CLI from that tree instead of
  downloading a release binary into it.
- `./install.sh doctor` also checks `git` and `curl`, reports `wasm-ld`, `rsync` and `brotli` as
  optional, and its Blood hint keeps another default Blood version as the default.
- A release is published only when every Linux build succeeded, the release workflow pins the Blood
  installer to the `v0.0.19` tag, and only the two publish jobs get write access to the repository.
- The Codespaces devcontainer builds the CLI from the branch that was opened instead of installing the
  latest release.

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
