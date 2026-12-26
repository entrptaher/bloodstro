# Contributing to Bloodstro

Bloodstro is an Astro-style web framework written in Blood. The framework lives in the
[`bloodstro/`](bloodstro/) workspace (`rt`, `cli`, `content`, `db`, `loaders`, `islands`, `extras`,
`editor`, `conformance`), with user docs in [`docs/`](docs/). [`bloodstro-demo/`](bloodstro-demo/) and
[`astro-compare/`](astro-compare/) are the same "Field Notes" site built with Bloodstro and Astro
7.5.3, used by benchmarks and the parity referee.

## Prerequisites

- Blood toolchain (`blood` on `PATH`, installed in `~/.blood`). Bloodstro is built against Blood 0.0.19;
  see [Getting started](docs/guides/getting-started.md) or the [README quickstart](README.md#quickstart).
- Clang 16+ and `wasm-ld` (`apt install clang lld` on Debian/Ubuntu).
- Python 3 and Node (for conformance, browser tests and benchmarks). `npm` and `bun` are both used by
  parts of the benchmark and variant harness.
- Optional standalone binaries used by specific build/conformance checks: `tailwindcss`
  (`TAILWINDCSS` env or `PATH`), `lightningcss` (`LIGHTNINGCSS` env or `PATH`), `esbuild` (`ESBUILD`
  env or `PATH`), and `avifenc` (AVIF image encoding).

## Build the CLI

Run from the repository root:

```bash
bash bloodstro/cli/scripts/build.sh        # -> bloodstro/cli/out/bloodstro
```

`build.sh` stages a private copy of the workspace under `BS_WS` (default `~/.cache/bs-build/core-ws`)
so unrelated changes in sibling packages cannot break the CLI build.

## Tests

Run test commands from the repository root against a freshly built CLI. `bloodstro/conformance/run.sh`
builds its own private CLI copy unless `NOBUILD=1` is set.

| suite | command |
|---|---|
| compiler/runtime unit tests + end-to-end fixture | `bash bloodstro/cli/scripts/test.sh` (`PORT=<base>` pins the e2e port block; unset picks a free block) |
| islands native tests | `(cd bloodstro/islands && blood test)` |
| islands browser tests (Playwright) | `BS_VISUAL=1 bash bloodstro/islands/test/browser/run.sh` (skipped without `BS_VISUAL=1`; one-time setup: `python3 -m venv bloodstro/islands/.venv && bloodstro/islands/.venv/bin/pip install playwright && bloodstro/islands/.venv/bin/playwright install --with-deps chromium`) |
| editor extension / LSP tests | `bash bloodstro/editor/test.sh` |
| Astro conformance (non-browser) | `(cd astro-compare && npm ci)` once, then `bash bloodstro/conformance/run.sh` |
| selected conformance areas | `ONLY=routing,render bash bloodstro/conformance/run.sh` (names match files in `bloodstro/conformance/areas/`) |
| browser conformance areas | `BS_VISUAL=1 ONLY=compiler_islands bash bloodstro/conformance/run.sh` |
| security conformance areas | `ONLY=security_advisories,security_defaults,security_injection bash bloodstro/conformance/run.sh` |
| documentation snippets | `bash docs/check.sh` (pass a substring to run matching pages or blocks) |
| Markdown links and referee unit tests | `python3 scripts/check_links.py` and `python3 bloodstro-demo/scripts/compare/score_test.py` |

### Conformance environment notes

- Each run is isolated by `CONF_RUN_ID`: fixtures, compile store and logs live under
  `~/.cache/bs-conformance-runs/$CONF_RUN_ID` and are removed after a clean run.
- Parallel runs need distinct `CONF_PORT_OFFSET` values from `{0, 3000, 6000, 9000}`. A busy port stops
  the run up front.
- `CONF_FW=HEAD` tests the committed framework snapshot rather than uncommitted edits. Partial `ONLY=`
  runs write generated reports to gitignored `bloodstro/conformance/out/`; full runs write
  `bloodstro/conformance/RESULTS.md` and `FAILURES.md` locally. Treat these reports as local test output.

### Build resources

- Limit parallel compiler jobs with `BLOOD_JOBS` (for example `BLOOD_JOBS=2` on smaller machines) and
  cap Blood build cache growth with `BLOOD_CACHE_MAX_GB` (for example `BLOOD_CACHE_MAX_GB=10`).
- `build.sh` stages in `BS_WS` (default `~/.cache/bs-build/core-ws`); point `BS_WS` at a local disk
  directory with enough free space if you override it.
- Full `bash docs/check.sh` and full conformance runs build many small sites and can take a while; give
  them generous timeouts and stop any dev or preview servers you started when finished
  (`bloodstro dev stop` / `bloodstro preview stop`).

## Pull requests

1. Branch from `main`, keep changes focused, and do not push directly to `main`.
2. Add a test that fails before your change and passes after: a Blood `test` block (unit), a check in
   `bloodstro/cli/fixtures/e2e.sh` (end-to-end), or a `bloodstro/conformance/areas/` case compared
   against real Astro 7.5.3 for parity claims.
3. If behavior changes, update `docs/` (snippets are executed by `bash docs/check.sh`) and update
   [`docs/guides/parity.md`](docs/guides/parity.md) or [`bloodstro/GAPS.md`](bloodstro/GAPS.md) where
   relevant. Keep the `parity.md` counts aligned with `docs/PARITY_PLAN.md` (`[x]` only with a real
   proof check).
4. Parity claims belong in `docs/PARITY_PLAN.md`. If you change parity or scoreboard inputs, refresh the
   compare snapshot with `bash bloodstro-demo/scripts/compare/build.sh <work-dir>` (it exports `HEAD`
   and regenerates `src/data/compare/**` in both demo twins), commit the regenerated data, and run
   `ONLY=demo_compare bash bloodstro/conformance/run.sh` to verify.
5. Do not commit build artifacts, `node_modules`, virtualenvs, `bloodstro/conformance/out/`, personal
   session logs or scratch tooling. Keep checkbox lines in `docs/PARITY_PLAN.md` on their existing line
   numbers (line numbers are cited by `docs/guides/parity.md`).
6. Vendored or ported code must use a permissive license (MIT, Apache-2.0, BSD, ISC, MPL-2.0, zlib,
   Unicode, CC0 — never GPL/LGPL/AGPL), keep its copyright headers, and be recorded in
   `THIRD-PARTY-NOTICES.md` in the same commit.
