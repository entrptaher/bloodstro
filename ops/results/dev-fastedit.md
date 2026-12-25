# t3-dev-fastedit results (`dev` text edits from startup-loaded strings files)

Branch `t3/dev-strings-fastedit`, based on `e0bb41784a9bfa97e029e77b377786216285f9e2` (`e0bb417`).
Never committed or pushed `main`/`master`; did not edit `PARITY_PLAN.md`, `SCOREBOARD.md`, `ops/AGENTS.md` or `REQUESTS.md`.
All heavy build/test/conformance/benchmark commands ran through `/data/workspace/dev/_work/bin/bsrun` with `BS_TIMEOUT=1150`,
one at a time, in the isolated worktree with private `BS_WS`/`BLOODSTRO_STORE`/`E2E_TMP`/`CONF_RUN_ID` and `CONF_PORT_OFFSET=3000`.
Never set `XDG_CACHE_HOME` or `BLOOD_PKG_CACHE`; never ran `blood cache prune`/`clean`; never touched `~/.cache/blood` contents or
other agents' processes/directories. No servers left running (all benchmark/conformance processes killed by own pgid / `lib.Site.stop`).

## 1. What changed and why

### Important HEAD context (honest baseline)

`e0bb417` already externalized dev static markup to `<cacheDir>/strings/<id>.txt` (`<byte length>:<bytes>` format) with a generated
`site/bs_strs.blood` module whose `load(id, n)` **read and decoded the strings file from disk on every page render**. At `e0bb417`
`strings/` lived outside `gen/` (`<cacheDir>/strings`), so plain text edits already
skipped `blood build` **from the second edit onward** — except that `dev.blood` recorded `built_sig = gsig` from **before**
`build_binary_report`/`ensure_lock` ran, while `blood build` updated `gen/package.lock` and `package.lock.toolchain` under `gen/`.
Result at HEAD: the **first plain text edit after every cold `dev` start re-ran `blood build`** (measured 3/4 `blood build skipped`
per 4 edits on every baseline run below; verified directly in `.bloodstro/dev.log`).

### This branch

Implements the exact format agreed in `REQUESTS.md:71` and the task brief, replacing the per-render disk reader:

- **Codec & runtime lookup** — new `bloodstro/rt/src/devstr.blood` (namespace `bloodstro.rt`):
  - `encode_dev_strings(chunks)` joins chunks with U+0001 (`\u{1}`) in emit order. Inside a chunk U+0002 escapes the next byte
    (`\u{2}\u{2}` for literal 0x02, `\u{2}\u{1}` for literal 0x01) so control characters/unicode round-trip losslessly.
  - `decode_dev_strings` (byte-wise, never traps on malformed trailing escapes), `load_dev_strings(dir)` (reads `<dir>/*.txt`
    once, ignores subdirs/non-`.txt`/unreadable files; missing dir -> `[]`).
  - `dev_str(units, unit, i, fallback)` and `dev_strs(units, unit, n)` (always returns `n` entries, padding `""`) so an absent
    `--strings` dir, missing unit or short file **never indexes out of bounds or crashes**.
  - 3 unit `test` blocks: codec round-trip (separators, U+0001/U+0002 runs, empty chunks, unicode), lookup fallback/padding,
    TempDir loader behavior.
- **Startup loading once per worker** (Blood has no globals):
  - `RunOpts.strings_dir` (`--strings <dir>`, default `""`) parsed in `rt/src/config.blood`.
  - `State.dev_strings: Vec<DevStringsUnit>` loaded once in `State.init` only when `opts.dev && !opts.strings_dir.is_empty()`
    (`rt/src/server.blood`), copied onto `Ctx.dev_strings` in `State.make_ctx` (`rt/src/ctx.blood`).
  - `dev.blood` `start_generation` passes `--strings '<cacheDir>/gen/strings'` to worker processes (and therefore preserves it
    across worker restarts of the same generation).
- **Codegen** — `cli/src/codegen.blood` (`compile_component_dev` with `dev=true` only):
  `let __S = bloodstro.rt.dev_strs(ctx.dev_strings, "<strings_id>", <n>)` instead of `site.bs_strs.load(...)`. Static text edits
  leave generated `.blood` sources byte-identical (unit test asserts `a.blood == b.blood`). Non-dev codegen still emits literal
  `out.raw("<h1>Hello</h1>")` and never references `dev_strs` — **production output/codegen unchanged**.
- **Generator** — `cli/src/gen.blood`:
  - Writes `bloodstro.rt.encode_dev_strings(u.compiled.strings)` to `<cacheDir>/gen/strings/<strings_id>.txt` via
    `write_if_changed` (only when `dev`), with stale `.txt` cleanup in that dir and legacy `<cacheDir>/strings` removal.
    (`<strings_id>` is the existing unit namespace stem `strings_id(file)`, e.g. `pages__index.txt`, `components__Badge.txt`.)
  - Removed `strings_file` and `strings_source` and stopped generating `site/bs_strs.blood` (stale generated `bs_strs.blood`
    from an older cache is removed by the existing `site/*.blood` cleanup; prod `generate` removes `gen/strings` if left by a
    prior dev run).
  - Strings live under `gen/strings/`, **outside** the `site` Blood package (`gen/site/`), never listed in `workspace.blood` deps
    or `package.lock`, and never staged into the Blood build package.
- **Dev supervisor** — `cli/src/dev.blood`:
  - `gen_signature` skips both `.blood/` and `strings/` (with a TempDir unit test).
  - `built_sig` and `last_sig_file` now record `post_sig = gen_signature(root)` computed **after** `build_binary_report`
    (which runs `ensure_lock`/`blood build` and updates `gen/package.lock*`), fixing the cold-start extra `blood build`.
    Plain text edit -> `reuse = true` -> prints `generated sources unchanged: blood build skipped`, reuses the binary, starts a
    new worker generation (new build id -> SSE `build` event on `/_bs/dev` -> client reload). `<style>`-only edits still take the
    `classify_change == "css"` path with `<id>.css` build id and CSS HMR.

## 2. Files touched (owned + cross-owner report)

Owned by this task's brief: `bloodstro/cli/src/{gen,codegen,dev}.blood`, new `bloodstro/rt/src/devstr.blood`,
new `bloodstro/conformance/areas/build_dev_fastedit.py` and helper `_build_dev_fastedit_browser.py`,
`ops/results/dev-fastedit.md`. (`dev.blood`/`gen.blood`/`codegen.blood` also appear under roster rows `build`/`compiler` in
`ops/AGENTS.md`; our task brief explicitly assigned them to this branch — lead should merge accordingly.)

Cross-owner touches kept minimal and reported per brief (included in the branch commit; ready to cherry-pick/apply by path):

| File | Owner in `ops/AGENTS.md` | Change |
|---|---|---|
| `bloodstro/rt/src/config.blood` | `rt` | `RunOpts.strings_dir` field (+doc), `--strings` arm in `RunOpts.parse`, 2 assert lines in existing `"run options parse"` test |
| `bloodstro/rt/src/server.blood` | `rt` | `State.dev_strings` field (+doc), `dev_strings:` init in `State.init` (trailing comma added to previous last field `rule_router`), `dev_strings: st.dev_strings.clone()` in `State.make_ctx` |
| `bloodstro/rt/src/ctx.blood` | `rt` | Exactly 1 field `pub dev_strings: Vec<DevStringsUnit> = []` (+1 doc line) — brief asked to keep `ctx.blood` near zero |
| `bloodstro/cli/src/codegen_tests.blood` | `compiler` | Updated existing dev strings test to expect `bloodstro.rt.dev_strs(ctx.dev_strings, "pages__t", 2)` and `bloodstro.rt.encode_dev_strings` |

Untracked symlinks used for local setup (`astro-compare/node_modules`, `bloodstro/islands/.venv` -> shared prebuilt browser venv
so Playwright browser checks run) are **not committed**. No third-party code added (all code written from scratch; permissive licenses).

## 3. Proofs: exact commands and counts

Common environment (from worktree root; `bloodstro/islands/.venv` symlinked to the shared browser venv for `BS_VISUAL=1`):

```bash
source ~/.cache/bs-dev-fastedit/env.sh   # sets BS_ROOT, BS_WS, BLOODSTRO_STORE, E2E_TMP, PATH(bsrun), TAILWINDCSS, LIGHTNINGCSS, ESBUILD, BLOOD_CACHE_MAX_GB=10
export BS_TIMEOUT=1150 CONF_PORT_OFFSET=3000 NOBUILD=1 CONF_FW=worktree BLOODSTRO=$PWD/bloodstro/cli/out/bloodstro BS_BROWSER_MAX_MB=3072
unset DISPLAY WAYLAND_DISPLAY
```

### Unit + e2e (`test.sh`)

```bash
PORT=24700 bash /data/workspace/dev/_work/bin/bsrun bash bloodstro/cli/scripts/test.sh
```

(`test.sh` runs `build.sh`, `blood test` in private `BS_WS`, then `cli/fixtures/e2e.sh`.) Result, exit code 0
(log `~/.cache/bs-dev-fastedit/test-final3.log`):

- Unit: `ok listed=0 picked=609 executed=122 passed=609 failed=0 skipped=0 refused=0 cached=487` -> **609 passed, 0 failed, 0 skipped**
  (baseline on `e0bb417` was 605 unit; +4 new tests: 3 in `devstr.blood`, 1 in `dev.blood`; the `codegen_tests.blood` dev strings test
  was updated in place). Also covers the extended `RunOpts.parse` assertions.
- E2E: `243 checks, 0 failed`.
- Note on flakiness: two earlier unpinned `PORT` runs gave `243 checks, 1 failed` while `blood test` passed 609/609.
  `e2e.sh:23-35` picks an unpinned port block by binding and immediately closing sockets (TOCTOU on a shared host where other
  agents bind ports concurrently). Standalone `e2e.sh` and `(blood test && e2e.sh)` gave `243 checks, 0 failed`, and pinning a
  pre-verified free block `PORT=24700` gave clean `rc=0` above.

### New `build_dev_fastedit` (with `BS_VISUAL=1` and pre-change `e0bb417` baseline binary)

Pre-change binary built from `git archive e0bb41784a9bfa97e029e77b377786216285f9e2` in an isolated dir (sha256
`0d7d64cb762daaa68e1157832ad5b15737c5035d4d94f100cb75497bc921735a`, stored at
`/data/home/.cache/bs-dev-fastedit/base-e0bb417/tree/cli/out/bloodstro`).

```bash
BS_VISUAL=1 CONF_RUN_ID=fastedit-bdf-final ONLY=build_dev_fastedit \
BS_BASELINE_BIN=/data/home/.cache/bs-dev-fastedit/base-e0bb417/tree/cli/out/bloodstro \
  /data/workspace/dev/_work/bin/bsrun bash bloodstro/conformance/run.sh
```

Result (`rc=0`, log `~/.cache/bs-dev-fastedit/conf-fastedit-final.log`, `RESULTS.md` snapshot saved to
`~/.cache/bs-dev-fastedit/RESULTS-fastedit-final.md`):

```
== 9 pass, 0 fail, 0 skipped ==
  build_dev_fastedit 8/8
  hermetic       1/1
```

Also green in an earlier round (`CONF_RUN_ID=fastedit-bdf-v6`, same 9/9). The 8 checks prove all five required properties:
1. Initial render has dynamic `{count * 3}-{who}` (`21-Ada`), escaped `{raw_html}` (`<b>&"x"</b>` -> escaped, no raw `<b>`), prop
   `Badge label="Badge & Co"`, and `gen/strings/<unit>.txt` files separated by U+0001 (>= 2 separators).
2. Plain `<h1>` text edit updates HTML, emits SSE `build` event on `/_bs/dev` with the new build id (`dt < 10` s), increases
   `blood build skipped` count **from edit #1**, leaves `bin/dev-last` sha256 and `package.lock` bytes unchanged.
3. `gen/strings` exists outside `gen/site`; no `strings/` or `bs_strs.blood` in `gen/site`; `package.lock` contains no `.txt`/`strings/`;
   `workspace.blood` has no strings package; legacy `.bloodstro/strings` absent.
4. Repeated text edits keep chunk indices, dynamic holes (`21-Ada`) and props aligned (2-consecutive-GET stability streaks to avoid
   single-stale-response races from an old worker in `accept()`).
5. Markup + HTML escaping (`Fish &amp; Chips "fresh" 'single' &lt;tag&gt; &nbsp; café ☃`) byte-identical `<main>` vs the verified
   pre-change `e0bb417` binary running the edited fixture (also falls back to prod build comparison when `BS_BASELINE_BIN` is unset).
6. Direct worker (`dev-last --worker <pid> --listen-fd <fd>`) with no `--strings` or a nonexistent strings dir answers HTTP 200,
   process stays alive, dynamic values still render (`21Ada`), props render; with `--strings` it renders full markup. All child
   processes are own pgids and SIGKILLed in `finally`.
7. `<style>`-only edit keeps CSS HMR fast path: build id ends `.css` (`bid.split(".")[1] == "css"`), new worker ready id matches SSE
   build id, new CSS (`rgb(200, 100, 50)` / equivalent minified/hex form) served in HTML or linked stylesheet.
8. Browser (`_build_dev_fastedit_browser.py` run under `lib.BROWSER_PY` so `lib.py`'s flock/headless/RSS guard applies; Chromium
   `--no-sandbox`): two `<h1>` text edits each cause a real page reload (`window.__mark` wiped) to the new heading with dynamic
   `#dyn == "21-Ada"` and `.badge` prop unchanged and zero `pageerror`s.

### New `build_dev_fastedit` without `BS_VISUAL` (non-browser green, browser skips cleanly)

```bash
CONF_RUN_ID=fastedit-bdf-nv2 ONLY=build_dev_fastedit /data/workspace/dev/_work/bin/bsrun bash bloodstro/conformance/run.sh
```

Result (`rc=0`): `== 8 pass, 0 fail, 1 skipped ==` -> `build_dev_fastedit 7/7 (+1 skipped)` (`hermetic 1/1`). All 7 non-browser checks
pass with **0 non-browser skips**; only the browser check skips with `(needs a browser: set BS_VISUAL=1)`.

### Existing `dev` and `build_dev_hmr` with `BS_VISUAL=1`

```bash
BS_VISUAL=1 CONF_RUN_ID=fastedit-dev-hmr ONLY=dev,build_dev_hmr /data/workspace/dev/_work/bin/bsrun bash bloodstro/conformance/run.sh
```

Result (`rc=0`, `~/.cache/bs-dev-fastedit/conf-dev-hmr.log`, `RESULTS-dev-hmr.md` saved):

```
== 24 pass, 0 fail, 0 skipped ==
  build_dev_hmr  3/3
  dev            20/20
  hermetic       1/1
```

Includes CSS HMR without reload, island re-mount, markup reload, SSE build event before rebuild completes (`no reload race`),
5-quick-save burst convergence and `dev: measured timings recorded`.

### CLI/compiler sanity: `compiler_check`

```bash
BS_VISUAL=1 CONF_RUN_ID=fastedit-compiler-check ONLY=compiler_check /data/workspace/dev/_work/bin/bsrun bash bloodstro/conformance/run.sh
```

Result (`rc=0`, `~/.cache/bs-dev-fastedit/conf-compiler-check.log`, `RESULTS-compiler-check.md` saved):

```
== 8 pass, 0 fail, 0 skipped ==
  compiler_check 7/7
  hermetic       1/1
```

(`hermetic` also passes in every run above; static literal audit clean — `build_dev_fastedit` names no locations outside its run dir.)

## 4. Measured before/after dev text-edit timings

Why an equivalent loop instead of `devedit.sh` / `perf.sh devedit` verbatim:
- `bloodstro/cli/scripts/devedit.sh` hardcodes `/home/ubuntu/.cache/bs-compiler/env.sh`, `/home/ubuntu/dev` and `/home/ubuntu/.cache/...`
  and ends with `pkill -P` (forbidden cross-process cleanup risk).
- `perf.sh devedit` exports `XDG_CACHE_HOME="$W/xdg"` — explicitly forbidden by this task's machine discipline because it breaks
  shared `~/.cache/blood` provenance receipts.

Both loops below therefore reproduce `devedit.sh`'s method (edit `<h1>` text of a page, poll HTTP until the new token is served,
`BLOODSTRO_DEV_QUICK=0`, kill only own pgid), without overriding `XDG_CACHE_HOME` or `BLOOD_PKG_CACHE`, via `bsrun`.
Both use the **verified `e0bb417` binary** (`bloodstro-e0bb417-bin`, sha256 `0d7d64cb...`) and our binary, with explicit
`BLOODSTRO_HOME` per binary (`base-e0bb417/tree` for baseline so its `_fw` framework sources are also `e0bb417`, worktree `bloodstro/`
for after) — without this, a binary outside `<fw>/cli/out` falls back to `framework_home()`'s hardcoded `/home/ubuntu/dev/bloodstro`
(`build.blood:432`), which is an older framework snapshot lacking `extras.img.is_svg` and fails on demo.

### 3-run median benchmark on `bloodstro-demo` `/about` (same method as `devedit.sh`)

Script: `~/.cache/bs-dev-fastedit/measure_ab.py` (results JSON `~/.cache/bs-dev-fastedit/demo-ab-results.json`, log `demo-ab.log`).
Fresh `git archive HEAD bloodstro-demo` copy and fresh private `BLOODSTRO_STORE` per run; 3 cold-start runs per binary,
**interleaved** before/after (`b0,a0,b1,a1,b2,a2`) to share machine load; 4 `<h1>` text edits per run (`sleep 1` + 1 s settle after
cold start, poll `http://localhost:<port>/about` every 20 ms).

| Metric (3 runs per binary) | Before (`e0bb417`) | After (branch) |
|---|---|---|
| `blood build skipped` per 4 edits (each run) | **3, 3, 3** (1st edit after cold start runs `blood build`) | **4, 4, 4** (every text edit skips `blood build`) |
| Per-run median of last 3 edits (s) | 0.1558, 0.1886, 0.1598 | 0.2011, 0.2279, 0.2123 |
| **3-run median of those run medians (s)** | **0.1598** (159.8 ms) | **0.2123** (212.3 ms) |
| Median of all 9 post-warmup edits (s) | 0.1833 | 0.2226 |
| Median 1st edit after cold start (s) | 0.2039 | 0.3178 |
| Server `rebuilt in` median across logged lines (ms) | 579 | 585 |
| Cold start to first 200 median (s) | 8.654 | 9.282 |

### Supplementary 3-page and 24-page fixtures (`measure.py`, 1 cold-start run of 4 edits each, median of last 3)

| Fixture | Before median of last 3 (s) / skips | After median of last 3 (s) / skips | Cold start before -> after (s) |
|---|---|---|---|
| Small: 3 pages, 6 sections/page | 0.1241 / 3 of 4 | 0.0788 / 4 of 4 | 3.696 -> 3.366 |
| Heavy: 24 pages, 28 sections/page | 0.0869 / 3 of 4 | 0.1833 / 4 of 4 | 3.692 -> 3.297 |

### Honest interpretation

- **Client-visible text edit is well under SCOREBOARD #14's 0.5 s budget in both** (3-run median 0.16 s before, 0.21 s after on demo;
  0.08–0.18 s on synthetic fixtures). Both eliminate `blood build` from steady-state text edits (~350–580 ms server rebuild with no
  native compile).
- **What this branch actually changes vs `e0bb417`:**
  1. Removes the cold-start extra `blood build`: `blood build` skip rate per 4 edits goes from 3/4 (every baseline run) to 4/4
     (every branch run), saving one full native compile (~0.7 s server time) on the first save after `dev` starts.
  2. Replaces per-request `site.bs_strs.load` disk read + length-prefix decode in **every page render** with one startup load into
     `State`/`Ctx` (`dev_strs` over an in-memory `Vec`), removes the generated `site/bs_strs.blood` module and `strings_file`/
     `strings_source` codegen helpers, and moves files to the `REQUESTS.md:71` format (`gen/strings/<stem>.txt`, U+0001 chunks).
  3. Each worker reads a **consistent snapshot** of all units' strings at startup, instead of old and new workers concurrently
     reading strings files being rewritten mid-generation (on HEAD the old worker can serve new strings bytes from disk before its
     own rebuild/handoff finishes — which is also why HEAD's client-visible first byte can appear ~0.04 s earlier on non-idle load).
- Wall-clock deltas of ±0.04–0.09 s here are within same-binary host noise: re-running the **identical** baseline binary on the small
  fixture in two sessions produced `median_3_s` of 0.1608 s and 0.1012 s (load averages on this shared multi-agent host vary widely).
  Cold starts (~8–13 s on demo during benchmarking vs ~3–3.7 s on synthetic fixtures) likewise reflect concurrent host load.

## 5. Proposed `PARITY_PLAN.md` / `SCOREBOARD.md` note (for lead — NOT edited by this branch)

- `PARITY_PLAN.md` L86 (dev strings file mention inside compile-time row): append
  `dev strings file landed on t3/dev-strings-fastedit: <cacheDir>/gen/strings/<strings_id>.txt (U+0001 chunks, U+0002 escape), loaded once per worker via --strings into State/Ctx (bloodstro.rt.dev_strs); site.bs_strs.blood and per-render file reads removed; prod unchanged; gen_signature excludes strings/ and records post-blood-build signature so text edits skip blood build from edit #1 (4/4 vs 3/4 at e0bb417). Proofs: unit 609/609 + e2e 243/243, build_dev_fastedit 8/8 (BS_VISUAL=1, 0 skip; non-visual 7/7 with clean browser skip), dev 20/20, build_dev_hmr 3/3, compiler_check 7/7; demo about edit 3-run median 0.21 s (budget <0.5 s).`
- `PARITY_PLAN.md` L103 / `SCOREBOARD.md` #14 (`perf.sh` dev edit budget): note that `dev` text edits now skip `blood build` on **every**
  text edit including the first after cold start, and client-visible edit wall medians measured by the `devedit.sh`-equivalent loop
  are 0.21 s (demo `about.bstro`) and 0.08–0.18 s (3/24-page fixtures) on a shared non-idle host. (`perf.sh edit` for production
  `bloodstro build` warm rebuilds is a separate path and was not changed by this branch.)
