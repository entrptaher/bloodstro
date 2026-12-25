# build-agent results (branch `t3/bs-build-kmodel-build-ram-wall-cli`)

All blood build/test/conformance commands below ran via `/data/workspace/dev/_work/bin/bsrun` from the isolated worktree
(`BS_ROOT=/data/home/.cache/bs-build`, private `BS_WS`/`BLOODSTRO_STORE`/`E2E_TMP`, no global `XDG_CACHE_HOME`, no edits to
`/data/workspace/dev` or `~/.blood`/`~/.cache/blood`). Machine is a **shared non-idle multi-agent host**: load averages are
recorded per run; CPU time (`user`, `user+sys`) and peak RSS are load-robust, wall medians are not on an idle machine.

Commits on branch (oldest to newest):

- `b489fac` — build: U1 `build_redirects: false` and U20 `docs`/`preferences`/`telemetry` + `--site`/`--base`/`--devOutput` CLI flags. (Last commit touching `.blood` product code: all later commits are `cli/scripts/agent/**` and this result doc.)
- `e76b029` — scripts: v0.0.19 incremental staging patch, idle-window compiler build/deploy and ceil check.
- `5e46868` — scripts: report `query.fallback` and all >5 ms stages in `ceil.sh`.
- `6d245c7` — scripts: build sealed std-store with patched compiler and install it in private toolchain.
- `3ce5efe` — scripts: fix `ceil.sh` literal match and report stderr profile fallback.
- `118ca31` — scripts: match all literals before filtering in `ceil.sh` `TARGET` picker (picked literal verified on `pages__about.blood`).
- Result doc committed on top of `118ca31` (branch tip at report time is in final report / `git log`). Product `.blood` code is identical to `b489fac` for all commits after it, so `CONF_FW=HEAD` conformance also covers the final branch's product code.

## 1. Proven parity rows (conformance vs real Astro 7.5.3)

### U1 — `PARITY_PLAN.md:224` build row (`build.redirects`, audit U1): propose `[x]`

- Config key: `build_redirects: false` in `bloodstro.config.blood` (Bloodstro `Config` has no `build.redirects` struct field; like `inline_limit` etc. it is read from config text and stripped before `rt.Config` compilation via `.bloodstro/cli-config.blood`).
- Behavior: suppresses redirect HTML pages in `dist/` (`post.blood` `remove_redirect_pages` / `is_redirect_html`, plus CLI `no_redirects` post-pass).
- Proof: `bloodstro/conformance/areas/build_r6_cli.py` builds the same redirect site in real `astro build` (`build: { redirects: false }` from `astro-compare/node_modules/.bin/astro` 7.5.3) and `bloodstro build` (`build_redirects: false`) and diffs resulting files (redirect pages absent, non-redirect pages equal). Result: **15/15** for whole `build_r6_cli` and re-verified on `CONF_FW=HEAD` below.

### U20 — `PARITY_PLAN.md:225` `(audit U20)`: propose `[x]`

- Implemented in owned `cli/src/{main,build,post}.blood`:
  - `docs` (opens URL in browser / prints URL when opener unavailable as Astro), `preferences` (get/set/reset/list), `telemetry` (`--enable`, `--disable`, `reset`, `status` — exact status/output shape from Astro `cli/` + `telemetry/` source, private `XDG_CONFIG_HOME/astro/config.json` with `"telemetry": {"enabled": ...}` matching Astro's config store).
  - `build --devOutput` sets `NODE_ENV=development` only when `NODE_ENV` is unset/empty (`ensureProcessNodeEnv` parity).
  - `--site <url>` and `--base <path>` CLI overrides (base normalized like Astro: `/` -> `""`, trailing slash stripped), written into derived `.bloodstro/cli-config.blood` (user config file untouched).
  - `--experimental-*` flags accepted by CLI arg parser (`mri` parity); verified byte-identical `dist/` between plain `astro build` and `astro build --experimental-redirectPage`, and Bloodstro accepts `--experimental-*` without altering output.
- Proof vs real Astro 7.5.3: `build_r6_cli` **15/15**, `build_cli` **24/24**, `build_determinism` **3/3** (byte-identical `dist` across cold builds).

### L105 (`PARITY_PLAN.md:105`) and L131 (`PARITY_PLAN.md:131`) — already `[x]`, re-verified

- `build_cli` **24/24** (was 23 before its own later additions; now 24 checks incl. `add`/`info`/`sync`/`create-key` row checks and "build phase profile" check from `perf.sh phases` + `phasemon.py` + `phases_page.py`). Both rows stay `[x]`; no edit needed.

### Parity rows L43, L102, L103 — honest budget status

- **L43 (`PARITY_PLAN.md:43`, `[~]` cold build time and memory): stays `[~]`** — update stale narrative with current numbers below (seed still works; 450 MB RSS and <5 s CPU on demo unmet; Blood v0.0.19 emit floor explained with exact file:line).
- **L102 (`PARITY_PLAN.md:102`, `[ ]` cold build under 5 s CPU and 450 MB peak RSS on demo): stays `[ ]`** — budget NOT met (see measured CPU and peak RSS below; 450 MiB is below the Blood v0.0.19 emit peak of a compile with zero re-stage).
- **L103 (`PARITY_PLAN.md:103`, `[ ]` warm one-page rebuild under 0.5 s via `perf.sh edit`): stays `[ ]`** — budget NOT met for a real one-page text/comment edit (`perf.sh edit` walls below: 1-page fixture median 0.95 s, demo 3-run median 5.31 s and 2.18 s at lower load ~26); an unchanged 1-page fixture rebuild (`perf.sh warm`) is 0.06 s, and dev rebuilds with unchanged generated sources skip `blood` (185–208 ms), but neither is what `perf.sh edit` measures.

## 2. Cold RAM / wall measurements (Scoreboard #12, #13, #32)

Method: official `bash bloodstro/cli/scripts/perf.sh cold|warm|edit <W>` (`BUDGET=0` so it prints budgets without aborting) under `bsrun` (which sets `BLOOD_JOBS=2`, `nice -n 15`, and `perf.sh` additionally runs `nice -n 10`). `perf.sh cold` wipes `site`, `cache` (BLOODSTRO_STORE), `xdg` (`XDG_CACHE_HOME` with only `pkgs` copied) each run and uses the default seed (`~/.cache/bloodstro/seed` via `seed_dir()`). Time line is `/usr/bin/time -f 'wall %e s  user %U s  sys %S s  cpu %U+%S  maxrss %M KB' nice -n 10 bloodstro build`. `maxrss` is maximum RSS of a **single** process (`blood` child dominates; CLI parent peaks much lower), `rss_mb` printed by `perf.sh` is `maxrss_kb / 1024` = MiB.

IMPORTANT measurement caveat (demo #54 on master HEAD, pre-existing, NOT caused by build-agent changes):
- Demo builds on HEAD fail with 2 `service_wiring` refusals: `sitemap_parts` in `bloodstro-demo/src/lib/sitemap.blood:6` (and `ondemand/src/lib/sitemap.blood`) uses `std.sys.Process` after `33de9c7` (network/font/image loader changes) without listing it in `needs`, and endpoints `src/pages/sitemap-0.xml.blood:7` and `src/pages/sitemap-index.xml.blood:7` also lack `std.sys.Process` in `get` `needs`.
- For demo cold/warm/edit measurement ONLY, a private `git archive HEAD bloodstro-demo` copy received the 4-line `needs` fix (never committed to `bloodstro-demo/`; `build_determinism` unaffected). Verified ready-to-apply fix diff is in section 6.1 — applying that diff on master HEAD makes the demo build pass cleanly.

### 2.1 Bloodstro demo (`perf.sh cold` x3, round 3) and lower-load spot check (round3b)

Private `git archive HEAD bloodstro-demo` copy with the 2-line #54 `needs` fix only; `html_count=114` on every run, `prerendered 120 files`. Seed kept (default `~/.cache/bloodstro/seed`). `BUDGET=0` so over-budget checks print without aborting. Peak RSS is max RSS of a single child process (the site `blood build`), `perf.sh` `rss_mb` = KiB/1024 (MiB).

| Run | Load 1m (before -> after) | wall (s) | user (s) | sys (s) | CPU user+sys (s) | maxrss (KB) | RSS MiB (`perf.sh` MB) |
|---|---|---|---|---|---|---|---|
| demo cold 1 | 52.63 -> 56.33 | 78.84 | 30.87 | 5.19 | 36.06 | 998220 | 974.8 (974) |
| demo cold 2 | 44.40 -> 44.08 | 30.85 | 17.86 | 3.41 | 21.27 | 968660 | 946.0 (945) |
| demo cold 3 | 44.17 -> 44.08 | 28.28 | 17.05 | 2.70 | 19.75 | 958528 | 936.1 (936) |
| **3-run median** | ~44–52 | **30.85** | **17.86** | **3.41** | **21.27** | **968660** | **946.0 (945)** |
| round3b cold (lower load spot check) | 26.87 -> 25.98 | **10.03** | 14.64 | 2.02 | **16.66** | **912244** | **890.9 (890)** |

L102 demo budgets: CPU < 5 s and RSS < 450 MiB. Measured median CPU 21.27 s (16.66 s even at load ~26) and peak RSS 945–946 MiB (891 MiB at load ~26). Both budgets fail by >3x. L43's old `555–565 MB` note is stale at current demo size (114 HTML files, 44 routes, 6 islands; generated `.blood` 239 KB, largest unit 40 KB).

Other demo runs on the same workspace:
- `perf.sh warm` (no source change, round 3 load ~54): wall **8.99 s**, user 0.70 s, sys 0.36 s (CPU 1.06 s), maxrss 57072 KB (55.7 MiB) — `blood` mostly skips, wall inflated by load ~54.
- `perf.sh edit` (appends random HTML comment to `src/pages/about.bstro`, round 3): edit1 wall 29.17 s / CPU 4.36 s / RSS 373 MiB (load 49.6, cold-FS-cache outlier); edit2 wall **4.58 s** / user 1.80 / sys 0.58 / CPU 2.38 s / RSS 345 MiB (load 47.55); edit3 wall **5.31 s** / user 1.79 / sys 0.85 / CPU 2.64 s / RSS 347 MiB (load 46.78). 3-run wall median **5.31 s** (edit2/3 steady-state 4.58–5.31 s; CPU median 2.64 s). L103 budget 0.5 s NOT met.
- Round3b instrumented `perf.sh edit` at load ~26: wall **2.18 s**, user 1.86 s, sys 0.48 s (CPU **2.34 s**), maxrss **349844 KB (341.6 MiB)**; phases: site `blood build` wall 1.17 s (CPU `1.33+0.37=1.70 s`, maxrss 349844 KB), `prerender pages` 575 ms, `css output` 294 ms, `generate+compile .bstro` 47 ms, 0 island wasm jobs (all skipped by hash cache). Still >4x the 0.5 s budget.

### 2.2 Bloodstro 1-page minimal fixture (`perf.sh cold` x3, round 3)

Fixture: `bloodstro.config.blood` `output: .Static` + `src/pages/index.bstro` `<html><body><h1>Cold fixture</h1><p>Hello</p></body></html>` (private `git` temp dir outside repo). Same `perf.sh` budgets and method.

| Run | Load 1m before | wall (s) | user (s) | sys (s) | CPU user+sys (s) | maxrss (KB) | RSS MiB (`perf.sh` MB) |
|---|---|---|---|---|---|---|---|
| fixture cold 1 | 42.15 | 4.54 | 2.52 | 1.08 | 3.60 | 571308 | 557.9 (557) |
| fixture cold 2 | 40.94 | 3.35 | 2.53 | 0.54 | 3.07 | 566336 | 553.1 (553) |
| fixture cold 3 | 40.78 | 3.51 | 2.51 | 0.58 | 3.09 | 560104 | 547.0 (546) |
| **3-run median** | ~40.8–42.2 | **3.51** | **2.52** | **0.58** | **3.09** | **566336** | **553.1 (553)** |

On the minimal fixture CPU median **3.09 s** IS below 5 s CPU, but peak RSS median **553 MiB** is still > 450 MiB (Blood compiler stage/close/emit floor even for 1 route); L102 is specified on the demo where both budgets fail. Fixture `perf.sh warm` wall **0.06 s** (CPU 0.04 s, RSS 32 MiB). Fixture `perf.sh edit` walls **2.98 / 0.95 / 0.80 s** -> median **0.95 s** (all > 0.5 s budget; CPU sums 3.36 / 0.87 / 0.91 s; maxrss 550 / 280 / 285 MiB — note incremental `blood` after warm peaks ~285 MiB, matching `same` profile below).

### 2.3 Astro 7.5.3 twin measurements (real `astro-compare` Astro, private temp copy)

Demo twin: `git archive HEAD astro-compare` private copy (hard-linked `node_modules` with `.astro`/`.vite` removed per `perf.sh` twin convention), `node_modules/.bin/astro build` (`astro.config.mjs` default static `outDir` -> `dist-static`, **114 HTML files**, verified `html_count=114`; an earlier `html_count=0` note was only checking `dist/` instead of `dist-static/`). Run under `bsrun` with private `XDG_CONFIG_HOME` telemetry disabled.

| Case | Load 1m before | wall (s) | user (s) | sys (s) | CPU user+sys (s) | maxrss (KB) | RSS MiB |
|---|---|---|---|---|---|---|---|
| Astro demo cold 1 | 24.20 | 10.73 | 8.26 | 1.49 | 9.75 | 680920 | 664.96 |
| Astro demo cold 2 | 30.20 | 16.74 | 8.43 | 2.32 | 10.75 | 762252 | 744.39 |
| Astro demo cold 3 | 40.96 | 16.23 | 8.93 | 1.07 | 10.00 | 688652 | 672.51 |
| **Astro demo 3-run median** | ~24–41 (after up to 45.9) | **16.23** | **8.43** | **1.49** | **10.00** | **688652** | **672.51** |

An earlier separate Astro demo cold batch on the same loaded host measured walls 13.64 / 10.34 / 8.95 s (median 10.34 s) — wall varies widely with load; CPU 10.00 s and peak RSS ~672 MiB are stable. Astro `same` rebuild (no file change) walls 9.25 / 20.34 / 21.22 s (user median 8.31 s): Astro 7.5.3 defaults `experimental.incrementalBuild: false`, so every `astro build` empties `outDir` and re-renders all pages. Bloodstro's unchanged `blood` compile skips (fixture warm 0.06 s).

Minimal 1-page Astro fixture twin (same markup `<h1>Cold fixture</h1><p>Hello</p>`, default config, `astro.mjs build`, fresh `dist` and `.astro` per cold run, real `node_modules` dir of symlinks excluding `.astro`/`.vite`):

| Astro fixture cold 1 | 11.11 | 0.75 | 0.83 | 0.30 | 1.13 | 342736 | 334.70 |
| Astro fixture cold 2 | 10.70 | 0.62 | 0.71 | 0.13 | 0.84 | 300184 | 293.15 |
| Astro fixture cold 3 | 10.70 | 0.60 | 0.73 | 0.11 | 0.84 | 306864 | 299.67 |
| **Astro fixture 3-run median** | ~10.7–11.1 | **0.62** | **0.73** | **0.13** | **0.84** | **306864** | **299.67** |

Honest cross-tool comparison (`user+sys` CPU and maxrss are load-insensitive; Astro fixture happened to run at load ~11 vs Bloodstro fixture at load ~41, so compare CPU/RSS primarily):
- 1-page fixture: Bloodstro cold CPU median **3.09 s** vs Astro **0.84 s** (+2.25 s CPU, ~3.7x); Bloodstro peak RSS **553.1 MiB** vs Astro **299.7 MiB** (+253 MiB, ~1.85x). Wall 3.51 s vs 0.62 s also reflects load 41 vs 11.
- Demo: Bloodstro cold CPU median **21.27 s** (**16.66 s** at load ~26) vs Astro **10.00 s** (~1.7–2.1x); Bloodstro peak RSS **945.96 MiB** (**890.86 MiB** at load ~26) vs Astro **672.51 MiB** (~1.33–1.41x). Astro's own demo peak RSS (672.5 MiB) is itself above 450 MiB.

### 2.4 Blood compiler stage profiles on the demo workspace (`--self-profile-json`, stock `blood` 0.0.19, `BLOOD_JOBS=2`, nice 10)

| Scenario | rc | `query.fallback` | wall / user+sys CPU (s) | `/usr/bin/time` maxrss | self-profile peak | Notable stage times & RSS deltas |
|---|---|---|---|---|---|---|
| `same` (no change, chained on copied site DB, load ~11.1) | 0 | `none` | **0.70 / 0.85** | 272532 KB (**266.1 MiB**) | 266 MB | `close` 95 ms (+153 MB, peak 251 MB), `emit` 234 ms (peak 266 MB), `stage` 22 ms |
| `bodyedit` (one string literal inside `"..."` edited in `pages__about.blood`, same chain, load ~11.1) | 0 | `none` | **0.64 / 0.86** | 265632 KB (**259.4 MiB**) | 259 MB | `stage` 15 ms, `emit` 262 ms (peak 259 MB), `close` 85 ms |
| `newfn` (append `pub fn bs_incr_probe() -> u64 { 42 }` to same page, fresh DB copy, load ~11.1) | 0 | **`pending_decl`** | **1.78 / 2.36** | 557536 KB (**544.5 MiB**) | **544 MB** | **`stage` 907 ms (+425 MB RSS, peak 458 MB) + `fallback_full_stage` 775 ms**; `close` peak 542 MB |
| `ceil.sh` seeded cold (seed DB copy, `--db`, demo gen, load ~11.2) | 0 | `layout_changed` | 10.60 / 14.90 | 973964 KB (951.1 MiB) | ~951 MB | `stage` 977 ms (+423 MB, peak 455 MB), `check` 5029 ms, `fallback_full_stage` 838 ms, `close` 484 ms (peak 951 MB), `release_for_emit` -557 MB, `emit` 1904 ms (peak 935 MB), `lib_llvm` 1277 ms |
| `ceil.sh` `same` (immediately after seeded cold) | 0 | `none` | 1.23 / 1.15 | 290648 KB (283.8 MiB) | ~283 MB | `emit` 700 ms (peak 283 MB), `close` 124 ms (peak 247 MB) |

Key takeaway for Scoreboard #13/#32 and staging patch expectations:
- Plain body/text edits already run **without fallback** (`bodyedit`: `fallback=none`, 0.64 s wall, 0.86 s CPU, 259 MiB peak RSS) — incremental staging works for existing-body edits.
- **Adding one plain fn** to an existing file falls back `pending_decl` and triggers full-package re-stage: versus `bodyedit` it adds **+1.14 s wall, +1.50 s CPU, +285 MiB peak RSS** (907 ms `stage` with +425 MB RSS + 775 ms `fallback_full_stage`). This is the exact hole our `blood-staging-v0.0.19.py` patch fills (`admit_paths` including edited-file `b.pending` plain decls). Once patched, `newfn` (for `checkout_plain_item`-clean plain fns) should behave close to `bodyedit` (~0.6–1.0 s wall, ~250–300 MiB peak) instead of ~1.78 s / 545 MiB — **to be verified by compiling in lead's idle window** (not compiled here, per machine rules).
- Cold compile peak (~951 MiB self-profile / 951 MiB maxrss in `ceil-stock` cold) is dominated by full-program stage+close+IR lifetime (`close` peak 951 MB; `emit` still peaks 935 MB after `release_for_emit` freed 557 MB). Even a zero-fallback warm `same` peaks ~266 MiB — below 450 MiB, but cold full-stage cannot go below ~450 MiB without compiler `stage`/`close`/`emit` memory changes (`plan.blood:268-284` whole-program `fn_units` and stage+close live IR).


## 3. Why Bloodstro CLI changes alone cannot reach <450 MB RSS or <5 s CPU on the demo

Evidence from Blood v0.0.19 (`2d107f137191b2c89b36998034017627a48fbf34`, `blood --version` = `blood 0.0.19 (#5e13f0cd, store vintage #c0ae8ad1)`):

1. `cmd_build` already runs codegen (`generate sources` -> `.bstro` to `.blood` generation, `generate+compile .bstro` measured **275 ms** on the 44-route demo and **47 ms** on edit in round3b) and island wasm builds (`blood build ... --target wasm32-unknown-unknown` run **sequentially inside one background shell** started concurrently with the site `blood build`, `blood_with_islands` `cli/src/build.blood:556-567` and `cli/src/islands.blood:178-216`, and `wait`ed so CPU/RSS is accounted; on edit all islands are skipped by the content-hash cache so **0** wasm jobs run). The site compile itself is a child `blood build site.main` process.
   - Round3b demo cold (load ~26, `BLOODSTRO_TIMING=1`): total wall **10.03 s**, CPU `user+sys` **16.66 s**, max single-process RSS **912244 KB (890.9 MiB)**. The site `blood build` child alone had wall **7.49 s**, CPU **10.61 s** (`9.46+1.15`), maxrss **912244 KB** — it IS the max-RSS process and ~64% of cold CPU / ~75% of cold wall. The 4 cold island wasm `blood` calls added ~4.23 s CPU and peaked ~350 MiB each, all finishing inside the site compile window.
   - Remaining Bloodstro phases (round3b cold / edit): `prerender pages` **1972 ms / 575 ms**, `css output` **161 ms / 294 ms**, `build_format + ssr islands` **33 ms / 29 ms**, `asset prune + sitemap` **5–9 ms**, `precompress` 0 ms, `deploy files + build:done` 2 ms (`prerender pages` was up to 4.4 s on the 44-route demo under load ~45–50). `prerender pages` is ~2 s cold, not milliseconds, but overlaps/cannot beat the Blood compiler floor.
2. Peak RSS floor is inside Blood's **emit** stage, not staging:
   - `compiler/emit/shard/plan.blood:268` `emit_build_fn_shards` builds one whole-program `fn_units: Map<CloseNode, DirectFnUnit>` (`:271`, filled at `:282` by moving every `cu.unit.unit` IR body and `cu.unit.refs` into it) before cutting shards at `:284`; `all_refs` is built for all `prog.units` at `plan.blood:441`; `fn_units` + `prog` are handed into `DirectEmitInput` (`plan.blood:710`, struct at `compiler/emit/direct.blood:46`).
   - LLVM shard emission (`compiler/emit/direct.blood:691` `emit_closed_shards` / `:707` `emit_closed_shards_in_place`) runs with all unit IR bodies still live in `fn_units`.
   - Measured consequence on stock `blood` (round3b / `ceil.sh` on demo gen): a zero-fallback warm `same` compile peaks at **266–283 MiB** (`fallback=none`, `close` peak 250 MB, `emit` peak 266 MB, wall 0.85–1.23 s), while **cold full-stage** compiles peak at **936–951 MiB** self-profile RSS (`/usr/bin/time` maxrss 973964 KB = 951 MiB; `stage` RSS delta +423–415 MB to peak 455 MB, `close` +140 MB to peak 951 MB, `release_for_emit` drops -557 MB, `emit` still peaks 935–1067 MB). So ~950 MiB cold peak comes from full-program stage+close+IR lifetime (`fn_units` and `close` registry), not from CLI codegen/CSS/prerender children. A staging patch that removes incremental `pending_decl`/`layout_changed` `fallback_full_stage` saves the ~1.0–1.4 s re-stage + ~0.8–1.2 s `fallback_full_stage` and ~425 MB transient stage RSS on incremental edits, but cold peak RSS is bounded below by ~900+ MiB until `emit`/close memory is cut in the Blood compiler.
3. Upstream ask (b) for Blood compiler (emit memory floor, exact change): cut shards (`fn_units` -> per-shard `DirectFnUnit` maps) and drop each unit's IR body (`cu.unit.unit`/`refs`) as soon as its shard is cut, or stream unit bodies per shard into `emit_closed_shards_in_place` instead of holding the whole program's `DirectFnUnit` bodies in `fn_units` across all shard emits; release `all_refs` per shard. Target is to lower peak RSS from ~600 MB toward ~450 MB; that is compiler-repo scope, not Bloodstro CLI scope.

## 4. Blood v0.0.19 incremental staging patch (prepared, static-checked, NOT compiled — lead idle window)

Files committed on this branch:

- `bloodstro/cli/scripts/patches/blood-staging-v0.0.19.py` — idempotent Python patcher for a **private** source tree (asserts exact anchor counts against `v0.0.19`; safe to re-run). Never targets `_ref/blood`.
- `bloodstro/cli/scripts/patches/blood-staging-v0.0.19.diff` — unified git diff (verified `git apply --check` clean on clean `v0.0.19` tree `git archive` extract; patcher verified idempotent: run 1 = 3 + 4 edits, run 2 = 0 edits).
- `bloodstro/cli/scripts/agent/blood-build.sh` — refuses unless `BS_IDLE_WINDOW=1`; self-wraps in `bsrun` (`BS_TIMEOUT=7200`); extracts via `git -C /data/workspace/dev/_ref/blood archive v0.0.19 | tar -x` into private `~/.cache/bs-build/blood-src-staging` (never `cd`/write `_ref/blood`); optional `PATCH=<py>`; private DBs, `XDG_CACHE_HOME`, and private `pkgs` copy. Runs **two sequential `run_guarded` steps**: (1) `blood --db <db> build --dev blood.drive.main -o ~/.cache/bs-build/blood-dev`, then (2) **sealed `std-store` built by that new binary** (`BLOOD_STD_STORE=0 BLOOD_OBJ_CACHE=0 BLOOD_CALLS=off <OUT> --db <std-db> build --std-store ~/.cache/bs-build/blood-dev-std-store`). Step 2 is mandatory because the K2 seal binds `std-store` to the compiler image (`tools/build-linux-compiler-release.sh:913-917`); `blood-build.sh` asserts `sysroot.k2` exists and `chmod -R u+rwX,go+rX,go-w` it. Each step's watchdog uses `setsid` and signals **only** its own process group (`kill -TERM -- -$B`, `kill -KILL -- -$B`, no `pkill`/`pgrep`) on MemAvailable < 1500 MB, swap growth > 1500 MB, or db+cache > 8000 MB.
- `bloodstro/cli/scripts/agent/deploy-blood-staging.sh` — requires `BIN` executable, `STD_STORE/sysroot.k2` non-empty (default `~/.cache/bs-build/blood-dev-std-store`) and `BASE_TC/share`; installs `share/` once from `BASE_TC` (`~/.blood/toolchains/v0.0.19`) and `std-store` fresh from `STD_STORE` into private home `~/.cache/bs-build/blood-staging-tc/home/.blood/toolchains/v0.0.19`, installs the new binary, symlinks `.blood/default` and `.blood/bin/blood`, copies `pkgs` read-only from real `~/.cache/blood/pkgs` once, symlinks real `~/.cache/bloodstro/seed`, and writes `blood-staging-tc/env.sh` exporting private `HOME`, `BLOODSTRO_SEED` (real seed path, explicit), `BLOOD_STD_STORE` (private toolchain `std-store` path) and prepended private `PATH`, `unset XDG_CACHE_HOME`.
- `bloodstro/cli/scripts/agent/ceil.sh` — 5-case seeded verification (`cold`, `same`, `body`, `newfn` in existing file, `newfile` plain fn), auto-detects `EDITF`/`TARGET`, prints `/usr/bin/time` wall/user/sys/maxrss, `query.fallback` and every compiler stage >5 ms with RSS delta/peak.

### Root causes fixed vs parked `wip/kiro-park-20261225` `blood-staging-experiment.py`

1. `added` only contains **new file** paths (`prior is .None`). The parked patch called `admit_added` only when `added.len() != 0`, so appending a plain fn to an existing file never called admission -> `bind.has_pending()` stayed true -> `QueryFallback.PendingDecl` (`compiler/drive/session/edit.blood:481` indexed, `:503` streaming). Fix: `admit_paths = added ∪ { .Upsert unit paths in delta_files.ops }` and call new `admit_added_with_pending` / `checkout_bind_admit_added_with_pending_indexed` on both streaming and indexed branches when `admit_paths.len() != 0`.
2. `checkout_admit_added` only admitted `added` paths and required every item in them to be `checkout_plain_item`. Fix: `checkout_admit_added_ext(..., include_pending: bool)` keeps legacy `include_pending=false` behavior identical for existing `admit_added` callers/tests; `include_pending=true` admits only declarations still unmatched in `b.pending` inside edited files (`b.edited.contains(path)`) and still requires each admitted item to be `checkout_plain_item` (no structs/impls/attrs/spoofed keys — spoof check runs on every admitted decl). Existing catalog-matched declarations are never re-minted.
3. `catalog_changed` was `kept is .Some && born_decls.len() != 0`. For a born decl in an existing file `kept is .None` -> `catalog_changed` stayed false -> `sites.reuse = .Some(...)` reused the old name table without `born_decls`. Fix: `catalog_changed = born_decls.len() != 0`; removed `if !added.contains(b.path) { return .None }` in born loop (replaced by `born_keys.contains(b.lineage)` check). `checkout_edit_finish` then appends `born_decls` to `decls`, sorts by name, sets `sites.reuse = .None`, and `execute.blood:894,997-1002` packs a fresh catalog and computes `closed.runtime` via `qv2_runtime` over the full registry.
4. Under `blood build` (`demand is .Image` for dev image cursors, `execute.blood:463,569`), layout additions returned early at `edit.blood:299` (`LayoutChanged`). Fix: lifted `demand is .Image` from the early-return guard while keeping `rule == blood.ingest.CommitRule.WhenClean` and `qv2_mounted_layout_ok(lib)`; downstream `checkout_edit_finish` still enforces `qv2_mounted_delta_ok` and `qv2_born_fresh` and fails closed (`.None` -> normal `fallback_full_stage`) on anything non-plain. Per-unit `.Image` source refresh is already handled by `save_checkout_in` merging `sites.context(name)` overrides for edited/born bindings (`checkout/store.blood:746-770`) and `checkout_text_restore` being a no-op for `.Image` (`checkout/text.blood:816`).

### Expected win (honest bounds — not yet compiled/benchmarked; verify in lead idle window)

- For incremental compiles that add only plain fns/tests (in a new file or appended to an existing file) or pass `.Image` layout guards: avoids `fallback_full_stage` (~1.6–2.9 s CPU, stage RSS delta ~300–440 MB in profiled runs). The new catalog digest means the build loop runs a fresh `qv2_runtime` for `closed` rather than reusing `sites.reuse`, which is bounded by normal close/select work on the affected cone.
- Cold peak RSS win: **<= ~20 MB** (emit whole-program `fn_units` floor remains). Cold builds of full demo sites still full-stage because generated units contain structs/impls/`needs` that `checkout_plain_item` deliberately refuses.

### Exact commands for lead's idle window (do NOT run outside an announced idle window)

```bash
source $HOME/.cache/bs-build/env.sh
cd <bloodstro worktree or repo checkout containing e76b029+>

# 1. Build patched compiler AND its sealed std-store (refuses unless BS_IDLE_WINDOW=1; self-wraps in bsrun)
# Expected: compiler step ~2.7-6 GB RSS (private compiler build risk), std-store step ~1.3 GB RSS / ~116 s
# (BUILD_PERF.md "What incremental staging would win": blood-dev build --std-store DIR took 116 s / 1.3 GB).
BS_IDLE_WINDOW=1 \
PATCH=$PWD/bloodstro/cli/scripts/patches/blood-staging-v0.0.19.py \
bash bloodstro/cli/scripts/agent/blood-build.sh fresh
# binary lands at ~/.cache/bs-build/blood-dev, std-store at ~/.cache/bs-build/blood-dev-std-store

# 2. Deploy both to private toolchain home (touches neither ~/.blood nor ~/.cache/blood nor _ref/blood)
BIN=$HOME/.cache/bs-build/blood-dev STD_STORE=$HOME/.cache/bs-build/blood-dev-std-store \
  bash bloodstro/cli/scripts/agent/deploy-blood-staging.sh

# 3. Verify seeded incremental staging ceiling vs stock compiler (one bsrun slot at a time)
source $HOME/.cache/bs-build/env.sh
# Need a generated demo workspace GEN (from a prior perf.sh cold run); for a build-made gen keep BLOODSTRO_SEED unchanged.
GEN_DIR=$HOME/.cache/bs-build/perf/site/.bloodstro/gen   # or another gen built with the same seed
/data/workspace/dev/_work/bin/bsrun env GEN="$GEN_DIR" C=$HOME/.cache/bs-build/ceil-stock \
  BLOOD=$REAL_HOME/.blood/bin/blood bash bloodstro/cli/scripts/agent/ceil.sh
/data/workspace/dev/_work/bin/bsrun env GEN="$GEN_DIR" C=$HOME/.cache/bs-build/ceil-staging \
  BLOOD=$HOME/.cache/bs-build/blood-staging-tc/home/.blood/bin/blood bash bloodstro/cli/scripts/agent/ceil.sh
# Expected: ceil-staging 'body' and 'newfn'/'newfile' (plain-fn additions) avoid query.fallback pending_decl /
# layout_changed full re-stage (~0.8-1.4 s stage + ~0.8-1.2 s fallback_full_stage CPU, ~425 MB transient RSS delta).
# Also build with stock compiler and deploy STOCK into its own dir to run end-to-end perf.sh edit comparison.
```

## 5. U18 — `experimental.*` and `legacy.*` per-key decision analysis (`PARITY_PLAN.md:232`)

All 11 keys default to `false` / `"single-file"` / unset in Astro 7.5.3 (`node_modules/astro/dist/core/config/schemas/defaults.js:44,59-69`, schema `core/config/schemas/base.js:297-316`). Default Bloodstro builds therefore already match Astro defaults for every key. Bloodstro's config is a Blood function returning `bloodstro.rt.Config { ... }` (snake_case fields, read from config text by `project.blood` `parse_cfg`); it has no nested `experimental`/`legacy` struct, and adding config keys that `parse_cfg`/`cli_cfg_keys` validates lives in `cli/src/project.blood` (platform-owned, `ops/AGENTS.md`), while head-tag injection is `cli/src/gen.blood` (compiler-owned) and HTTP routes are `rt/src/server.blood` (rt-owned). Per brief instruction we propose per-key decisions below, supply an exact ready-to-apply cross-owner diff for the one cheap, runtime-complete key (`clientPrerender`), and propose **N/A** (user approval via lead) for the remaining 10 with exact Astro source reasons.

| Key (Astro default) | What Astro 7.5.3 source does (exact refs in `node_modules/astro/dist/`) | Recommendation | Reason / what it would take in Bloodstro |
|---|---|---|---|
| `experimental.svgOptimizer` (unset; `base.js:304`) | `SvgOptimizerSchema` = `{ name: string, optimize: (contents, path) => string }` JS function object (`assets/svg/config.js:2-5`); passed to `makeSvgComponent`/`parseSvgComponentData` (`assets/vite-plugin-assets.js:305,326`, `assets/svg/utils.js:27-35,59-85`) to rewrite SVG component source. | **N/A (proposed)** | Config value is a JS callback function, not serializable data; Bloodstro config is a statically typed Blood `Config` value and SVG component transform pipeline is not an Astro JS plugin slot. Default (no optimizer) already matches. |
| `experimental.collectionStorage` (`"single-file"`; `defaults.js:66`, `base.js:305-312`) | Selects `"single-file"` vs `"chunked"` / `{type:"chunked", chunkSize}` (default 20 MiB chunk) for Astro's content data store file via `getDataStoreChunkSize` (`content/paths.js:10-22`). | **N/A (proposed)** | Internal on-disk cache serialization format under Astro's `.astro`/`cacheDir` data store. Bloodstro's `cli/src/store.blood` compiles `src/content/<name>` directly into generated Blood data; there is no Astro chunk store file to split. Default `"single-file"` matches. |
| `experimental.collectionMetadata` (`false`; `defaults.js:67`, `base.js:313`) | Allows `descriptors` field on collection config (`content/utils.js:20-22`); writes `.astro/collections-metadata.json` and `collections-files.json` and fires `astro:collections:resolved` Vite hook (`content/content-layer.js:29,54,125,300-339`) for MDX plugin resolution and `getCollectionsMetadata()`. | **N/A (proposed)** | Pure JS Vite hook + TS content-layer metadata API. Bloodstro has neither `astro:collections:resolved` hooks nor an MDX JS plugin loader pipeline. |
| `experimental.collectionStorageDrivers` (`false`; `defaults.js:68`, `base.js:314`) | Validates `storage(...)` JS driver descriptors in collections (`content/storage.js:35-37`, `content/utils.js:349`) and loads storage driver JS modules (`core/build/index.js:206` `this.loadStorageDriver`, `content/vite-plugin-content-virtual-mod.js:340`). | **N/A (proposed)** | JS module storage-driver plugin API. Bloodstro content loaders are native Blood functions (`bloodstro.content.collection<T>`), not JS module paths. |
| `experimental.clientPrerender` (`false`; `defaults.js:60`, `base.js:298`) | When `clientPrerender && config.prefetch` (`core/build/plugins/plugin-manifest.js:377-381`) injects static speculation rules under CSP and makes client `prefetch()` call `appendSpeculationRules` (`prefetch/index.js:18,175-177,311-330`), emitting `<script type="speculationrules">` with both `prerender` and `prefetch` lists `{source:"list", urls:[url], eagerness}`, skipped if static document rules exist (`hasStaticSpeculationRules` `:281-288`). | **Implement (tiny cross-owner patch below); N/A only if lead declines config bridge** | Runtime mechanism **already exists and matches Astro's exact rule JSON shape and static-rules guard**: `<meta name="bs-prefetch-prerender">` in `bloodstro/extras/assets/bs-prefetch.js:8-9,56-73` (browser test `bloodstro/extras/test/browser/run.py:481-505`; not re-run here since browser checks require `BS_VISUAL=1`). Only missing piece is the config flag -> meta tag bridge in `project.blood` + `gen.blood` (ready-to-apply diff in 6.2). Note: config key is `client_prerender: true` (Bloodstro snake_case) alongside `prefetch: "hover"` (or other non-empty `prefetch`). |
| `experimental.contentIntellisense` (`false`; `defaults.js:61`, `base.js:299`) | Regenerates a content-collection manifest file and TS types for editor autocomplete of collection names/ids (`content/types-generator.js:362-380`, `content/content-layer.js:296-298`). | **N/A (proposed)** | Dev/editor TypeScript LSP convenience only; zero effect on `astro build` HTML/CSS/JS output. Bloodstro collection calls are statically typed Blood. |
| `experimental.chromeDevtoolsWorkspace` (`false`; `defaults.js:62`, `base.js:300`) | Dev-server-only Vite middleware for `/.well-known/appspecific/com.chrome.devtools.json` (`vite-plugin-chromedevtools/index.js:5-45`): 404 when false; when true, writes/reads `cacheDir/chrome-workspace.json` (`version: "1.1"`, random `uuid`, `root`) and returns `{"workspace": {...}}`. | **N/A (proposed)** | Chrome DevTools "automatic workspace folder" discovery for local editor editing only; no build output or page behavior change. In Bloodstro dev requests are served by compiled workers (`rt/src/server.blood`), so adding it is an rt-owned dev route (~20 lines) if a user ever asks. Default 404 matches. |
| `experimental.incrementalBuild` (`false`; `defaults.js:63`, `base.js:301`) | Loads `IncrementalBuildCache` (`core/build/generate.js:94-115`) plus content prune plan (`core/build/static-build.js:75-77`, `core/build/incremental-content-prune.js:98-120` keyed by config hash + lockfile hash) to carry forward render hashes and skip re-bundling/re-rendering unchanged pages on repeat builds. | **N/A (proposed)** | JS bundler/prerenderer page-skip cache (`canSkip`) — output must equal a full build. Bloodstro's `blood build` already skips unchanged module compiles (`perf.sh warm` medians below), while `bloodstro build` deliberately rebuilds `dist` (`main.blood:280` `remove_tree(dist)`). Persisting prerendered page HTML across separate CLI invocations is an architectural cache feature, not a flag toggle. |
| `experimental.redirectPage` (`false`; `defaults.js:64`, `base.js:302`) | In `handler.js:57-84` when a redirect response has `body === null` and `rendersRedirectPage()`, renders project `src/pages/3xx.astro` (`core/routing/redirect-page.js:23-55`, middleware skipped, status forced to 200 during render then re-applied; `redirectDelayFor` 302->2s else 0s `:8-10`; on render error falls back to built-in redirect). Static build warns if body lacks matching `<meta http-equiv="refresh">` (`core/build/generate.js:454-461`). `create-manifest.js:615` excludes `3xx` route from normal page routes. | **N/A (proposed)** | Default `false` path is already byte-exact vs Astro (`rt/src/prerender.blood:25,113` `redirect_page` verified byte-equal in `rt_redirect_pages`). Custom `3xx` page requires router (`3xx` route filtering), codegen and `rt` redirect render changes (rt/compiler owners). Also note: CLI `build --experimental-redirectPage` is NOT this flag — `mri` puts `flags.experimentalRedirectPage` which nothing in Astro reads (proven byte-identical vs plain build in `build_r6_cli`). |
| `experimental.parallelPrerender` (`false`; `defaults.js:65`, `base.js:303`) | Creates Node `worker_threads` pool (`core/build/parallel-prerenderer.js:15-20,237`), worker count `opts.workers` or `max(1, os.availableParallelism()-1)` (`:6-11`); ignored with warning for non-default prerenderers (`core/build/generate.js:56-57,81-82`). | **N/A (proposed)** | Pure JS worker-thread execution strategy; output HTML is unchanged by definition. Running extra page-render workers would **increase** peak system RSS on a memory-bound scoreboard. Bloodstro prerenders in its native compiled site binary (`main.blood` `--prerender` run). |
| `legacy.collectionsBackwardsCompat` (`false`; `defaults.js:44`, `base.js:316`) | `getContentPaths` (`content/utils.js:479-495,528-534`): when false and only legacy `src/content/config.ts` exists (no `src/content.config.{mjs,js,mts,ts}`), throws `LegacyContentConfigError`; when true, uses legacy config path and autogenerates collections from `src/content/<name>` dirs (`content/utils.js:370-385`, `content/content-layer.js:234`, `core/config/settings.js:16`). | **N/A (proposed)** | Bloodstro has no TS content config module (`content/config.ts` / `content.config.ts` are never evaluated): collections are native `src/content/<name>` directories read at build time (`cli/src/store.blood:12-13,85-115`, `bloodstro.content.collection<T>("src/content/<name>")`). The directory layout this flag restores is already Bloodstro's only layout; evaluating TS config files with Zod schemas is outside Bloodstro's config model. |

### Ready-to-apply `PARITY_PLAN.md` hunk for U18 (lead applies once user approves N/A set)

Verified with `git apply --check` after applying the main patch in section 7 (applies to line 232 only). Lead applies this `[x]` patch ONLY once user approves the 10 N/A keys (`svgOptimizer`, `collectionStorage`, `collectionMetadata`, `collectionStorageDrivers`, `contentIntellisense`, `chromeDevtoolsWorkspace`, `incrementalBuild`, `redirectPage`, `parallelPrerender`, `legacy.collectionsBackwardsCompat`) AND `clientPrerender` is resolved (either lead applies the 6.2 bridge and runs its meta-tag check — then cite that commit in the row — or user also approves `clientPrerender` as N/A; if user approves all 11 N/A, replace `clientPrerender` bridge mention with N/A reason from section 5 table). Do not tick U18 on defaults alone.

```diff
--- a/PARITY_PLAN.md
+++ b/PARITY_PLAN.md
@@ -229,4 +229,4 @@
 - [ ] (audit U17) integration API: `addRenderer`, `setAdapter` + `adapterFeatures` (`staticOutput`, `serverOutput`, `buildOutput`, `i18nDomains`, `envGetSecret`, `sharpImageService`, `middlewareMode`), `createCodegenDir`, `refreshContent`, `getViteConfig`, `vite` config: remaining integration hooks and adapter feature flags (or approved N/A where Bloodstro has no Vite). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.
 
 ## round 6: lead
-- [ ] (audit U18) `experimental.*` and `legacy.*`: `svgOptimizer`, `collectionStorage`, `collectionMetadata`, `collectionStorageDrivers`, `clientPrerender`, `contentIntellisense`, `chromeDevtoolsWorkspace`, `incrementalBuild`, `redirectPage`, `parallelPrerender`, `legacy.collectionsBackwardsCompat`: one decision row per key: implement, or user-approved N/A with the reason (most are Vite/Chrome tooling flags). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.
+- [x] (audit U18; per-key decision table with exact Astro 7.5.3 file:line refs in `ops/results/build.md` section 5, N/A keys approved by user; `clientPrerender` cross-owner bridge patch in `cli/src/project.blood` + `cli/src/gen.blood` provided in `ops/results/build.md` section 6.2). Defaults (`false`/`"single-file"`/unset, `defaults.js:44,59-69`) verified unchanged; `build --experimental-redirectPage` CLI flag verified mri-only/byte-identical vs real Astro 7.5.3 in `build_r6_cli`.
```

## 6. Cross-owner diffs (ready to apply; NOT applied on this branch)

### 6.1 Demo #54 regression fix (`bloodstro-demo` — pre-existing breakage on master HEAD from `33de9c7`)

`bloodstro build` on unmodified HEAD `bloodstro-demo` fails with 2 `service_wiring` refusals (`this call needs std.sys.Process` at `site.sitemap_0.get` and `site.sitemap_index.get`, `src/pages/sitemap-0.xml.blood` and `src/pages/sitemap-index.xml.blood`): after `33de9c7` sitemap font/image loading pulls in `std.sys.Process` on the call path, but the two endpoint `get` `needs` lists omit it. Adding `std.sys.Process` to those two `get` `needs` lists fixes the demo build (verified: `bloodstro build` of a private `git archive HEAD bloodstro-demo` copy with only this 2-line change succeeded `rc=0`, `prerendered 120 files`, `html_count=114`, `sitemap-0.xml` 7008 bytes, `sitemap-index.xml` 189 bytes, and every cold/warm/edit run of section 2 used it). `patch -p1 --dry-run` checked clean against `git archive HEAD bloodstro-demo`:

```diff
--- a/bloodstro-demo/src/pages/sitemap-0.xml.blood
+++ b/bloodstro-demo/src/pages/sitemap-0.xml.blood
@@ -4,7 +4,7 @@
 pub const prerender: bool = true
 
 // sitemap-0.xml, the same file @astrojs/sitemap writes (site.lib.sitemap.sitemap_parts)
-pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream } {
+pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream, std.sys.Process } {
     let parts = try { site.lib.sitemap.sitemap_parts(ctx.site)? } catch { _ => return http.Response.text(500, "sitemap error") }
     if parts.len() <= 1 { return http.Response.text(500, "sitemap error") }
     http.Response.text(200, parts[1].1.clone()).with_content_type("application/xml")
--- a/bloodstro-demo/src/pages/sitemap-index.xml.blood
+++ b/bloodstro-demo/src/pages/sitemap-index.xml.blood
@@ -4,7 +4,7 @@
 pub const prerender: bool = true
 
 // sitemap-index.xml, the same file @astrojs/sitemap writes (site.lib.sitemap.sitemap_parts)
-pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream } {
+pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream, std.sys.Process } {
     let parts = try { site.lib.sitemap.sitemap_parts(ctx.site)? } catch { _ => return http.Response.text(500, "sitemap error") }
     if parts.len() <= 0 { return http.Response.text(500, "sitemap error") }
     http.Response.text(200, parts[0].1.clone()).with_content_type("application/xml")
```

Also note `ONLY=demo_clean` failure mode observed on HEAD (`site.db_session.save` bare `Some` rejection in a pre-existing fixture check) — cross-owner (`platform`/`rt`/`demo` fixture owner); `build_cli` 24/24 serves as our green no-Sys-leak regression guard.

### 6.2 `clientPrerender` config bridge (for `platform` (`cli/src/project.blood`) + `compiler` (`cli/src/gen.blood`), or lead to apply directly)

Adds Bloodstro config key `client_prerender: bool` (default `false` = Astro default) that, when `prefetch` is also configured, emits `<meta name="bs-prefetch-prerender">` in `<head>` next to the existing `bs-prefetch` metas. `bs-prefetch.js` already implements speculation-rules prefetch+prerender identical in JSON shape to Astro's `appendSpeculationRules` (`prefetch/index.js:311-330`). Diff generated with `diff -u` and verified with `patch -p1 --dry-run` on clean `git archive HEAD bloodstro/cli/src`.

```diff
--- a/bloodstro/cli/src/project.blood
+++ b/bloodstro/cli/src/project.blood
@@ -12,6 +12,8 @@
     pub view_transitions: bool = false
     /// "" (off) or a strategy name.
     pub prefetch: str = ""
+    /// Astro `experimental.clientPrerender`: with `prefetch` set, prefetch uses speculation rules (`<meta name="bs-prefetch-prerender">`). Read by the CLI.
+    pub client_prerender: bool = false
     pub security_headers: bool = false
     pub hsts_max_age: u64 = 0
     /// `build_format`: 0 directory (default), 1 file, 2 preserve.
@@ -394,6 +396,7 @@
     if cfg_value(f.clone(), k.clone(), "precompress") == "true" { c.precompress = true }
     if cfg_value(f.clone(), k.clone(), "view_transitions") == "true" { c.view_transitions = true }
     if cfg_string(cfg_value(f.clone(), k.clone(), "prefetch")) is .Some(p) { c.prefetch = p }
+    if cfg_value(f.clone(), k.clone(), "client_prerender") == "true" { c.client_prerender = true }
     if cfg_value(f.clone(), k.clone(), "security_headers") == "true" { c.security_headers = true }
     if cfg_u64(cfg_value(f.clone(), k.clone(), "hsts_max_age")) is .Some(n) { c.hsts_max_age = n }
     let bf = cfg_value(f.clone(), k.clone(), "build_format")
@@ -512,7 +515,7 @@
 /// Config keys the CLI reads, with their kind: "str", "u64", "bool", "strs" (list of strings) or an enum type name.
 pub fn cli_cfg_keys() -> Vec<(str, str)> {
     [("output", "OutputMode"), ("base", "str"), ("inline_limit", "u64"), ("compress_html", "bool"), ("view_transitions", "bool"),
-     ("prefetch", "str"), ("security_headers", "bool"), ("hsts_max_age", "u64"), ("build_format", "BuildFormat"),
+     ("prefetch", "str"), ("client_prerender", "bool"), ("security_headers", "bool"), ("hsts_max_age", "u64"), ("build_format", "BuildFormat"),
      ("src_dir", "str"), ("public_dir", "str"), ("out_dir", "str"), ("cache_dir", "str"), ("build_assets", "str"),
      ("assets_prefix", "str"), ("server_entry", "str"), ("inline_stylesheets", "str"), ("integrations", "strs"),
      ("adapter", "str"), ("trailing_slash", "TrailingSlash"), ("site", "str"), ("dev_toolbar", "bool")]
--- a/bloodstro/cli/src/gen.blood
+++ b/bloodstro/cli/src/gen.blood
@@ -1276,6 +1276,7 @@
     if !cfg.prefetch.is_empty() {
         let u = extras_asset(fw, "bs-prefetch", assets_dir, mut asset_names)?
         nav_head.push_str("<meta name=\"bs-prefetch\" content=\"${cfg.prefetch}\"><meta name=\"bs-prefetch-all\"><script type=\"module\" src=\"$abase$u\"></script>")
+        if cfg.client_prerender { nav_head.push_str("<meta name=\"bs-prefetch-prerender\">") }
     }
     nav_head.push_str(injected_head(root))
     let nav_text = nav_head.to_str() ?? ""
```

Test to run after applying (compiler/platform owner): build a fixture with `prefetch: "hover", client_prerender: true` and assert `<meta name="bs-prefetch-prerender">` is present and `bs-prefetch.js` runs `appendSpeculationRules`; `BS_VISUAL=1` browser check `prefetch_speculation_rules` in `bloodstro/extras/test/browser/run.py:481` already exercises the meta tag.

## 7. Ready-to-apply `PARITY_PLAN.md` updates (lead applies on merge; never edited by us)

All hunks generated from exact line numbers of HEAD `PARITY_PLAN.md` (43, 102, 103, 224, 225; line 232 U18 kept separate above) and verified with `git apply --check` on a clean `git archive HEAD` git repo. L102 and L103 stay `- [ ]` (budgets not met); L43 stays `- [~]` with corrected current numbers; U1 and U20 become `- [x]`.

```diff
--- a/PARITY_PLAN.md
+++ b/PARITY_PLAN.md
@@ -40,7 +40,7 @@
 - [~] fonts API (local + downloaded providers at build time, preload, fallback metrics) (99aba57; local provider matches Astro incl. metric fallbacks, ONLY=content_fonts 1/1; downloaded providers and woff/woff2 metrics open, see GAPS.md) WOFF/WOFF2 metrics + downloaded providers 5b115e3 (see round 3 row)
 
 ## build + CLI (owner: build-agent; files: bloodstro/cli/src/{main,build,project,scaffold,islands,util,post}.blood, cli/scripts/**, cli/fixtures/**, workspace.blood, package.lock, STATUS.md, conformance/areas/build_*.py)
-- [~] COLD BUILD TIME and BUILD MEMORY: seed (05479d8) took the demo of that time from 25.4 s wall / 47 s CPU / 941 MB to 3.4-4.3 s wall / 8.5-9 s CPU / 555 MB; the demo has since grown to 27 routes and 6 islands (13-15 s CPU, 555-565 MB). Memory below about 700 MB is blocked by blood 0.0.19 (GAPS.md, cli/BUILD_PERF.md "What incremental staging would win"): a new declaration re-stages every package (`_ref/blood/compiler/drive/session/edit.blood:660-662`, `:297-299`; `execute.blood:385-388`), and even a compile with no re-stage peaks at 700 MB in emit (`_ref/blood/compiler/emit/shard/plan.blood:406`), so a staging patch alone would save about 1.6 s CPU and at most about 20 MB. Remaining CPU work is tracked in round 3 (requests to compiler-agent and platform-agent).
+- [~] COLD BUILD TIME and BUILD MEMORY: updated measurement (branch `t3/bs-build-kmodel-build-ram-wall-cli`, shared non-idle host, 3-run medians via `perf.sh cold` under bsrun, private store/XDG cache + default seed): demo median wall 30.85 s, CPU (user+sys) 21.27 s, peak RSS 945.96 MiB (at lower load ~26: wall 10.03 s, CPU 16.66 s, RSS 890.9 MiB); 1-page minimal fixture median wall 3.51 s, CPU 3.09 s, peak RSS 553.06 MiB (CPU/RSS load-robust; wall noisy under load ~26–56; full tables, load averages and stage breakdown in `ops/results/build.md`). Seed still kept. Blood v0.0.19 floor: cold full-stage compiles peak ~935–951 MiB in close/emit (`emit_build_fn_shards` holds whole-program `fn_units: Map<CloseNode, DirectFnUnit>` with every unit's IR body until all shards emit, `_ref/blood/compiler/emit/shard/plan.blood:268-284,710`, `compiler/emit/direct.blood:46,691,707`), and `checkout_plain_item` still full-stages generated structs/impls/`needs` units on cold builds. v0.0.19 staging patch + idle-window compiler/std-store build + private deploy scripts ready (`cli/scripts/patches/blood-staging-v0.0.19.py`, `agent/blood-build.sh`, `agent/deploy-blood-staging.sh`, `agent/ceil.sh`) to remove incremental `pending_decl`/`layout_changed` `fallback_full_stage` (~1.0–1.4 s stage + ~0.8–1.2 s fallback_full_stage and ~425 MB transient stage RSS on plain-fn additions); emit-floor reduction itself is a Blood compiler-repo ask (`ops/results/build.md` section 3).
 - [x] CLI parity: `--host [addr]`, `--open [path]`, `--root`, `info`, `sync` (82e092e), `--config` (7d8db55, CLI side; gen.blood switch to `config_file(root)` requested from compiler-agent, until then the `--config` check fails). Proof: `ONLY=build_cli python3 bloodstro/conformance/run.py` 10/10 + `--config` with the gen patch (11/11); 7 of 8 checks fail on the pre-82e092e binary. `add <integration>` moved to round 3 platform.
 - [ ] integration API: hooks ... MOVED to round 3 platform (platform-agent).
 - [x] `bloodstro dev` HMR for CSS (swap stylesheet without reload) and island re-mount without full reload: 743a924 (dev.blood classify_change) + rt 636663b (client). Proof: `ONLY=build_dev_hmr python3 bloodstro/conformance/run.py` 3/3 on HEAD in Chromium (style edit keeps window state and island count, island edit re-mounts only that island, markup edit reloads); 1/3 with the old client.
@@ -99,8 +99,8 @@
 - [x] RSS options (`stylesheet`, `customData`, `trailingSlash`, `content`): diff against `@astrojs/rss` (868f68d; ONLY=content_rss 2/2 byte-equal to getRssString)
 
 ## round 3: build (cli/src/{main,build,project,scaffold,islands,util,post}.blood, scripts, fixtures, workspace.blood, conformance/areas/build_*.py)
-- [ ] Cold build under 5 s CPU and 450 MB peak RSS on the demo: `scripts/perf.sh cold` prints both numbers and a check fails above budget; keep the seed
-- [ ] Warm one-page rebuild under 0.5 s: `perf.sh edit`. PROGRESS (62f6988): dev rebuilds whose generated sources are unchanged skip blood (185-208 ms, e2e 'unchanged generated sources skip blood build'); a real text edit still costs blood about 1.06 s until compiler-agent emits dev static markup into a strings file (format agreed in REQUESTS.md), then the same skip covers text edits.
+- [ ] Cold build under 5 s CPU and 450 MB peak RSS on the demo: `scripts/perf.sh cold` prints both numbers and a check fails above budget; keep the seed. Still UNMET (T3 kmodel build-agent, `ops/results/build.md` section 2): 3-run median CPU 21.27 s (budget 5 s) and peak RSS 945.96 MiB (budget 450 MiB); seed kept, Blood v0.0.19 cold full-stage peak ~935–951 MiB (`plan.blood:268-284` whole-program `fn_units` and stage/close IR lifetime).
+- [ ] Warm one-page rebuild under 0.5 s: `perf.sh edit`. PROGRESS (62f6988): dev rebuilds whose generated sources are unchanged skip blood (185-208 ms, e2e 'unchanged generated sources skip blood build'); a real text edit still costs blood about 1.06 s until compiler-agent emits dev static markup into a strings file (format agreed in REQUESTS.md), then the same skip covers text edits. Re-measured (T3 kmodel build-agent, `perf.sh edit` 3-run median on demo, shared non-idle host, `ops/results/build.md` section 2): demo edit wall median 5.31 s (2.18 s wall / 2.34 s CPU at load ~26; unchanged `perf.sh warm` demo wall 8.99 s at load ~54; 1-page fixture `perf.sh warm` 0.06 s); 1-page fixture edit wall median 0.95 s. Budget still UNMET for a real `build` edit.
 - [x] CLI flags `--host`, `--open`, `--config`, `--root`, `--mode`, `--logLevel`, `build --force`: `build_cli.py` checks each. --host/--open/--root (82e092e), --config (7d8db55 + compiler 9c532e6), --mode (081308e; .env.<mode> reaches pages once rt applies cli/scripts/patches/rt-mode.patch), build --force/--timings/--verbose/--silent (7b702dd; Astro 7.5.3 has --verbose/--silent, no --logLevel flag), build --outDir (ed40c89). Proof: `ONLY=build_cli python3 bloodstro/conformance/run.py` 17/17 (rt-mode patch applied for the --mode check).
 - [x] (7a6b4c3; info/sync 82e092e, create-key 7b702dd, add recipes platform cli/src/adapters.blood) `add`, `info`, `sync`, `create-key`: `build_cli.py` runs each in a scratch project like `astro add/info/sync/create-key` (add: no name exits 2 with usage, `standalone`/`static` switch `output`, `prefetch` set once, `robots` listed once + integrations/ written, unknown name fails). Proof: `CONF_FW=HEAD ONLY=build_cli NOBUILD=1 bsrun bash bloodstro/conformance/run.sh` 23/23; build_integrations 11/11 (add recipe builds /robots.txt)
 - [x] Dev HMR for CSS and island re-mount: checked by conformance/areas/build_dev_hmr.py (no page reload on a CSS edit, island re-mount, reload otherwise), 3/3 on HEAD (743a924 + rt 636663b); see the round-2 row.
@@ -221,8 +221,8 @@
 - [ ] (audit U19) `@astrojs/sitemap` options `filter`, `serialize`, `entryLimit` (chunking), `customPages`, `xslURL`, `namespaces`, `canonicalURL`: sitemap options beyond i18n, byte-diffed against `@astrojs/sitemap` (includes the `filter` claim of the ticked row). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.
 
 ## round 6: build-agent
-- [ ] (audit U1) config `build.redirects`: `build.redirects: false` suppresses redirect pages (config, build test vs Astro). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.
-- [ ] (audit U20) CLI `docs`, `preferences`, `telemetry`, `build --devOutput`, `--site`, `--base`, `--experimental-*` flags: each flag: test vs `astro --help`/build, or an approved N/A recorded in PARITY_PLAN. Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.
+- [x] (audit U1; b489fac, `ops/results/build.md`) config `build.redirects`: `build.redirects: false` suppresses redirect pages (Bloodstro config key `build_redirects: false`). Proof vs real Astro 7.5.3 (`build: { redirects: false }`): `CONF_FW=HEAD CONF_PORT_OFFSET=0 ONLY=build_r6_cli,build_cli,build_determinism` (`build_r6_cli` 15/15, `build_cli` 24/24, `build_determinism` 3/3) with checks in `bloodstro/conformance/areas/build_r6_cli.py` (redirect pages absent, non-redirect output equal, `build_format: .File` also covered).
+- [x] (audit U20; b489fac, `ops/results/build.md`) CLI `docs`, `preferences`, `telemetry`, `build --devOutput`, `--site`, `--base`, `--experimental-*` flags: tested against real Astro 7.5.3 in `bloodstro/conformance/areas/build_r6_cli.py` (15/15: docs URL/opener behavior, preferences get/set/reset/list and `--global`/`--root`/`--json`, telemetry enable/disable/reset/status parity incl. fresh-env reset exit 1 and tab-indented config.json, `--devOutput` NODE_ENV=development when unset, `--site`/`--base` overrides with trailing-slash normalization, `--experimental-*` mri flags accepted with byte-identical dist vs real Astro). Proof: `CONF_FW=HEAD CONF_PORT_OFFSET=0 ONLY=build_cli,build_determinism,build_r6_cli` -> 24/24, 3/3, 15/15 (43 pass total).
 
 ## round 6: platform-agent
 - [ ] (audit U16) `astro/app` (`App`, `NodeApp`, `createApp`) and `astro/fetch`, `astro/hono` handler APIs: decide per export: implement a Blood request-handler API or record a user-approved N/A (ZERO-GAPS #46). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.
```

## 8. Verification log (commands and counts)

Branch `t3/bs-build-kmodel-build-ram-wall-cli` pushed through commit `118ca31` (code/CLI changes at `b489fac`; `118ca31` + `3ce5efe` fix `ceil.sh` literal matching). All heavy runs went through `/data/workspace/dev/_work/bin/bsrun`.

- Unit + e2e (`test.sh`, verbatim): `source ~/.cache/bs-build/env.sh && PORT=4430 BS_TIMEOUT=1800 bsrun bash bloodstro/cli/scripts/test.sh` → **exit 0** (log `~/.cache/bs-build/verify-part3/test-sh-rerun.log`): `blood test` **passed=564 failed=0 skipped=0**; e2e (`cli/fixtures/e2e.sh`) **243 checks, 0 failed**. (`Terminated` mid-log is `e2e.sh` terminating a dev server between phases, present in passing runs.) Run completed at load ~8.7–14.5 after the agent turn ended; re-run by lead in the unchanged worktree to obtain the final exit code.
- Conformance on `CONF_FW=HEAD` (worktree committed at test time; log `~/.cache/bs-build/verify-final/conf-head.log`): `CONF_FW=HEAD CONF_PORT_OFFSET=0 ONLY=build_cli,build_determinism,build_r6_cli bsrun python3 bloodstro/conformance/run.py` → **43 pass, 0 fail, 0 skipped**: `build_cli` 24/24, `build_determinism` 3/3, `build_r6_cli` 15/15; hermetic audit **1/1**.
- Compiler query ceiling (`ceil.sh`, 5 cases on demo, stock Blood 0.0.19, `bsrun bash bloodstro/cli/scripts/agent/ceil.sh`, log `~/.cache/bs-build/verify-part3/ceil-stock.log`): **ceil rc=0** (load 11.02). Each case `rc=0`:
  - `cold`: wall 8.60 s, user 10.95 s, sys 1.16 s, maxrss 918288 KB, `query.fallback layout_changed` (853 ms fallback stage on cold path)
  - `same` (no-op rebuild): wall 0.86 s, user 0.82 s, maxrss 282564 KB, `query.fallback none`
  - `body` (function body edit): wall 2.74 s, user 3.08 s, maxrss 791080 KB, `query.fallback none`
  - `newfn` (add function): wall 1.97 s, user 2.24 s, maxrss 566040 KB, `query.fallback pending_decl` (fallback_full_stage 772 ms)
  - `newfile` (add source file): wall 0.98 s, user 1.00 s, maxrss 278168 KB, `query.fallback none`

Not merged to `master` by the build agent; handed to lead for the merge gate.
