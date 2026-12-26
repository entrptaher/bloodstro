# Contributing to Bloodstro

Bloodstro is an Astro-style web framework written in Blood. The framework lives in the
[`bloodstro/`](bloodstro/) workspace (`rt`, `cli`, `content`, `db`, `loaders`, `islands`, `extras`,
`editor`, `conformance`), with user docs in [`docs/`](docs/); [`bloodstro-demo/`](bloodstro-demo/) and
[`astro-compare/`](astro-compare/) are the same "Field Notes" site built with Bloodstro and Astro
7.5.3, used by benchmarks and the parity referee.

## Prerequisites

- Blood toolchain (`blood` on `PATH`, installed in `~/.blood`; see the README install snippet).
- Clang 16+ and `wasm-ld` (`apt install clang lld` on Debian/Ubuntu).
- Python 3 and Node (for conformance, browser tests and benchmarks). `npm` and `bun` are both used by
  parts of the harness.
- Optional standalone binaries used by specific build/conformance checks: `tailwindcss`
  (`TAILWINDCSS` env or `PATH`), `lightningcss` (`LIGHTNINGCSS` env or `PATH`), `esbuild` (`ESBUILD`
  env or `PATH`), `avifenc` (AVIF image encoding).

## Build the CLI

```bash
bash bloodstro/cli/scripts/build.sh        # -> bloodstro/cli/out/bloodstro
```

## Tests

Always test a freshly built CLI; `conformance/run.sh` builds its own private copy unless `NOBUILD=1`.

| suite | command |
|---|---|
| compiler/runtime unit tests + end-to-end fixture | `bash bloodstro/cli/scripts/test.sh` (`PORT=<base>` pins the e2e port block; unset picks a free block) |
| islands native tests | `(cd bloodstro/islands && blood test)` |
| islands browser tests (Playwright) | `bash bloodstro/islands/test/browser/run.sh` (expects a Python Playwright venv in `bloodstro/islands/.venv`: `python3 -m venv bloodstro/islands/.venv && bloodstro/islands/.venv/bin/pip install playwright`) |
| editor extension / LSP tests | `bash bloodstro/editor/test.sh` |
| Astro conformance (non-browser) | `(cd astro-compare && npm ci)` once, then `bash bloodstro/conformance/run.sh` |
| selected conformance areas | `ONLY=routing,render bash bloodstro/conformance/run.sh` |
| browser conformance areas | `BS_VISUAL=1 ONLY=compiler_islands bash bloodstro/conformance/run.sh` |
| documentation snippets | `bash docs/check.sh` (or pass a substring to run matching files/blocks) |

### Conformance environment notes

- `conformance/run.sh` is hermetic per run (`CONF_RUN_ID`): fixtures, compile store and logs live under
  `~/.cache/bs-conformance-runs/$CONF_RUN_ID` and are removed after a clean run.
- Parallel runs need distinct `CONF_PORT_OFFSET` values from `{0, 3000, 6000, 9000}`. A busy port stops
  the run up front.
- `CONF_FW=HEAD` tests the committed framework snapshot rather than uncommitted edits. Partial `ONLY=`
  runs overwrite `bloodstro/conformance/out/RESULTS.md` — that file is generated output, never commit it.

### Build resources

- Heavy builds use `BLOOD_JOBS` parallel compile jobs. On smaller machines set `BLOOD_JOBS=2` (or `1`) and
  keep `BLOOD_CACHE_MAX_GB` modest (for example `10`) to bound compile-store growth.
- Large runs such as `docs/check.sh` or a full conformance pass can take a long time; run them with generous
  timeouts and stop dev/preview servers when finished.

## Pull requests

1. Branch from `main`, keep changes focused, and do not push directly to `main`.
2. Add a test that fails before your change and passes after: a Blood `test` block (unit), a check in
   `bloodstro/cli/fixtures/e2e.sh` (end-to-end), or a `bloodstro/conformance/areas/` case compared
   against real Astro 7.5.3 for parity claims.
3. If behavior changes, update `docs/` (every fenced snippet is executed by `docs/check.sh`)
   and `bloodstro/STATUS.md` / `bloodstro/GAPS.md`. Keep the `parity.md` counts aligned with
   `docs/PARITY_PLAN.md` (`[x]` only with a real proof check).
4. Parity claims belong in `docs/PARITY_PLAN.md` and `bench/SCOREBOARD.md`. After changing either, refresh the
   compare snapshot with `BS_DEMO_SRC=$PWD bash bloodstro-demo/scripts/compare/build.sh <work-dir>`,
   commit it, and run `ONLY=demo_compare bash bloodstro/conformance/run.sh` to verify.
5. Do not commit build artifacts, `node_modules`, virtualenvs, `conformance/out/RESULTS.md`, agent session
   logs or scratch tooling. Keep checkbox lines in `docs/PARITY_PLAN.md` on their existing line numbers (cited by `docs/guides/parity.md`).
5. Vendored or ported code must use a permissive license (MIT, Apache-2.0, BSD, ISC, MPL-2.0, zlib,
   Unicode, CC0 — never GPL/LGPL/AGPL), keep its copyright headers, and be recorded in
   `THIRD-PARTY-NOTICES.md` in the same commit.
