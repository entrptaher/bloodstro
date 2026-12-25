# Compiler round 6: slots, `server:defer`, `client:media` and `prefetch` results

## Branch and commits

- Branch: `t3/bs-compiler-r6-fix` (created off `origin/main` `8b42da2`, then merged `origin/t3/bs-compiler-kmodel-slots-server-defer-r6` `7469ca3` with `git merge --no-ff` as merge commit `db92806`, conflict-free).
- Code-verified HEAD: `5b1a7a24061c9096c07f717edcbba307f3f47be4`
  - `fc1ada0` — compiler slot codegen + slots/media-prefetch conformance fixes + single-MQL `client:media` loader and regenerated islands loader artifacts.
  - `5b1a7a2` — browser probe URL fix in `bloodstro/conformance/areas/_compiler_r6_mp_browser.py` (Astro probe now opens `/media/`).
- This report is committed on top as a docs-only commit (`ops/results/compiler.md` only). `CONF_FW=HEAD` archives `bloodstro/` from `HEAD`; because this commit does not touch `bloodstro/`, `git archive` of `bloodstro/` at the report commit SHA is byte-identical to the verified `5b1a7a2` tree.

## Environment and discipline

- Setup: `bash ops/wt-setup.sh compfix`, `source $HOME/.cache/bs-compfix/env.sh`, `export BLOOD_CACHE_MAX_GB=10`. `BS_ROOT=/data/home/.cache/bs-compfix`. We never set `XDG_CACHE_HOME` and never ran `blood cache prune`.
- Every build/test/conformance command below ran synchronously in a foreground Bash call (`timeout: 600000`) through `/data/workspace/dev/_work/bin/bsrun` with `BS_TIMEOUT` set (and `BS_TIMEOUT=560` inside the command). No background `&` or `run_in_background: true` runs; no `pkill` and no processes belonging to others were killed.
- `CONF_PORT_OFFSET` values used: `6000` and `9000` (both free-preflighted, final runs), `0` (browser runs, default base ports 20000-23079 free). An earlier run with offset `3000` collided on ports 25936-25937 with another agent's live server (pid 349510); we left that server untouched and switched to offset `6000`.
- No files in `PARITY_PLAN.md`, `REQUESTS.md`, `ops/ZERO-GAPS.md`, `ops/AGENTS.md`, `SCOREBOARD.md`, `STATUS.md` were edited. No `node_modules` or venv symlinks are committed (untracked `astro-compare/node_modules` left untracked; a temporary `bloodstro/islands/.venv` symlink used only for the `BS_VISUAL=1` runs was deleted before committing).

## Commands, port offsets, counts and logs

### 1. `bloodstro/cli/scripts/test.sh` (required check 1) — PASS, exit 0

Command (run on HEAD `5b1a7a24061c9096c07f717edcbba307f3f47be4`):

```bash
source $HOME/.cache/bs-compfix/env.sh && export BLOOD_CACHE_MAX_GB=10 && \
BS_TIMEOUT=560 /data/workspace/dev/_work/bin/bsrun bash bloodstro/cli/scripts/test.sh \
  > $BS_ROOT/test-final.log 2>&1
```

- Exit code: `RC=0`
- Unit tests: `ok listed=0 picked=579 executed=115 passed=579 failed=0 skipped=0 refused=0 cached=464` (579 passed, 0 failed; 464 cache hits from the immediately preceding identical-code uncached run, which logged `executed=579 passed=579 failed=0 skipped=0 refused=0` in `/data/home/.cache/bs-compfix/test-1.log`).
- End-to-end checks: `243 checks, 0 failed`.
- Logs: `/data/home/.cache/bs-compfix/test-final.log` (and uncached `/data/home/.cache/bs-compfix/test-1.log`).

### 2. `CONF_FW=HEAD` conformance batch 1 (required check 2, run 1) — PASS, exit 0

Command (run on `5b1a7a24061c9096c07f717edcbba307f3f47be4`, `CONF_PORT_OFFSET=6000`):

```bash
source $HOME/.cache/bs-compfix/env.sh && export BLOOD_CACHE_MAX_GB=10 && \
CONF_FW=HEAD CONF_PORT_OFFSET=6000 CONF_RUN_ID=compfix-final-b1 \
ONLY=compiler_r6_serverdefer,compiler_r6_config,compiler_r6_slots,compiler_slots,compiler_r6_media_prefetch,compiler_check,compiler_glob,compiler_scripts,compiler_serverisland,compiler_islands,compiler_frameworks,rt_server_islands \
BS_TIMEOUT=560 /data/workspace/dev/_work/bin/bsrun bash bloodstro/conformance/run.sh \
  > $BS_ROOT/logs/conf-final-b1.log 2>&1
```

- Exit code: `RC=0`; summary `== 77 pass, 0 fail, 6 skipped ==`; `hermetic 1/1`.
- Browser checks skipped cleanly because `BS_VISUAL` was unset (4 in `compiler_islands`, 1 in `compiler_r6_media_prefetch`, 1 in `compiler_r6_serverdefer`).
- Per-area pass/fail (skips in parentheses):
  - `compiler_r6_serverdefer`: 6/6, 0 fail (+1 browser skipped)
  - `compiler_r6_config`: 4/4, 0 fail
  - `compiler_r6_slots`: 4/4, 0 fail (was 1/4 at task start)
  - `compiler_slots`: 4/4, 0 fail
  - `compiler_r6_media_prefetch`: 5/5, 0 fail (+1 browser skipped) (was 2/5 at task start)
  - `compiler_check`: 7/7, 0 fail
  - `compiler_glob`: 8/8, 0 fail
  - `compiler_scripts`: 14/14, 0 fail
  - `compiler_serverisland`: 5/5, 0 fail
  - `compiler_islands`: 8/8, 0 fail (+4 browser skipped)
  - `compiler_frameworks`: 4/4, 0 fail
  - `rt_server_islands`: 7/7, 0 fail
  - `hermetic`: 1/1, 0 fail
- Log: `/data/home/.cache/bs-compfix/logs/conf-final-b1.log`.

### 3. `CONF_FW=HEAD` conformance batch 2 (required check 2, run 2) — PASS, exit 0

Command (run on `5b1a7a24061c9096c07f717edcbba307f3f47be4`, distinct `CONF_PORT_OFFSET=9000`):

```bash
source $HOME/.cache/bs-compfix/env.sh && export BLOOD_CACHE_MAX_GB=10 && \
CONF_FW=HEAD CONF_PORT_OFFSET=9000 CONF_RUN_ID=compfix-final-b2 \
ONLY=compiler_inline,compiler_islands,rt_stream \
BS_TIMEOUT=560 /data/workspace/dev/_work/bin/bsrun bash bloodstro/conformance/run.sh \
  > $BS_ROOT/logs/conf-final-b2.log 2>&1
```

- Exit code: `RC=0`; summary `== 26 pass, 0 fail, 4 skipped ==`; `hermetic 1/1`.
- Per-area pass/fail: `compiler_inline` 12/12 (0 fail), `compiler_islands` 8/8 (0 fail, 4 browser checks skipped cleanly), `rt_stream` 5/5 (0 fail), `hermetic` 1/1.
- Log: `/data/home/.cache/bs-compfix/logs/conf-final-b2.log`.

### 4. Extra `BS_VISUAL=1` browser runs and extras browser prefetch matrix (beyond required non-browser runs)

For `BS_VISUAL=1`, `run.sh` looks for `<worktree>/bloodstro/islands/.venv/bin/python` and Playwright Chromium. In this fresh worktree we temporarily symlinked `bloodstro/islands/.venv` to `/data/workspace/dev/bloodstro/islands/.venv` (Playwright installed, Chromium in `/data/home/.cache/ms-playwright`) and passed `BLOODSTRO_HOME=$PWD/bloodstro` so `git archive HEAD` still controlled `fw/` while the venv resolved. The symlink was removed immediately after (`rm -f bloodstro/islands/.venv`).

Command (`compiler_r6_media_prefetch` with browser, on `5b1a7a2`, `CONF_PORT_OFFSET=0`):

```bash
source $HOME/.cache/bs-compfix/env.sh && export BLOOD_CACHE_MAX_GB=10 && \
BLOODSTRO_HOME=$PWD/bloodstro BS_VISUAL=1 CONF_PORT_OFFSET=0 CONF_RUN_ID=compfix-visual-5 \
ONLY=compiler_r6_media_prefetch BS_TIMEOUT=560 \
/data/workspace/dev/_work/bin/bsrun bash bloodstro/conformance/run.sh \
  > $BS_ROOT/logs/conf-visual-5.log 2>&1
```

- Result: `RC=0`, `7 pass, 0 fail, 0 skipped`: `compiler_r6_media_prefetch` **6/6** (including `Chromium: client:media islands hydrate on media match/change identically on Bloodstro and Astro 7.5.3`) and `hermetic` 1/1.
- Log: `/data/home/.cache/bs-compfix/logs/conf-visual-5.log`.

`compiler_r6_serverdefer` browser run (on `fc1ada0` code — identical to `5b1a7a2` for all `server:defer` code, which `5b1a7a2` did not touch):

- Command: same pattern with `CONF_RUN_ID=compfix-visual-4 ONLY=compiler_r6_media_prefetch,compiler_r6_serverdefer` and `CONF_PORT_OFFSET=0`.
- `compiler_r6_serverdefer` **7/7** including `Chromium: deferred islands with slots replace fallbacks and counter islands hydrate and respond to clicks`; `hermetic` 1/1.
- Log: `/data/home/.cache/bs-compfix/logs/conf-visual-4.log` (its single failure was the `client:media` Astro probe URL bug later fixed in `5b1a7a2` and verified green in `conf-visual-5`).

Extras browser prefetch matrix:

```bash
source $HOME/.cache/bs-compfix/env.sh && export BLOOD_CACHE_MAX_GB=10 && \
PY=/data/workspace/dev/bloodstro/islands/.venv/bin/python \
ESBUILD=/data/home/.cache/bs-platform/adapt-nm/node_modules/esbuild/bin/esbuild \
BS_ASSETS_OUT=$BS_ROOT/pf-assets BS_TIMEOUT=300 \
/data/workspace/dev/_work/bin/bsrun bash bloodstro/extras/test/browser/run.sh --only prefetch \
  > $BS_ROOT/logs/extras-prefetch-browser.log 2>&1
```

- Result: `RC=0`, `8/8 passed` in Chromium: `prefetch_hover_delay`, `prefetch_tap`, `prefetch_load_and_filters`, `prefetch_viewport`, `prefetch_default_strategy_from_meta`, `prefetch_save_data`, `prefetch_speculation_rules`, `prefetch_feeds_router`.
- Log: `/data/home/.cache/bs-compfix/logs/extras-prefetch-browser.log`.

## Root causes, fixes and check-adjustment justifications

Initial state after merge `db92806` (`CONF_FW=HEAD`, offset 3000 run `compfix-full-b1-1` on offset 6000 rerun): `compiler_r6_slots` was 1/4 and `compiler_r6_media_prefetch` was 2/5.

### A. `compiler_r6_slots` (1/4 -> 4/4)

1. `slot_expr_ternary` (real compiler bug):
   - Root cause: `rewrite_ternary` (`bloodstro/cli/src/parse.blood`) rewrites `cond ? a : b` before codegen to `if cond { a } else { b }`, stopping after `=>`. A function slot `<TernBox>{(n) => n == "1" ? <b>one</b> : <i>many</i>}</TernBox>` therefore reaches `codegen.blood` as `(n) => if n == "1" { <sent0> } else { <sent1> }`. `slot_function` rejected bodies whose first token after `=>` was not `SENT_OPEN` (and assumed a single sentinel child), so compilation failed with `markup is only supported as ... found: (n) => if ...`. Marker-substitution alone also cannot branch on the argument `n` per `slots.render` call — Astro evaluates `expression(...args)` (`@astrojs/runtime/dist/internal/core/render/slots.js:58`, inside `Slots.render` at line 47 of `astro-compare/node_modules/@astrojs/runtime/dist/internal/core/render/slots.js`) for each render call.
   - Fix (`bloodstro/cli/src/codegen.blood`): `slot_function` (line 1598) now returns `Option<(Vec<str>, str, Vec<Node>, u64)>` carrying `(params, body_code, body_nodes, body_pos)`. It accepts multi-node bodies and bodies starting with a sentinel marker, `if `, `match ` or `(` as long as the body contains a sentinel (i.e. it renders markup). `gen_slot_body` (line 1713) and `pure_slot_fn_src` (line 1692) now call `gen_markup_code(mut hg, body_code, body_nodes, body_pos)` instead of `gen_node` on the body alone, and `slot_pure_nodes` (line 1685) checks every child node for purity. Pure, non-outer-capturing slot bodies in release builds (`!g.dev`) still emit `fn __bs_slot_fnN(args: Vec<str>, mut __out: http.HtmlBuf)` registered via `slots.put_fn(name, ...)` and dispatched by `site.bs_attrs.slot_render` (`bloodstro/cli/src/gen.blood:836`) through `s.render_fn(...)`; bodies referencing outer frontmatter locals fail `slot_pure_expr` and keep the escaped marker-substitution fallback (matching closure capture semantics).
   - Unit test: extended `bloodstro/cli/src/codegen_tests.blood` ("pure function slots emit a module-level helper for slots.render, outer locals fall back", lines 190-209) with a `tern` case asserting the `__bs_slot_fn0` helper, `if n == "1" {` and both branches' markup.

2. `slot_outer_local_fallback` (fixture scope error):
   - Root cause: `CapBox` (`CAP_A`/`CAP_B`) declared `const outerTag = 'note'` in `CapBox`'s own frontmatter, while the caller page passed `<CapBox>{(x) => ... {outerTag} ...}</CapBox>`. In Astro (and JS closures generally) the arrow function closes over the **caller's** lexical scope; `outerTag` inside `CapBox` is unbound in the caller's template on Astro as well, and in Bloodstro an undeclared caller variable fails compilation (unbound `outerTag`).
   - Justification for fixture change (no weakening): moved `outerTag` out of `CapBox` (`SA`/`SB` for `CapBox` now only render `slots.render("default", ...)`) and declared it in the **page** frontmatter (`front_astro=IA + "\nconst outerTag = 'note';"`, `front_blood=IB + "\nlet outerTag = \"note\""` in `bloodstro/conformance/areas/compiler_r6_slots.py:44-89`). Both twins still render `<small>{outerTag}</small>` inside the slot through `slots.render` and their canonical HTML is compared for exact equality against Astro 7.5.3. The check still proves outer-local capture and fallback parity; only the declaration site was corrected to match JS/Astro scoping.

3. `slot_expr_methods` (Astro twin fixture used non-JS methods):
   - Root cause: the `.astro` fixture wrote `{a.upper()}-{b.length}` (and `.len()` variants). Astro 7.5.3 passes raw JS strings to `expression(...args)` (`core/render/slots.js:58`); JS strings have `toUpperCase()` and `.length`, not `.upper()` or `.len()`, so Astro's render threw `a.upper is not a function` while Bloodstro's Blood `str` methods `.upper()`/`.len()` succeeded.
   - Justification for check correction (no weakening — behavioral twin comparison kept): in `compiler_r6_slots.py:77` the Astro twin now writes `{a.toUpperCase()}-{b.length}` and the Blood twin writes `{a.upper()}-{b.len()}`, each with the idiomatic method for its language over the exact same string arguments (`["hello", "abcd"]` and `["<b>&", "xy"]`). The expected output and canonical-HTML equality comparison against real Astro 7.5.3 output are unchanged; this matches the pattern already used in `slot_expr_cond_len` (`.length` vs `.len()`), which passes on both engines. Result: exact HTML parity (`HELLO-4` / escaped `<b>&amp;` cases).

### B. `compiler_r6_media_prefetch` (2/5 -> 5/5 non-browser, 6/6 with browser)

1. `client:media` check (`loader=False`, plus real single-MQL alignment):
   - Root cause of `loader=False`: `cli/src/islandops.blood` writes per-page loaders **minified** (`bloodstro-islands.<hash>.js`), so the served script has renamed variables and stripped spaces; the check's literal substring test `'t == "media"' in s and "matchMedia(q)" in s` could never match the served artifact. Separately, the lean loader `bloodstro/islands/assets/bloodstro-islands.js` created a throwaway `matchMedia(q)` for `.matches` and a second `matchMedia(q)` for `addEventListener`, whereas Astro's directive uses a single `MediaQueryList` (`@astrojs/runtime/dist/internal/client/media.js:10-15`: `const mql = matchMedia(options.value); if (mql.matches) cb(); else mql.addEventListener("change", cb, { once: true })`).
   - Fix:
     - `bloodstro/islands/assets/bloodstro-islands.js:47`: single MQL `else if (t == "media") { const m = matchMedia(q); m.matches ? go() : m.addEventListener("change", go, { once: true }); }` — identical logic to Astro's `media.js:9-16`. Regenerated `bloodstro-islands.min.js` (`ESBUILD=... bash bloodstro/islands/tools/minify.sh`) and `bloodstro-islands.parts.json` (`python3 bloodstro/islands/tools/loader-parts.py`); round-trip of the 27 op tables and `tail` (3582 B) verified.
     - `bloodstro/conformance/areas/compiler_r6_media_prefetch.py`: replaced the exact identifier/space substring assertion with a minification-robust regex over the served script sources that still requires all behavioral pieces in order: `"media"` branch -> `matchMedia(...)` -> `.matches` -> `addEventListener("change", ..., {once:` (`media_re.search(s)`). It cannot pass on a loader that omits `matchMedia`, `.matches`, or the once-only `"change"` listener; it only tolerates minifier renaming.

2. `data-astro-prefetch` check (`astro_js=False`):
   - Root cause: Astro 7.5.3's bundler minifies the injected prefetch script using backtick string literals (`i=`viewport``), so the check's `"\"viewport\"" in a_js` literal-quote check failed even though Astro emitted the exact config and behavior.
   - Justification for check correction: `astro_cfg_in_js` now uses `bool(re.search(r'[`"\']viewport[`"\']', a_js)) and "prefetch" in a_js.lower()` (accepts single, double, or backtick quoting of `viewport` plus `prefetch`). It still checks Astro's built JS and Astro's rendered anchor attributes/mirrored values against Bloodstro's HTML (`data-astro-prefetch` values equal Astro build) and Bloodstro's meta/script asset (`<meta name="bs-prefetch" content="viewport">`, `<meta name="bs-prefetch-all">`, 200 script response containing `data-bs-prefetch`), and the served `bs-prefetch.js` runtime is still executed in a Node DOM harness with 4 scenarios (`tap`/`hover`/`viewport`/`load`, bare `data-bs-prefetch=""` default from meta, `prefetchAll` gating, `data-bs-prefetch="false"` opt-out, `saveData` slow-conn fallback) asserting exact prefetched path sets. No scenario assertions were removed.

3. Node strategy harness syntax error:
   - Root cause: `NODE_STRATEGY_HARNESS` (an `.mjs` module run by `node`) began with Python-style `import vm, json`, causing Node to fail parsing before running any scenario.
   - Fix: changed the first line to valid ESM `import vm from 'node:vm';` (the script is `.mjs` with `process.argv` already used below). With this fix all 4 strategy scenarios pass with exact expected path sets — the runtime check itself is strengthened, not relaxed.

4. Chromium `client:media` probe (`_compiler_r6_mp_browser.py`):
   - Root cause: `probe_astro` navigated to `http://127.0.0.1:{port}/` (`index.html` is the `data-astro-prefetch` links page) while looking for the `client:media` islands on `/media/` (`astro-island:nth-of-type(2) button`), timing out on Astro's page while Bloodstro's `probe_bs` (`/media`) already passed.
   - Fix: `page.goto(f"http://127.0.0.1:{port}/media/", ...)` (note `/media/` trailing slash to match Astro `trailingSlash` static directory output `dist/media/index.html`). After this fix (`5b1a7a2`), both `probe_bs` and `probe_astro` pass and produce equivalent wide-awake/narrow-asleep -> narrow-awake behavior and click increments (`6/6` area pass in `conf-visual-5.log`).

### Cross-owner note requested by the `t_prefetch_all_false` comment

`bloodstro/conformance/areas/compiler_r6_media_prefetch.py:391` notes a cross-owner config gap. `bloodstro/cli/src/project.blood:14` types `prefetch` as `str` and line 396 parses it with `cfg_string(...)` only; `bloodstro/cli/src/gen.blood:1293-1295` emits `<meta name="bs-prefetch" content="${cfg.prefetch}"><meta name="bs-prefetch-all">` for any non-empty string. `defaultStrategy` as a string (`prefetch: "viewport"`) works and is verified against Astro's `{ defaultStrategy: "viewport", prefetchAll: true }` build, but Astro's object form `prefetch: { prefetchAll: false, defaultStrategy: "..." }` (specifically `prefetchAll: false` suppressing the unconditional `bs-prefetch-all` meta) is not represented by the string-only field. Left untouched to avoid cross-owner `project.blood` config schema churn; reported here and in U21.

## Cross-owner files touched

- `bloodstro/rt/src/*` in our own fix commits (`fc1ada0`, `5b1a7a2`): **NONE** (verified `git diff --stat fc1ada0~1 HEAD -- bloodstro/rt/src` is empty). No overlap with an active `rt` agent from our commits.
- `bloodstro/rt/src/*` from the merged compiler branch `7469ca3` (merge-base `4aa5da4` vs `7469ca3`, carried in via merge `db92806`, not modified by us):
  - `bloodstro/rt/src/config_virtual.blood` (new file, +31 lines)
  - `bloodstro/rt/src/ctx.blood` (+2 lines)
  - `bloodstro/rt/src/render.blood` (+43 lines)
  - `bloodstro/rt/src/server_islands.blood` (+81 / -2 lines)
  - (These are already present in `origin/main` only via our merge branch; listed so an `rt` owner rebasing concurrent work can spot potential overlap.)
- Files owned by adjacent areas touched directly by us (`fc1ada0`, `5b1a7a2`):
  - `bloodstro/cli/src/codegen.blood`, `bloodstro/cli/src/codegen_tests.blood` (compiler area, expected).
  - `bloodstro/conformance/areas/compiler_r6_slots.py`, `compiler_r6_media_prefetch.py`, `_compiler_r6_mp_browser.py` (compiler conformance area).
  - `bloodstro/islands/assets/bloodstro-islands.js`, `bloodstro-islands.min.js`, `bloodstro-islands.parts.json` (**islands area** — single `MediaQueryList` in `client:media` branch, plus regenerated minified asset and parts JSON). Flagged for the islands owner: `bloodstro-islands.full.js` was not touched.

## Suggested PARITY_PLAN.md updates

`PARITY_PLAN.md` was NOT edited. Line numbers below refer to `PARITY_PLAN.md` at the merge/HEAD state. Each replacement is a single line replacing exactly that line number (line count unchanged, so line numbers remain valid). Line numbers 86 and 136 are intentionally unchanged, with reasons.

### Line 25 — replace with (`slots.render` top-level row -> `[x]`)

```text
- [x] `slots.render(name, args)` and slots with function children (d4fc072; pure slot bodies compile to module-level `__bs_slot_fnN` helpers via `slots.put_fn` and are evaluated with each call's args, so args drive expressions (`upper()`/`len()` in Blood, ternaries rewritten to `if/else`); bodies capturing outer frontmatter locals fall back to escaped marker substitution. Verified against Astro 7.5.3: `compiler_slots.py` 4/4 and `compiler_r6_slots.py` 4/4 on t3/bs-compiler-r6-fix (fc1ada0))
```

### Line 75 — replace with (`server:defer` row -> `[x]`)

```text
- [x] `server:defer` codegen with fallback slot calling `rt.server_island` (and non-fallback slots via `rt.server_island_slots`): start marker `<!--[if astro]>server-island-start<![endif]-->`, fallback, loader helper, sealed URL/props, endpoint HTML, tamper 400, static build error (`compiler_serverisland.py` 5/5). Non-fallback slots (default/named, slot fallbacks), large slots by POST, nested `server:defer`, client islands inside island responses and Chromium fallback replacement verified equal to Astro 7.5.3 by `compiler_r6_serverdefer.py` 6/6 (+1 Chromium, 7/7 with `BS_VISUAL=1`) and `rt_server_islands.py` 7/7 on t3/bs-compiler-r6-fix
```

### Line 77 — replace with (`?inline` audit row -> `[x]`)

`?inline` is no longer unimplemented: `compiler_glob.py` includes `import_inline_css` (`import css from "../styles/i.css?inline"` exporting the minified CSS string `<p>.a{color:red;padding:0 10px}.b{margin:1px 2px}</p>` with no `<link>`) and `compiler_scripts.py` `script g` checks `?inline` CSS import inside a script. Both passed on `5b1a7a2` (`compiler_glob` 8/8 vs Astro 7.5.3, `compiler_scripts` 14/14).

```text
- [x] `import.meta.glob`-style helper and `?raw`/`?url`/`?inline` imports: `compiler_glob.py` 8/8 vs Astro 7.5.3 (3-file glob keys, deep braces, raw glob, root-relative glob, `?raw` statement/call, `?url` fingerprinted path, `?inline` minified CSS string with no stylesheet link in `import_inline_css`); `?inline` in bundled scripts also verified by `compiler_scripts.py` 14/14 (`script g`) on t3/bs-compiler-r6-fix
```

### Line 78 — replace with (`slots.render` function-child row -> `[x]`)

```text
- [x] `slots.render(name, args)` and function-child slots: `compiler_slots.py` 4/4 vs Astro (callback slot with args, attr args, plain render, called twice) plus `compiler_r6_slots.py` 4/4 vs Astro 7.5.3 for args driving expressions (`upper()`/`len()`, conditional `len() > 2 &&`), ternary markup branches and caller-frontmatter outer-local fallback (pure bodies emitted as module-level `put_fn` helpers in release builds, outer-local captures on escaped marker substitution; fc1ada0)
```

### Line 86 — DO NOT CHANGE (not proven)

Current line 86 is the compile-time / generated-unit line-budget row (`report blood check time per generated unit and emit fewer, smaller units`, still `[~]` waiting on the lead's `perf.sh` budget). This task did not measure `perf.sh` compile times against a lead-set budget or land the unit-size asks tracked there, so row 86 is left exactly as-is.

### Line 136 — DO NOT CHANGE (already `[x]`, re-verified)

Line 136 (`inlineStylesheets always|auto|never`) is already `[x]`; `compiler_inline` re-verified 12/12 in `conf-final-b2.log`. Its documented difference note remains accurate and unchanged.

### Line 213 — replace with (audit U15 `astro:config/client|server` -> `[~]`)

`[x]` is not claimed yet: `compiler_r6_config` 4/4 proves the core fields below against Astro 7.5.3 builds (`site: 'https://fixture.test'`, `base: '/docs'`, `trailingSlash: 'always'`, `@astrojs/node` adapter; reference `astro/dist/manifest/virtual-module.js`), and `cli/src/configvirtual.blood:47-98` implements `i18n` and server-only dir fields, but `i18n` is not diffed against Astro 7.5.3 by the conformance check and `image` currently exports default-empty fields. Strictly `[~]` with the exact proven scope recorded.

```text
- [~] (audit U15) virtual modules `astro:config/client` and `astro:config/server` (`cli/src/configvirtual.blood`, `rt/src/config_virtual.blood`): `compiler_r6_config.py` 4/4 vs Astro 7.5.3 (fields `site`, `base`, `trailingSlash`, `compressHTML`, `build.format` from both modules and `serverIslandRoutePrefix` from `client` read in templates and in bundled/hoisted client scripts equal Astro's build of `site: https://fixture.test`, `base: /docs`, `trailingSlash: always`; client script importing `astro:config/server` fails with ServerOnlyModule; unknown export fails the build naming it). Partial: `i18n` and server dir fields (`srcDir`/`outDir`/`publicDir`/`cacheDir`) are implemented but not yet diffed against Astro 7.5.3 in a conformance check; `image` exports default-empty fields
```

### Line 214 — replace with (audit U21 `client:media` + `data-astro-prefetch` -> `[~]`)

Strictly assessed as `[~]` (upgraded from `[ ]` with concrete proven coverage), not `[x]`, for three exact reasons:
1. `client:media` Chromium coverage lives in `compiler_r6_media_prefetch.py` (6/6 with `BS_VISUAL=1`), not in `compiler_islands.py` as the row's literal text specifies.
2. `prefetch.prefetchAll|defaultStrategy` object config: string `defaultStrategy` (`prefetch: "viewport"`) is verified, and the meta/runtime behavior of `prefetchAll` and `false` opt-out is verified in `bs-prefetch.js`, but `prefetch: { prefetchAll: false }` object config is not parsed (`project.blood:396` string-only) nor wired to omit `bs-prefetch-all` (`gen.blood:1295`).
3. All four strategies and `prefetchAll` meta gating are proven by `compiler_r6_media_prefetch` (Node DOM harness on the served `bs-prefetch.js` + HTML/meta checks vs Astro) and extras browser tests (8/8 Chromium).

```text
- [~] (audit U21) directive `client:media` and `data-astro-prefetch` strategies (`tap`, `hover`, `viewport`, `load`), `prefetch.prefetchAll|defaultStrategy` config: `compiler_r6_media_prefetch.py` 5/5 non-browser (+1 Chromium, 6/6 with `BS_VISUAL=1`) and extras `test/browser --only prefetch` 8/8 in Chromium vs Astro 7.5.3 (media query SSR attr and plain-element build error; `client:media` matchMedia runtime equal to Astro's and Chromium wide/narrow viewport hydration parity — lives in `compiler_r6_media_prefetch.py` rather than `compiler_islands.py`; `data-astro-prefetch` mirrored to `data-bs-prefetch` on anchors, meta `defaultStrategy`/`prefetchAll` emission with `prefetch: "viewport"`, served `bs-prefetch.js` executing tap/hover/viewport/load, bare default, prefetch-all gating, `false` opt-out and save-data fallback, prefetch off by default; extras browser tests cover hover/tap/load/viewport/meta default/save_data/speculation_rules/router). Remaining gap: config parser reads `prefetch` only as a string (`project.blood:396`) and always emits `<meta name="bs-prefetch-all">` when non-empty (`gen.blood:1293-1295`), so Astro object config `prefetch: { prefetchAll: false, defaultStrategy: ... }` is not wired end-to-end
```
