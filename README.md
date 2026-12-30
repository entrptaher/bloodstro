<p align="center">
  <img src="design/brand/logo.svg" alt="Bloodstro" width="360">
</p>

<p align="center">
  <b>An Astro-style web framework written in Blood.</b><br>
  Server-rendered HTML, content collections, and interactive islands compiled to WebAssembly. Static files or one native server binary.
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <a href="https://github.com/anomalyco/blood"><img alt="Written in Blood" src="https://img.shields.io/badge/written_in-Blood-dc1f3a.svg"></a>
  <a href="docs/guides/getting-started.md"><img alt="Linux and macOS" src="https://img.shields.io/badge/platform-Linux_%26_macOS-lightgrey.svg"></a>
  <a href="https://codespaces.new/entrptaher/bloodstro"><img alt="Open in GitHub Codespaces" src="https://github.com/codespaces/badge.svg"></a>
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="#features">Features</a> ·
  <a href="#demos-and-examples">Examples</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#commands">Commands</a> ·
  <a href="#directory">Directory</a> ·
  <a href="#docs">Docs</a>
</p>

<p align="center">
  <img src="design/shots/home-1280.svg" alt="The Field Notes demo site built with Bloodstro, next to the same site built with Astro 7.5.3">
</p>

## Quickstart

You need Linux x86-64 or arm64 with glibc 2.34 or newer (Ubuntu 22.04, Debian 12, RHEL 9) or macOS 15+ on Apple Silicon, Clang 16+ and `wasm-ld` (`apt install clang lld` on Debian/Ubuntu), plus `git` and `curl`. Bloodstro is built against Blood 0.0.19, which it installs for you next to any other Blood version and without changing that version's default. The `npx` path needs Node 18+; Python 3 and Node are otherwise only needed for the test and benchmark suites.

Nothing to install locally: open the repository in a [GitHub Codespace](https://codespaces.new/entrptaher/bloodstro) and the devcontainer sets up `bloodstro` for you.

Or run it straight from GitHub — no npm account, no registry, nothing installed globally:

```text
npx --yes github:entrptaher/bloodstro new my-site
cd my-site
npx --yes github:entrptaher/bloodstro dev
```

<img src="design/shots/terminal.svg" alt="A trimmed transcript of a first run: npx installs the CLI once, creates a site, builds it in about ten seconds and starts the dev server" width="720">

Or install it once and call `bloodstro` directly:

```text
curl -fsSL https://raw.githubusercontent.com/entrptaher/bloodstro/HEAD/install.sh | sh
export PATH="$HOME/.blood/bin:$PATH"

bloodstro new my-site && cd my-site
bloodstro dev
```

`install.sh` installs the pinned Blood 0.0.19 toolchain when it is missing, then the CLI: a prebuilt binary when your platform has one, otherwise a build from source. The CLI compiles a site against the framework sources, so the installer keeps a shallow checkout in `~/.bloodstro/src` and puts a launcher in `~/.blood/bin`; set `BLOODSTRO_HOME` to point at your own tree. The launcher puts that toolchain first on its own `PATH`, so `bloodstro` works without exporting anything else and never picks up a different Blood version. The installer also prefetches the compiler's packages so your first build does not wait for them, stages downloads under `~/.bloodstro/tmp` so a small or RAM-backed `/tmp` cannot break the install, and tells you at the end if `clang` or `wasm-ld` is missing. In a checkout, `./install.sh doctor` reports anything missing, and [Build from source](#build-from-source) does it by hand.

`bloodstro info` shows which toolchain and framework tree the CLI actually used, and `rm -rf ~/.bloodstro ~/.blood/bin/bloodstro` removes the install again.

On the machine we tested, installing took 10 to 20 seconds depending on the load, and the first build of a new site about 10; a second project built in 0.4 seconds and an unchanged rebuild of the demo site in 0.9. Precompiling the framework once (`bash ~/.bloodstro/src/bloodstro/cli/scripts/seed.sh`, about 38 seconds and 321 MB) brings that first build down to 3.6 seconds; [Install](docs/guides/install.md) covers it.

`bloodstro new` starts a minimal site. `--template blog|docs|app` gives you a blog with RSS and sitemap, a docs site with a sidebar, or a server-rendered app with middleware and a JSON API, and `--docker` adds a Dockerfile. `bloodstro build` writes the site and `bloodstro preview` serves it.

## Features

A `.bstro` component is a Blood frontmatter block between `---` fences, followed by HTML-like markup:

```bstro
---
import Layout from "../layouts/Base.bstro"
import Counter from "../islands/Counter.bstro"
let langs = ["Blood", "HTML", "CSS"]
---
<Layout title="Hello">
  <h1>Hello from Bloodstro</h1>
  <ul>{langs.map { l => <li>{l}</li> }}</ul>
  <Counter client:visible start={0} />
</Layout>
```

`{expr}` is HTML-escaped by default, `<style>` is scoped to the component, and `client:*` compiles an island to WebAssembly.

- **Routing.** File-based routes with `[slug]`, `[...rest]`, `get_static_paths` and pagination, plus custom 404/500 pages, endpoints, redirects and middleware.
- **Components and styles.** Layouts, named slots with fallbacks, scoped CSS emitted as fingerprinted stylesheets, and hoisted scripts.
- **Content.** Markdown and MDX with heading ids, a table of contents and syntax highlighting; typed frontmatter, content collections, RSS and sitemaps.
- **Islands.** `client:load`, `client:idle`, `client:visible`, `client:media` and `client:only`. Hydration adopts the server-rendered DOM instead of rebuilding it.
- **Output.** Static files in `dist/` (optional `.br`/`.gz` copies), or one native server binary with ETag/304, HEAD, immutable caching for `/_bs/` assets and brotli/gzip negotiation.
- **Dev loop.** Incremental rebuilds, zero-downtime server handoff, SSE browser reload, CSS hot-swap without a full reload, and `bloodstro dev stop|status|logs`.
- **Extras.** `<Image>` optimization, view-transitions router and prefetch, i18n, typed env, CSP and security headers, cookies, sessions, database tables and queries, and a VS Code extension for `.bstro` and Blood.

See [Features, Astro parity, and known gaps](docs/guides/parity.md) and [`bloodstro/GAPS.md`](bloodstro/GAPS.md) for exact behavior.

## Demos and examples

Run `bloodstro integrations list` to browse the offline [integration catalog](docs/guides/plugins.md).
Open `/examples` in [Field Notes](bloodstro-demo/README.md) to try the demos.
See the [development handoff](RESUME.md) for the latest checkpoint and instructions for resuming on a new machine.
See [integration verification](docs/INTEGRATION_STATUS.md) for the tests, dependencies and external services still needed.
Build from the current source for features added after v0.1.1.

- **[Stillroom storefront](examples/storefront/README.md)** uses Blood and SQLite for accounts, [local verification, password recovery and authenticator sign-in](examples/storefront/AUTH.md). Members can [link a GitHub account](examples/storefront/GITHUB.md) for subsequent sign-ins. Connect Blood Shop for products, member baskets, hosted test checkout and [private orders](examples/storefront/ORDERS.md). The storefront and its tests run without Node or npm.
- **[Mail delivery](examples/mail-delivery/README.md)** can send Stillroom verification and reset codes through Resend. The Blood worker requires an explicit recipient list and defaults to off.
- **[CMS sync](examples/cms-sync/README.md)** fetches typed collections in a Blood worker and updates server-rendered pages. Failed refreshes leave the last successful snapshot available.
- **Standalone examples:** [`examples/`](examples) collects small buildable projects, including [`examples/minimal`](examples/minimal), [`examples/blog`](examples/blog) and [`examples/ssr`](examples/ssr), each with its own README. The four CLI presets (`minimal`, `blog`, `docs`, `app`) are also available through `bloodstro new <dir> --template <name>`.
- **Field Notes demo:** [`bloodstro-demo/`](bloodstro-demo) is a full blog and showcase site with Markdown and MDX posts, content collections, tags, pagination, search and counter islands, theming, RSS and sitemaps, middleware, and SSR or static builds.
- **Side-by-side twin:** [`astro-compare/`](astro-compare) builds the same site with Astro 7.5.3. Both demos serve a parity referee at `/compare` and a benchmark scorecard at `/compare/score`.

## Benchmarks

Bloodstro against Astro 7.5.3 (Node, single process) on the same Field Notes site:

| Metric | Bloodstro | Astro 7.5.3 |
| --- | ---: | ---: |
| Server RSS, idle / under load | 6.4 MB / 6.9 MB | 142 MB / 343 MB |
| Server cold start to first 200 | 0.011 s | 0.24 s |
| SSR requests/s on `/` (higher is better) | 1,721 | 1,231 |
| SSR p99 latency under load | 45.9 ms | 161.3 ms |
| Deploy artifact | 2.4 MB / 32 files | 127.2 MB / 10,282 files |
| Warm rebuild after editing one post | 0.87 s | 2.24 s |
| CSS per page (brotli) | 4.5 KB | 5.9 KB |

<sub>Recorded 2026-12-23 on a 6 vCPU Haswell VM (CSS row from the 2026-12-25 referee snapshot). <b>Provisional:</b> the final controlled benchmark and the tuned / Bun AOT Astro tracks have not been run yet. Astro currently wins cold build wall (2.81 s vs 13.25 s), cold build peak memory (450 MB vs 939 MB) and dev server start (3.29 s vs 11.81 s); Blood islands also ship WebAssembly modules, which are larger than Astro's small JavaScript bundles. Details and methodology: <a href="bench/SCOREBOARD.md">bench/SCOREBOARD.md</a>, <a href="bench/RESULTS.md">bench/RESULTS.md</a> and <a href="bench/README.md">bench/README.md</a>.</sub>

Feature parity against Astro 7.5.3 is tracked as checklist rows in [`docs/PARITY_PLAN.md`](docs/PARITY_PLAN.md): currently **154 ticked, 3 partial and 4 open of 161 checklist rows**. [`docs/guides/parity.md`](docs/guides/parity.md) explains what each status covers.

## Screenshots

| Blog post, side by side with the Astro twin | Islands: search, counter and theme toggle |
| --- | --- |
| <img src="design/shots/post-1280.svg" alt="Blog post: Bloodstro and Astro side by side" width="640"> | <img src="design/shots/islands.svg" alt="Islands running in the browser: search filtering, counter and theme toggle" width="640"> |

| Dev loop: live reload while editing | Home page on a phone, side by side with the Astro twin |
| --- | --- |
| <img src="design/shots/dev-loop.svg" alt="Dev server rebuilding and reloading the browser after an edit" width="640"> | <img src="design/shots/home-390.svg" alt="Home page on a phone: Bloodstro and Astro side by side" width="320"> |

## Commands

Run inside a project directory, or pass `[dir]` / `--root <dir>`. `bloodstro --help` prints the full flag list.

| Command | What it does |
| --- | --- |
| `bloodstro new <dir>` | Create a starter (`--template minimal\|blog\|docs\|app`, `--docker`) |
| `bloodstro dev` | Dev server with rebuild and live reload (`--port`, `--host`, `--open`, `--output`, `--background`; `dev stop\|status\|logs`) |
| `bloodstro build` | Build the site (`--output static\|server`, `--outDir`, `--force`, `--precompress`, `--timings`) |
| `bloodstro preview` | Serve `dist/` or run `dist/server` (`--port`, `--host`, `--open`, `--background`; `preview stop\|status\|logs`) |
| `bloodstro check` | Compile and type-check every page without writing `dist/` |
| `bloodstro sync` | Generate sources and content types in `.bloodstro/gen` without compiling |
| `bloodstro info` | Print toolchain, system and project setup details |
| `bloodstro add <recipe>` | Add deploy recipes (`static`, `standalone`, `docker`, `systemd`) or integrations (`robots`, `sitemap`, `alpine`, `partytown`) |
| `bloodstro create-key` | Generate a random `BLOODSTRO_KEY` for sessions and server-island props |
| `bloodstro db <cmd>` | Database commands (`push`, `execute`, `shell`, `verify`) for projects with `db/config.blood` |
| `bloodstro cache prune` | Trim the compile store (`--max-size`, `--older-than`, `--dry-run`) |
| `bloodstro docs`, `preferences`, `telemetry` | Astro-compatible extras: open the Astro docs, read and set preferences, toggle telemetry |

Common global flags: `--root <dir>`, `--config <path>`, `--mode <name>` (loads `.env.<mode>`), `--site <url>` and `--base <path>`.

## Directory

| Package or directory | Contents |
| --- | --- |
| [`bloodstro/cli`](bloodstro/cli) | The `bloodstro` command and the `.bstro` compiler |
| [`bloodstro/rt`](bloodstro/rt) | Runtime: request context, router, server, static assets, prerendering and dev reload |
| [`bloodstro/content`](bloodstro/content) | Markdown, frontmatter, content collections, syntax highlighting, MDX, RSS and sitemaps |
| [`bloodstro/islands`](bloodstro/islands) | Island SSR wrapper, browser loader, WebAssembly ABI and client runtime |
| [`bloodstro/extras`](bloodstro/extras) | Image optimization, code blocks, compression, security headers, minification, i18n, env and cookies |
| [`bloodstro/db`](bloodstro/db) | Typed database tables, queries, seeds and sessions (local SQLite and remote drivers) |
| [`bloodstro/loaders`](bloodstro/loaders) | Remote content loaders (JSON APIs, RSS/Atom feeds, GitHub releases, Notion, Airtable, PocketBase) |
| [`bloodstro/editor`](bloodstro/editor) | VS Code extension, TextMate grammars, snippets and LSP diagnostics for `.bstro` and Blood |
| [`bloodstro/conformance`](bloodstro/conformance) | Python black-box test harness comparing Bloodstro against a live Astro 7.5.3 server |
| [`bloodstro-demo`](bloodstro-demo) | "Field Notes" demo site built with Bloodstro |
| [`astro-compare`](astro-compare) | The same Field Notes site built with Astro 7.5.3 |
| [`examples`](examples) | Standalone example projects |
| [`bench`](bench) | Benchmark harness, results and scoreboard |
| [`docs`](docs) | User guides, configuration reference and parity notes |
| [`design`](design) | Brand assets, design tokens and showcase screenshots |
| [`scripts`](scripts) | Repository maintenance scripts, including the Markdown link checker |
| [`npm`](npm) | The `npx` entry point: installs Bloodstro on first run, then runs the CLI |
| [`.devcontainer`](.devcontainer) | Codespaces setup: installs the native tools and the CLI when a codespace is created |

## Docs

- [Documentation index](docs/README.md) and [Getting started](docs/guides/getting-started.md)
- [Configuration reference](docs/guides/configuration.md), [Deployment](docs/guides/deployment.md), [Migrating from Astro](docs/guides/migrating-from-astro.md)
- [Astro parity report](docs/guides/parity.md) and [Known gaps and Blood limitations](bloodstro/GAPS.md)
- [Contributing](CONTRIBUTING.md), [Security policy](SECURITY.md), [Changelog](CHANGELOG.md), [Code of Conduct](CODE_OF_CONDUCT.md)

## Build from source

<details>
<summary><b>Build the CLI and run the test suites</b></summary>

`build.sh` stages a private copy of the Blood workspace under `BS_WS` (default `~/.cache/bs-build/core-ws`) and copies the binary to `bloodstro/cli/out/bloodstro`.

```text
git clone https://github.com/entrptaher/bloodstro.git
cd bloodstro

curl -fsSL -o blood-install.sh https://github.com/anomalyco/blood/raw/refs/tags/v0.0.19/tools/install/install.sh && sh blood-install.sh --version 0.0.19
export PATH="$HOME/.blood/bin:$PATH"

bash bloodstro/cli/scripts/build.sh
export PATH="$PWD/bloodstro/cli/out:$PATH"
bloodstro version
```

Tests, from the repository root:

```text
bash bloodstro/cli/scripts/test.sh
(cd bloodstro/islands && blood test)
(cd astro-compare && npm ci)
ONLY=routing,render bash bloodstro/conformance/run.sh
bash bloodstro/conformance/run.sh
bash docs/check.sh
```

Browser island tests and browser conformance need a Playwright environment; see [CONTRIBUTING.md](CONTRIBUTING.md) for the full test matrix, conformance environment variables and build resource controls (`BLOOD_JOBS`, `BLOOD_CACHE_MAX_GB`).

</details>

## Good to know

Bloodstro is pre-alpha. Keep these limits in mind before relying on it:

- **Not for production.** Blood has no backward compatibility guarantee before 1.0, and its TLS and cryptography are unaudited. Do not use Bloodstro with sensitive production data. Read [SECURITY.md](SECURITY.md).
- **Parity is not complete.** 147 of 161 checklist rows are proven, 10 are partial and 4 are open. Known gaps: there is no Svelte renderer, `.vue` and `.svelte` single-file components are rejected at compile time, Markdown plugin hooks are Blood functions rather than JavaScript remark/rehype plugins, and the Vercel and Cloudflare adapters emit static output only. Details: [parity report](docs/guides/parity.md) and [`bloodstro/GAPS.md`](bloodstro/GAPS.md).
- **Islands cost WebAssembly bytes.** Each interactive island ships a `.wasm` module (plus a small shared loader), which is heavier than a tiny hand-written JavaScript script on simple pages.
- **Toolchain churn.** Blood itself moves quickly; Bloodstro is tested against Blood 0.0.19. Windows is not a supported target.

## Contributing

Contributions are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) for build setup, test commands and pull request expectations. Report security issues privately as described in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). Use it, fork it, and build something fast. Third-party code and fonts keep [their own notices](THIRD-PARTY-NOTICES.md); Blood itself is separately MIT licensed by its authors.
