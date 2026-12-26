# bloodstro.cli

The `bloodstro` binary: the `.bstro` compiler, the build and prerender pipeline, the dev server and the project
scaffolder. The entry point is `bloodstro.cli.main` (`package.blood`); the package depends on `bloodstro.content`
and `bloodstro.extras` and generates the site code that links `bloodstro.rt`.

## Commands

`bloodstro <command> [dir] [options]`, from the repository root or inside a project.

| Command | What it does |
|---|---|
| `new <dir>` | write a starter project (`--template minimal\|blog\|docs\|app`, `--docker`) |
| `build [dir]` | compile, prerender and write `dist/` |
| `dev [dir]` | rebuild on change, restart the server, reload the browser |
| `preview [dir]` | serve the build output |
| `check [dir]` | compile and type-check without building |
| `sync [dir]` | write the generated sources and content types to `.bloodstro/gen` without compiling |
| `info [dir]` | print the toolchain, system and project setup |
| `db <cmd> [args]` | run `bsdb` (`push`, `execute`, `shell`, `verify`) for a project with `db/config.blood` |
| `add <name> [dir]` | add a deploy target (`static`, `standalone`, `docker`, `systemd`) or an integration (`robots`, or a module in `integrations/`) |
| `create-key` | print a random `BLOODSTRO_KEY` for session signing and server island props |
| `docs` | open the Astro documentation website in a browser |
| `preferences <sub> [key] [value]` | `get`, `set`, `enable`, `disable`, `reset`, `list` (`--json`) project or `--global` preferences |
| `telemetry <cmd>` | `enable`, `disable` or `reset` the anonymous telemetry preferences |
| `cache prune` | trim the compile store (`--max-size 2G`, `--older-than 3d`, `--dry-run`) |
| `version` | print the version (also `--version`) |

`bloodstro dev|preview stop|status|logs [--follow]` act on the server a previous `--background` start recorded.

## Flags

| Flag | Applies to | Meaning |
|---|---|---|
| `--root <dir>` | all | project root (same as `[dir]`; default: the current directory) |
| `--config <path>` | all | config file, relative to the project root (default `bloodstro.config.blood`) |
| `--output server\|static` | build, dev, sync | override the config's output mode (`BLOODSTRO_OUTPUT` does too) |
| `--site <url>` | build, dev | override the config's `site` |
| `--base <path>` | build, dev | override the config's `base` |
| `--mode <name>` | project commands | the mode the site sees, which selects `.env.<name>` (default `development` in dev, `production` otherwise) |
| `--devOutput` | build | prerender with `NODE_ENV=development` |
| `--outDir <dir>` | build | write the output there (relative to the project root) |
| `--precompress` | build | also write `.br`/`.gz` copies of a static build (server builds always have them) |
| `--force` | build | clear `.bloodstro` caches and this project's compile databases first |
| `--timings` | build | print where the time went |
| `--verbose` | all | print the phase timings and more detail |
| `--silent` | build | print errors only |
| `--port <n>` | dev, preview | port (default 4321) |
| `--host [addr]` | dev, preview | listen on all addresses, or on `<addr>` (an IPv4 address, `localhost` or `::`) |
| `--open [path]` | dev, preview | open the site in the browser once it is ready |
| `--background` | dev, preview | start detached, logging to `.bloodstro/<command>.log` |
| `--force` | dev, preview | replace a server already running for this project |
| `--ignore-lock` | dev, preview | start even if one is running, untracked by `stop`/`status`/`logs` |
| `--allowed-hosts <list>` | dev, preview | comma-separated `Host` names to accept besides localhost and IPs (`true`: any) |

`bloodstro check` also takes `--watch`, `--minimumFailingSeverity`, `--minimumSeverity`, `--tsconfig` and
`--output json` (the diagnostics format, not an output mode).

## Source layout

Compiler, from a `.bstro` file to generated Blood under `.bloodstro/gen`:

| File | Role |
|---|---|
| `parse.blood`, `ast.blood` | split a component into frontmatter and template, and the template's node kinds |
| `front.blood` | frontmatter imports and declarations |
| `codegen.blood` | template to Blood: the generated `render` functions, their `needs` and their failure types |
| `gen.blood` | write the generated site packages, the content store data file and the island entries |
| `project.blood` | read `bloodstro.config.blood` into the build settings |
| `assetimport.blood` | build-time `?raw`, `?inline` and `import.meta.glob` equivalents |
| `configvirtual.blood` | `astro:config/client` and `astro:config/server` |
| `routeorder.blood` | route priority and the generated matcher for segments that mix text and parameters |
| `util.blood`, `diag.blood` | `CompileError` and shared helpers; `bloodstro check` options and diagnostics |

Build and output passes:

| File | Role |
|---|---|
| `build.blood` | run the compiler, the prerender and the output passes |
| `ssr.blood`, `fwbundle.blood` | UI framework islands: optional server rendering, and the `client:only` bundles |
| `islands.blood`, `islandops.blood` | Blood island sources, and the loader ops each page's island needs |
| `css.blood`, `cssout.blood`, `cssprune.blood`, `csssplit.blood` | minify, merge, prune and split the per-page CSS |
| `jslex.blood`, `jsbundle.blood` | tokenize, minify and bundle hoisted `<script>` blocks and imported modules |
| `builtins.blood` | the built-in `<Code>`, `<Image>` and `<Picture>` components |
| `sitemap.blood`, `transition.blood`, `transitionsclient.blood`, `tailwind.blood` | sitemap output, view transition CSS and client module, the Tailwind CSS pass |
| `post.blood`, `distprune.blood` | minify the prerendered pages, drop assets no output file refers to |
| `store.blood`, `storegc.blood` | the build-time content store, and garbage collection of the compile store |
| `adapters.blood`, `dbwire.blood` | deploy targets and `bloodstro add`; wiring of `bsdb` |
| `lockfile.blood`, `compile.blood` | dev/preview server lock files; helpers for a single-file server build |

Server and scaffolding: `dev.blood` runs `bloodstro dev` (this process owns the listening socket and runs the site
binary as a worker, one generation per successful build, so the port never stops accepting), `scaffold.blood` holds
the `new` templates, and `integrations.blood` compiles the integration modules listed in the config and runs their
hooks. `codegen_tests.blood` and `review2_tests.blood` are the unit tests `blood test` runs.

## Assets

- `assets/design/` holds the design tokens, the component styles and the fonts (`anton-400`, `bsmono-400/500/600`,
  with their OFL licenses). `bloodstro new` copies it to `public/design/` and the dev error overlay uses it;
  `scripts/sync-design.sh` refreshes it from `../design`.
- `assets/ssr-worker.mjs` is the Node worker that renders UI framework islands for prerendered pages: one JSON
  request per line on stdin, one JSON answer per line on stdout.

## Fixtures

`fixtures/site/` is a site that exercises routing and rendering, and `fixtures/e2e.sh` builds it and checks every
feature over HTTP, exiting non-zero on failure. It uses `E2E_TMP` for its scratch directory and picks a free block
of ten ports unless `PORT` is set.

## Building and testing

```text
bash bloodstro/cli/scripts/build.sh   # builds bloodstro/cli/out/bloodstro
bash bloodstro/cli/scripts/test.sh    # build.sh, `blood test`, then fixtures/e2e.sh
bash bloodstro/cli/fixtures/e2e.sh    # the end-to-end suite alone
bash bloodstro/cli/scripts/sync-design.sh
```

`build.sh` compiles from a private copy of the workspace members (`rt`, `islands`, `content`, `extras`, `cli`) in
`$BS_WS` (default `~/.cache/bs-build/core-ws`), so a change in one member cannot break the compiler build, then
copies the binary to `cli/out/bloodstro`. `test.sh` runs `blood test` in that copy and the end-to-end suite after
it. `scripts/perf.sh` measures cold, warm, edit and dev-start times against the budgets, and with `phases` writes
[BUILD_PHASES.md](BUILD_PHASES.md) and `BUILD_PHASES.json`; the numbers behind [BUILD_PERF.md](BUILD_PERF.md) come
from the same script.

## Documentation

- [Getting started](../../docs/guides/getting-started.md) and
  [Configuration](../../docs/guides/configuration.md): the command line and the config file.
- [Rendering](../../docs/guides/rendering.md) and [Deployment](../../docs/guides/deployment.md):
  output modes and deploy targets.
- [Plugins](../../docs/guides/plugins.md): the integration API.
- [Known gaps](../GAPS.md): including the build time and memory limits.
