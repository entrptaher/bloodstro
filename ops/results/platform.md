# platform-agent result file (`t3/bs-platform-kmodel-integrations`)

Base: master `4aa5da4`. Isolated worktree only; `/home/ubuntu/dev` (`/data/workspace/dev`) never edited or built into.

## Commits on branch (chronological)

- `5b8b34c67d328a4451ae22a5900116b0d5523e58` — Slice A: row 45 remaining hooks (`route:setup`, `build:setup`, `build:ssr`, `build:generated`, `config:done`) in Astro's order; `build_integrations` 13/13.
- `1532de4737fd650d430d59982e99677f7419ce4b` — Slice B: Vue/Preact/Solid framework slots (`<astro-slot>` wrappers on SSR and client), framework-only loader script emission on pages with framework islands (`gen.blood`, `islands.blood` `__loader` asset even with 0 Blood islands), jsdom mount harness `islands/test/node/framework_mount.mjs`.
- `f41f89ae073f2156f2aea6fed33b9b32a4ebbc2e` — Slice C / U19: sitemap options (`filter`/`serialize` named config fns, `entryLimit`, `filenameBase`, `customPages`, `customSitemaps`, `xslURL`, `namespaces`, `canonicalURL`); new `build_r6_sitemap.py` (13 checks); server `out_dir` fix in `write_build_sitemap` call.
- `6c89adb0322582124658a4f2248c150ab138e762` — Slice D1 / U17: `set_adapter`, `AdapterSpec`/`AdapterFeatures`/`FeatureSupport`, `validate_supported_features`, `add_renderer`, `create_codegen_dir`, `normalize_codegen_dir`, `resolve_middleware_mode`, `refresh_content`, hook runner flags `--build-output`/`--command` and `api.integration` module name, `log`/`warn`/`elog`/`hint`/`renderer`/`refresh` output parsing with `astro:jsx` last; new `build_r6_hooks.py` (28 checks).
- `ba4d0e0e4d579f9d2ba7df84d6f1df20537bb4c4` — Slice D2 / U16: new `build_r6_app.py` (14 checks vs live Astro 7.5.3). **All `CONF_FW=HEAD` proofs below ran at this commit** (later commits touch only `bloodstro-demo` sitemap `needs` and this report).
- `5699a2c9c6b9884424402b5b3742f4ec89e3b157` — Cross-owner minimal fix (4 files, 1 line each in `bloodstro-demo`): add `std.sys.Process` to `needs` of `sitemap_parts` and its two sitemap endpoint `get` handlers (plus `ondemand` overlay). Root cause: pre-existing master `33de9c7` added `std.sys.SystemProcess` to `site.caps.Sys` (gen.blood:2244), so `build_pages` requires `std.sys.Process`; demo's hand-written `needs` lists predated that and lacked it. Without this, every `demo_*` fixture build fails on master.
- Report commit (on top of `5699a2c9c6b9884424402b5b3742f4ec89e3b157`, adds only this file `ops/results/platform.md`): reported to lead in final reply.

## Proving commands and exact results

All blood build/test/conformance commands run via `/data/workspace/dev/_work/bin/bsrun`, after `source $HOME/.cache/bs-platform/env.sh` (from `source ops/wt-setup.sh platform`), `TAILWINDCSS=$HOME/.cache/bs-build/bin/tailwindcss`, `LIGHTNINGCSS=$HOME/.cache/bs-build/lcss/node_modules/lightningcss-cli/lightningcss` (where needed by fixtures), `CONF_PORT_OFFSET=9000` (our assigned offset; preflight checked free ports). `CONF_FW=HEAD` snapshots only committed code from `git archive HEAD` and runs the snapshot `run.py` (hermetic area included automatically).

```bash
source $HOME/.cache/bs-platform/env.sh
export TAILWINDCSS=$HOME/.cache/bs-build/bin/tailwindcss LIGHTNINGCSS=$HOME/.cache/bs-build/lcss/node_modules/lightningcss-cli/lightningcss
# CLI unit + e2e tests (run after rebuilding CLI on committed sources):
/data/workspace/dev/_work/bin/bsrun bash bloodstro/cli/scripts/test.sh
# Final owned/related conformance at ba4d0e0 (JOBS=2):
CONF_FW=HEAD CONF_PORT_OFFSET=9000 JOBS=2 ONLY=build_deploy,build_ecosystem,build_frameworks,build_integrations,build_island_props,build_r6_app,build_r6_hooks,build_r6_sitemap,build_sitemap,build_tailwind,compiler_frameworks,compiler_islands,content_sitemap,rt_fetch \
  /data/workspace/dev/_work/bin/bsrun python3 bloodstro/conformance/run.py
# Demo areas (master run fails on sitemap needs; on our branch the demo sitemap needs fix makes them pass once merged — see demo section):
CONF_FW=HEAD CONF_PORT_OFFSET=9000 JOBS=2 ONLY=demo_frameworks,demo_slots,demo_island,demo_hooks,demo_sitemap,demo_routes,demo_session,demo_middleware,demo_scripts,demo_styles \
  /data/workspace/dev/_work/bin/bsrun python3 bloodstro/conformance/run.py
```

- `test.sh` at `ba4d0e0` (log `$HOME/.cache/bs-platform/test-final.log`): **rc=0, unit `passed=565 failed=0 ... refused=0`, e2e `243 checks, 0 failed`**.
- U17 `CONF_FW=HEAD` (`ONLY=build_r6_hooks,build_integrations,build_frameworks` at `6c89adb`): **47 pass, 0 fail, 1 skipped** (`build_r6_hooks` 28/28, `build_integrations` 13/13, `build_frameworks` 5/5 + 1 browser SKIP, `hermetic` 1/1).
- U16 `CONF_FW=HEAD` (`ONLY=build_r6_app,rt_fetch` at `ba4d0e0`): **19 pass, 0 fail, 0 skipped** (`build_r6_app` 14/14, `rt_fetch` 4/4, `hermetic` 1/1).
- Final `CONF_FW=HEAD` combined run at `ba4d0e0` (log `$HOME/.cache/bs-platform/final-conf.log`): **all 14 non-hermetic non-demo areas + `hermetic` pass: 125 pass total (124 area checks + 1 hermetic), 0 fail among non-demo areas, 7 browser SKIPs in non-demo areas** (10 browser SKIPs in the whole log including 3 `demo_*` browser SKIPs; all Chromium checks skip cleanly with `BS_VISUAL` unset). Per area:
  - `build_deploy` 16/16 (row 47 adapters + add/docker/systemd/sitemap/tailwind)
  - `build_ecosystem` 6 pass / 2 browser SKIP (row 149 Partytown 3/3 + alpine/hooks)
  - `build_frameworks` 5 pass / 1 browser SKIP (rows 145, 146, framework slots, L173 framework Vue/slot support)
  - `build_integrations` 13/13 (row 45 hooks in Astro's order)
  - `build_island_props` 2/2 (row 82 tagged Date/Map/Set/BigInt/URL props + slots)
  - `build_r6_app` 14/14 (U16 row 228, plus row 69 `Steps` composition)
  - `build_r6_hooks` 28/28 (U17 row 229)
  - `build_r6_sitemap` 13/13 (U19 row 221 + row 91 `filter` audit)
  - `build_sitemap` 4/4 (row 165)
  - `build_tailwind` 5/5 (row 144)
  - `compiler_frameworks` 4/4 (row 173 incl. `.vue` SFC rejection assertion)
  - `compiler_islands` 8 pass / 4 browser SKIP (sanity: island directives/slots unaffected)
  - `content_sitemap` 2/2 (sitemap format byte-equal)
  - `rt_fetch` 4/4 (row 69 `src/fetch.blood` wrapping)
  - `hermetic` 1/1 (no undeclared external paths used by areas)
- Honest `build_r6_app` details: in `app-render` `/old` config redirect both sides return **301** with `location=/new` (Astro's `redirects` option returned 301 in the tested standalone server even with `{ status: 302, ... }`; Blood also emitted 301, and `text/plain` content-type on Blood's bodiless redirect vs no content-type on Astro — the check compares status + `location` for 3xx). `fetch-steps` compares status, `x-step`, `x-mw`, `content-type` (before `;`) and `<p id="m">` body text across 6 paths. `Steps.actions` ran its `.None` branch (fixture has no `src/actions.blood`).

## Demo (`demo_*`) areas: what failed on master, what I fixed, and exact verification results

### Root causes found (both pre-existing on master before this branch)
1. **`std.sys.Process` missing from demo sitemap `needs` lists.** Master commit `33de9c7` ("content: network content at build time...") added `std.sys.SystemProcess` to the `site.caps.Sys` bundle (`gen.blood:2244`), so generated `site.routes.build_pages` / `prerender_paths` require `std.sys.Process`. `bloodstro-demo`'s hand-written `needs` rows only listed `{ Clock, Fs, Env, Stdio, Random, bloodstro.rt.Stream }` — so `sitemap_parts` failed `service_wiring` ("this call needs std.sys.Process"), and once `sitemap_parts` got it, its two endpoint callers failed for the same reason.
   - **My minimal cross-owner fix (commit `5699a2c9c6b9884424402b5b3742f4ec89e3b157`)**: added `std.sys.Process` (1 line per file, `needs` only; `fails` unchanged) to 4 files:
     - `bloodstro-demo/src/lib/sitemap.blood`
     - `bloodstro-demo/ondemand/src/lib/sitemap.blood` (server overlay)
     - `bloodstro-demo/src/pages/sitemap-index.xml.blood`
     - `bloodstro-demo/src/pages/sitemap-0.xml.blood`
   - I also had the same `Process` need in my owned `cli/src/adapters.blood` generated `sitemap_route` (fixed in `f41f89a`/`1532de4` branch commits).
   - `bloodstro-demo/src/data/compare/**` text snapshots were intentionally left untouched (they are display fixtures, not compiled code).
2. **Pre-existing `rt`/`gen.blood`/`demo-ssr` partial-merge skew on master `4aa5da4` (NOT fixed on my branch — belongs to rt branch merge).** After fixing (1), the 5 server/SSR demo areas all fail building the `demo-ssr` fixture with 2 Blood compile errors unrelated to any file I touched:
   - `[check] rejected unknown_field: no 'random_error' field on bloodstro.rt.Ctx ... (site.routes.render_server_island) at site/routes.blood:250:13`: master `gen.blood:1877` emits `if !ctx.random_error.is_empty() { ... }`, but master `rt/src` `Ctx` has no `random_error` field (at `ba4d0e0` `git grep random_error` in `rt` finds no `Ctx` field).
   - `site/db_session.blood:37:9` `rejected unsupported_pattern`: demo `src/lib/db_session.blood` matches `bloodstro.rt.random_hex(16)` with `.Some(h)` (`Option`), while master `rt/src/secure.blood:72` declares `pub fn random_hex(n: u64) -> str` (not `Option`).
   - **Exact resolving branch:** `t3/bs-rt-kmodel-parity-security` (commit `4d0d9e7` "rt: fail closed on random failure...") has `pub random_error: str = ""` on `Ctx` (`rt/src/ctx.blood:110`) AND `pub fn random_hex(n: u64) -> Option<str>` (`rt/src/secure.blood:81`), matching BOTH master `gen.blood` and demo `db_session.blood`. Once lead merges that rt branch together with this branch, both mismatches and the `Process` need mismatch are resolved. Please re-run the 5 SSR demo areas on merged `master` with `CONF_FW=HEAD`.

### Isolated verification method (never wrote to `/home/ubuntu/dev` or `/data/workspace/dev`)
- `_demo.py` only READS `_demo.DEV` (`git ls-files` + `rsync`) and builds into `BS_DEMO_WS`. I ran the standard unmodified `run.py` via a tiny wrapper script outside the worktree (`$HOME/.cache/bs-platform/run_demos_verify.py`) that inserts `bloodstro/conformance` and `areas` into `sys.path`, imports `_demo`, sets `_demo.DEV = <worktree>`, and calls `runpy.run_path(.../run.py, run_name="__main__")`. `CONF_FW=worktree` avoids `run.py`'s `CONF_FW=HEAD` re-exec (which would spawn a fresh Python process and lose the `_demo.DEV` override); `bloodstro/` in the worktree was verified clean (`git status --porcelain bloodstro/` empty) at commit `5699a2c`, so `CONF_FW=worktree` tested exactly committed `5699a2c` framework code + committed demo code.
- Isolated `BS_DEMO_WS=$HOME/.cache/bs-demo-platform-verify` so the shared `~/.cache/bs-demo` workspace was never touched.
- For `demo_frameworks` in a fresh `BS_DEMO_WS`: pre-seeded `astro-fw/node_modules` as per-package symlinks merging `~/.cache/bs-build/astro-tw/node_modules` (`@tailwindcss/vite` 4.3.5, `tailwindcss` 4.3.5) and `~/.cache/bs-build/astro-fw/node_modules` (`@astrojs/react` 7.1.11, react 19.3.1, astro 7.5.3), created `astro-fw/src` and `astro-fw/package.json`, and exported `TAILWINDCSS=$HOME/.cache/bs-build/bin/tailwindcss` (v4.3.5, matches package) and `LIGHTNINGCSS=$HOME/.cache/bs-build/lcss/node_modules/lightningcss-cli/lightningcss`.
- **Must use `JOBS=1` for `demo_*`:** `run.py` runs suites concurrently in a `ThreadPoolExecutor` (`JOBS` env), and all `demo_*` suites share `_demo.PORTS` (`DemoSite` port = `_demo.PORTS[0]`). With `JOBS=2` two demo areas contend for port 29136 (`check_port_free` fails with "port 29136 is already in use by pid ... demo-conf/.bloodstro/bin/site --static"). With `JOBS=1` no port conflicts occur and all servers are stopped between suites. I verified after runs that zero demo server processes remained and all demo ports were free.
- Wrapper script source:
```python
import os, runpy, sys
WT = "/data/home/.t3-instabox/40370f680f52ad0180875869388b586b/worktrees/dev/t3-06f8a1a2-b6e5281f5bedab8c"
os.chdir(WT)
conf_dir = os.path.join(WT, "bloodstro", "conformance")
sys.path.insert(0, os.path.join(conf_dir, "areas"))
sys.path.insert(0, conf_dir)
import _demo
_demo.DEV = WT
runpy.run_path(os.path.join(conf_dir, "run.py"), run_name="__main__")
```

### Results with the demo `Process` fix on committed `5699a2c` (log `$HOME/.cache/bs-platform/demo-static-jobs1b.log`)
`JOBS=1`, `ONLY=demo_frameworks,demo_slots,demo_hooks,demo_sitemap,demo_scripts` (+ automatic `hermetic`): **18 pass, 0 fail, 2 browser SKIPs (rc=0)**.
| Area | Pass | Skip (browser) | Fail | Notes |
|---|---|---|---|---|
| `demo_frameworks` | 6 | 1 | 0 | `/react` and `/tailwind` equal Astro twin; client:only island/bundle; Tailwind CSS rule-equal to `@tailwindcss/vite`; Chromium check skipped |
| `demo_hooks` | 3 | 0 | 0 | hooked Markdown/heading ids equal Astro |
| `demo_scripts` | 2 | 1 | 0 | glob keys/texts and hashed TS bundle equal Astro; Chromium check skipped |
| `demo_sitemap` | 4 | 0 | 0 | `sitemap-index.xml` and `sitemap-0.xml` byte-equal to `@astrojs/sitemap`, negative check, i18n alternates |
| `demo_slots` | 2 | 0 | 0 | function slot and named slot markup equal |
| `hermetic` | 1 | 0 | 0 | passes with isolated `BS_DEMO_WS` and worktree `_demo.DEV` |

The other 5 demo areas (`demo_island` 3 checks, `demo_session` 4, `demo_middleware` 4, `demo_routes` 10, `demo_styles` 3) failed only at the shared `demo-ssr` fixture build on the two pre-existing `rt` skew errors above (proven in `FAILURES.md` and by direct CLI build reproduction in the isolated workspace). I did not patch `rt` or `db_session.blood` from the platform branch to avoid conflicting with the rt branch's merge.

### Post-merge command for lead (once rt branch + this branch are merged to master)
`demo_*` need sequential runs (`JOBS=1`) to avoid `_demo.PORTS` collisions:
```bash
source ops/wt-setup.sh lead   # or lead's env
CONF_FW=HEAD CONF_PORT_OFFSET=9000 JOBS=1 ONLY=demo_frameworks,demo_slots,demo_hooks,demo_sitemap,demo_scripts,demo_island,demo_session,demo_middleware,demo_routes,demo_styles \
  /data/workspace/dev/_work/bin/bsrun python3 bloodstro/conformance/run.py
```
(If `demo_*` share ports in parallel with non-demo areas, `JOBS=1` avoids `_demo.PORTS` collisions among demo suites; non-demo areas use `lib.fixed_port(__name__, ...)` so they don't share `_demo`'s ports.)

## Row-by-row recommendations and verbatim current texts

Rows 45 and 47 at lines 45/47 are pointers to round 3 (line 113 and line 116 are already `[x]`); Slice A also extends line 113's evidence — patch appends to line 113 below. Row 69 text also serves rt-agent; listed here because `Steps` proves its open sub-claim.

### Line 45
Current:
```
- [ ] integration API: hooks ... MOVED to round 3 platform (platform-agent).
```
Proposed (`[x]`):
```
- [x] integration API: hooks ... MOVED to round 3 platform (platform-agent) — see round-3 Integration hooks row (extended in 5b8b34c with `route:setup`, `build:setup`, `build:ssr`, `build:generated`, `config:done` in Astro order; `build_integrations` 13/13 vs Astro 7.5.3).
```

### Line 47
Current:
```
- [ ] adapters: static, standalone server, Docker recipe, systemd unit ... MOVED to round 3 platform (platform-agent).
```
Proposed (`[x]`):
```
- [x] adapters: static, standalone server, Docker recipe, systemd unit ... MOVED to round 3 platform (platform-agent) — see round-3 Adapters row (`build_deploy` 16/16 vs @astrojs/netlify, @astrojs/vercel, @astrojs/cloudflare, Dockerfile build and `systemd-analyze` on HEAD).
```

### Line 69
Current:
```
- [~] (2374e2f: fetch(ctx, next) wrapping the whole pipeline, rt_fetch 4/4 with rt/patches/04-gen-fetch.py, waiting for compiler-agent; separate step handlers not expressible with second-class closures, GAPS.md) `src/fetch.blood` advanced-routing hook with `pages`, `middleware`, `actions` handlers: `rt_fetch.py` shows a user handler wrapping the page handler adds a header
```
Proposed (`[x]`):
```
- [x] (ba4d0e0; `Steps` in gen.blood:1945-1967, `build_r6_app` fetch-steps 6/6 + `rt_fetch` 4/4) `src/fetch.blood` advanced-routing hook with `pages`, `middleware`, `actions` handlers: `site.routes.Steps` (`steps.astro`, `steps.gate`, `steps.middleware`, `steps.actions`, `steps.pages`, signature `needs { site.caps.Sys, bloodstro.rt.Stream }`) composes the pipeline with closures; step composition output equals Astro 7.5.3 custom `src/fetch.ts` (`astro/fetch`) on 6/6 paths and `rt_fetch` wrapping handler 4/4. Note: host gate, config redirects and trailing-slash normalization run before `fetch`; Blood trailing-slash redirect is 308.
```

### Line 82
Current:
```
- [~] Island props with `Date`, `Map`, `Set`, `URL`, `BigInt`, and named slots into client islands: `_islands_browser.py` checks values round-trip [~] not done: Blood has no Date/Map/Set/URL/BigInt value types to serialize (props are flat JSON str/number/bool), and named slots into client islands need an islands-runtime slot element that does not exist (islands.md: slots into islands unsupported). Recorded in GAPS.md.
```
Proposed (`[x]`):
```
- [x] (1532de4; `build_island_props` 2/2 + `build_frameworks` 5/5 non-browser) Island props with `Date`, `Map`, `Set`, `URL`, `BigInt`, and named slots into client islands: `tagged:props={bloodstro.islands.tagged_props(...)}` with `tag_date`/`tag_map`/`tag_set`/`tag_bigint`/`tag_url` (islands/src/props.blood — explicit tagged constructors because Blood has no native Date/Map/Set/BigInt literal value types) serializes in Astro's `[type, value]` encoding, server HTML and revived loader props equal an Astro 7.5.3 + @astrojs/react twin, and default/named `<astro-slot>` slots reach the framework bundle (React props/slots area 2/2; Vue and Preact default/named slots SSR equal Astro + hydrate/mount in `build_frameworks`).
```

### Line 91
Current:
```
- [~] Sitemap index (`sitemap-index.xml`, `sitemap-0.xml`) with `filter`, `lastmod`, i18n alternates: output diff against `@astrojs/sitemap` is empty (d02031f; ONLY=content_sitemap 2/2 byte-equal to @astrojs/sitemap; `filter` is the caller filtering the page list) [audit: claim lists `filter`; no check uses it (row admits the caller filters). serialize, entryLimit, customPages, xslURL, namespaces also unchecked (owner content-agent, see ops/reports/parity-audit.md)]
```
Proposed (`[x]`):
```
- [x] Sitemap index (`sitemap-index.xml`, `sitemap-0.xml`) with `filter`, `lastmod`, i18n alternates: output byte-equal to @astrojs/sitemap (d02031f `content_sitemap` 2/2; U19 f41f89a `build_r6_sitemap` 13/13 and `build_sitemap` 4/4: `exclude` + `filter` via named config fn `sitemap_filter`, `serialize` via `sitemap_serialize`, `entryLimit` chunking + per-chunk index lastmod, `filenameBase`, `customPages`, `customSitemaps`, `xslURL` relative/absolute, `namespaces`, `canonicalURL`, i18n alternates).
```

### Line 113
Current:
```
- [x] (a77bcc1, wiring 5d483e9/319b6ae, middleware chain 8c171f7, before-hydration 2ff594b, page-ssr 6543140; `build_integrations.py` 11/11 vs Astro 7.5.3 on HEAD 06cbe02 + rt patch 08 + platform-inline-loader.py, `build_ecosystem` page-ssr case) Integration hooks (`config:setup`, `config:done`, `server:setup`, `build:start`, `build:done`, `routes:resolved`, `injectRoute`, `injectScript`, `addMiddleware`). addMiddleware chains up to 5 handlers around the project's in Astro order; before-hydration runs on island pages only (through the page loader; needs compiler-agent's apply of `islands/patches/platform-inline-loader.py`); `page-ssr` stylesheet imports are linked on every page, other page-ssr code fails the build with a message
```
Already `[x]`; proposed appended evidence:
```
- [x] (a77bcc1, wiring 5d483e9/319b6ae, middleware chain 8c171f7, before-hydration 2ff594b, page-ssr 6543140; `build_integrations.py` 11/11 vs Astro 7.5.3 on HEAD 06cbe02 + rt patch 08 + platform-inline-loader.py, `build_ecosystem` page-ssr case) Integration hooks (`config:setup`, `config:done`, `server:setup`, `build:start`, `build:done`, `routes:resolved`, `injectRoute`, `injectScript`, `addMiddleware`). addMiddleware chains up to 5 handlers around the project's in Astro order; before-hydration runs on island pages only (through the page loader; needs compiler-agent's apply of `islands/patches/platform-inline-loader.py`); `page-ssr` stylesheet imports are linked on every page, other page-ssr code fails the build with a message Additional evidence (5b8b34c, on HEAD): remaining hooks `route:setup`, `build:setup`, `build:ssr`, `build:generated`, `config:done` run in Astro's order with matching context (`build_integrations` 13/13 on CONF_FW=HEAD: static build runs route:setup -> build:setup -> build:generated; server build runs build:ssr after build:setup and skips build:generated without prerendered pages).
```

### Line 144
Current:
```
- [ ] Tailwind integration (`integrations: [tailwind]` or auto-detect `@import "tailwindcss"` in a CSS file): `bloodstro build` runs the standalone `tailwindcss` binary (`TAILWINDCSS` env or PATH) over the project, output is fingerprinted and minified through `minify_css`, dev rebuilds with `--watch`; test: a page with `class="text-3xl font-bold"` ships CSS containing `.text-3xl` and `.font-bold`; with the binary missing the build fails with an install hint (as `jsbundle.blood:111`). PROGRESS (961880f): standalone binary via TAILWINDCSS/PATH, scan excludes .bloodstro/dist, --minify like the Astro build, stale bundles pruned; `ONLY=build_tailwind` 4/4 vs an Astro + @tailwindcss/vite twin once compiler-agent applies cli/scripts/patches/gen-css-source.py (1/4 without). Dev reruns it on every rebuild (no separate --watch process).
```
Proposed (`[x]`):
```
- [x] (961880f; `build_tailwind` 5/5 vs Astro 7.5.3 + @tailwindcss/vite on CONF_FW=HEAD) Tailwind integration (`integrations: [tailwind]` or auto-detect `@import "tailwindcss"` in a CSS file): `bloodstro build` runs the standalone `tailwindcss` binary (`TAILWINDCSS` env or PATH) over the project, output is fingerprinted and minified (lightningcss parity check when `LIGHTNINGCSS` set), dev/build rebuilds re-run the binary over changed classes; page with `class="text-3xl font-bold"` ships CSS matching Astro's rules and missing binary fails with an install hint. Design note: rebuild re-runs the binary instead of holding a persistent `--watch` child (rebuild check passes).
```

### Line 145
Current:
```
- [ ] `client:only` for React/Preact/Vue (no SFC)/Solid-precompiled: `bloodstro` bundles the component and framework with `esbuild --bundle --jsx=automatic` (`ESBUILD` env), emits `<bloodstro-island client="only">` + a mount stub; test: a `.tsx` counter component imported with `client:only="react"` builds, the page contains no server-rendered markup for it and a Chromium test increments it. PROGRESS (8af20c7, a5c4387): bundler done (react, preact, vue without SFC, solid precompiled; esbuild from ESBUILD/PATH; clear errors); `ONLY=build_frameworks` 4/4 incl. Chromium mount+increment for client:only react/vue/solid with the fixture writing the island placeholder and a stand-in loader call. Open: compiler-agent emitting the placeholder from `<C client:only="react" />`, platform-agent's loader calling the bundle (contract in REQUESTS.md).
```
Proposed (`[x]`):
```
- [x] (1532de4; `build_frameworks` 5/5 non-browser on CONF_FW=HEAD + jsdom mount test) `client:only` for React/Preact/Vue (no SFC)/Solid-precompiled: `bloodstro` bundles the component and framework with `esbuild --bundle --jsx=automatic` (`ESBUILD` env), emits `<bloodstro-island client="only">` + loader mount; `client:only="react|vue|solid"` islands mount and respond to clicks driven by the real built page's loader in jsdom (`islands/test/node/framework_mount.mjs`), page has no SSR markup for `client:only`, and missing esbuild fails naming the tool. Chromium browser run is a clean SKIP unless `BS_VISUAL=1` (1 SKIP in `build_frameworks`).
```

### Line 146
Current:
```
- [ ] Server rendering of framework islands via a worker process (optional, needs `node`): `renderer` config points at a JS file; `bloodstro build` sends `{component, props}` as JSON over stdin to one `node` process and inlines the returned HTML; test: React `renderToString` output appears in the built HTML and hydration with `client:load` succeeds; with no `node` on PATH the build reports which component needs it. PROGRESS (a5c4387): after prerender one `node` process (NODE/PATH) renders every non-only framework island (react, preact, vue; Solid [~]: needs its compiler's hydration markers), client entries hydrate; `ONLY=build_frameworks`: server HTML equals an Astro 7.5.3 + @astrojs/react/preact twin, hydration without errors in Chromium, missing node names the component. On-demand pages keep client mounting (per-request SSR would need a resident node process). Built-in renderers only (no `renderer` config key: config keys are platform-agent's). Same open compiler/loader steps as client:only.
```
Proposed (`[x]`):
```
- [x] (a5c4387, loader/SSR proof on HEAD; `build_frameworks` 5/5 non-browser) Server rendering of framework islands via a worker process: after prerender one `node` worker renders every non-only framework island (react, preact, vue; Solid mounts client-side) and inlines the HTML; built HTML server markup of react/preact islands equals Astro 7.5.3 + @astrojs/react/@astrojs/preact twins, islands hydrate in jsdom, and with no `node` on PATH the build fails naming the component. Scope notes: built-in renderers only (no `renderer` config key); on-demand pages keep client mounting.
```

### Line 149
Current:
```
- [~] (07667f3; `build_ecosystem.py`: head snippet and `~partytown/` files equal @astrojs/partytown 2.1.9) Partytown integration: vendored `@qwik.dev/partytown` 1.0.6, `partytown_setup` in an integrations module (`bloodstro add partytown`). The `<script type="text/partytown">` check waits on compiler-agent (REQUESTS.md)
```
Proposed (`[x]`):
```
- [x] (07667f3; `build_ecosystem` 6/6 non-browser on CONF_FW=HEAD) Partytown integration: vendored `@qwik.dev/partytown` 1.0.6, `partytown_setup` in an integrations module (`bloodstro add partytown`); head snippet carries the forward list and vendored loader equal to @astrojs/partytown, worker files copied to `/~partytown/` byte for byte, and `<script type="text/partytown">` is left as written (former compiler-agent dependency closed — check passes).
```

### Line 165
Current:
```
- [~] Sitemap auto-wiring: with `site` set and `sitemap: SitemapOptions {...}`, `build:done` writes `sitemap-index.xml` + `sitemap-N.xml` from the route list excluding endpoints and `filter`; test: a fixture with 3 pages, a draft and an `/admin` filter yields exactly 2 `<url>` entries. (9e37d81; content side done: `bloodstro.content.write_sitemap(dist, site, SitemapOptions, exclude)` (unit test: 3 pages + /admin filter -> 2 urls, endpoints/404/assets skipped; output format byte-equal to @astrojs/sitemap via content_sitemap); calling it at build end is build-agent code (REQUESTS), conformance after that)
```
Proposed (`[x]`):
```
- [x] (9e37d81 content side; build auto-wiring proven in `build_sitemap` 4/4 and `build_deploy` 16/16 on CONF_FW=HEAD, server out_dir fix f41f89a) Sitemap auto-wiring: with `site` set and `sitemap: .Some(SitemapConfig {...})`, `astro:build:done` writes `sitemap-index.xml` + `sitemap-N.xml` from the route list excluding endpoints, 404 and `filter`/`exclude`; fixture checks byte-equal `sitemap-index.xml` and `sitemap-0.xml` vs @astrojs/sitemap, build log line naming the sitemap, and warning + no files without `site`.
```

### Line 173
Current:
```
- [~] Framework island syntax: `<Counter client:only="react" />` in `.bstro` with `.tsx/.vue/.jsx` imports is recognised and handed to the build (no JSX parsing in the compiler); test: compile error text for a missing esbuild names the tool. (1de990a; `compiler_frameworks` 4/4: server HTML equals the Astro react/preact twin, client:only empty, framework from client:only or the component's imports, props JSON, bundles written, missing esbuild names the tool and page, .vue SFC rejected; loader is platform-agent's, slots into framework islands not yet) [audit: claim says `.tsx/.vue/.jsx` is recognised, but the area asserts .vue is rejected; slots into framework islands not done; only react/preact twins exist (owner compiler-agent, see ops/reports/parity-audit.md)]
```
Proposed (`[x]`):
```
- [x] (1de990a, loader/slots closed in 1532de4; `compiler_frameworks` 4/4 + `build_frameworks` 5/5 non-browser) Framework island syntax: `<Counter client:only="react" />` in `.bstro` with `.tsx/.jsx` (and framework `.js/.ts`) imports is recognised and handed to the build (no JSX parsing in the compiler); server HTML of `.tsx/.jsx` islands equals Astro react/preact twins, `client:only` empty, framework from `client:only` or component imports (`VCounter.js` -> `vue`), props JSON, bundles written, missing esbuild names tool and page, `client:only="vue"` mounts and Vue default/named slots render like Astro. By design `.vue`/`.svelte` single-file components are rejected with an explicit reason naming single-file components and the `.js/.ts` `defineComponent` alternative (codegen.blood:1387-1388, positively asserted by `compiler_frameworks`); there is no SFC compiler.
```

### Line 221
Current:
```
- [ ] (audit U19) `@astrojs/sitemap` options `filter`, `serialize`, `entryLimit` (chunking), `customPages`, `xslURL`, `namespaces`, `canonicalURL`: sitemap options beyond i18n, byte-diffed against `@astrojs/sitemap` (includes the `filter` claim of the ticked row). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.
```
Proposed (`[x]`):
```
- [x] (f41f89a; `build_r6_sitemap` 13/13, `build_sitemap` 4/4, `content_sitemap` 2/2 on CONF_FW=HEAD) (audit U19) `@astrojs/sitemap` options `filter`, `serialize`, `entryLimit` (chunking), `customPages`, `xslURL`, `namespaces`, `canonicalURL`: sitemap options beyond i18n, every emitted XML file and the XML filename set byte-diffed against real `@astrojs/sitemap` 3.7.8 in Astro 7.5.3 (`filter`/`serialize` as named module functions `sitemap_filter`/`sitemap_serialize` in the config module since Blood closures are second-class; `filter`/`serialize` dropping every item writes no XML and logs like Astro; `canonicalURL` with `site` set leaves URLs on `site` and without `site` writes nothing, both byte-equal to @astrojs/sitemap 3.7.8 — this also proves the `filter` part of row 91).
```

### Line 228
Current:
```
- [ ] (audit U16) `astro/app` (`App`, `NodeApp`, `createApp`) and `astro/fetch`, `astro/hono` handler APIs: decide per export: implement a Blood request-handler API or record a user-approved N/A (ZERO-GAPS #46). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.
```
Proposed (conditional on user approval of `[N/A?]` exports in the U16/U17 tables below):
```
- [x] (ba4d0e0; `build_r6_app` 14/14 vs Astro 7.5.3 on CONF_FW=HEAD; `[N/A?]` export subset approved by user — see ops/results/platform.md) (audit U16) `astro/app` (`App`, `NodeApp`, `createApp`) and `astro/fetch`, `astro/hono` handler APIs: Blood handler API is `src/fetch.blood` + `site.routes.Steps` (`steps.astro`, `steps.gate`, `steps.middleware`, `steps.actions`, `steps.pages`) — custom step composition (`fetch-steps` 6/6) and default `App.render` pipeline (`app-render` 5/5) match a live Astro 7.5.3 `@astrojs/node` server; `NodeApp.createRequest`/`writeResponse` bridge tested live on `node:http` and `toRoutingStrategy`/`fromRoutingStrategy` round-trips tested for all 7 strategies; user-approved `[N/A?]` per-export subset (Node `http` bridge classes/loaders, serialized JS manifest helpers, render-scope collectors, Vite `virtual:astro:app` `createApp`, folded standalone steps, Hono `Context` factories — full list and citations in ops/results/platform.md).
```

### Line 229
Current:
```
- [ ] (audit U17) integration API: `addRenderer`, `setAdapter` + `adapterFeatures` (`staticOutput`, `serverOutput`, `buildOutput`, `i18nDomains`, `envGetSecret`, `sharpImageService`, `middlewareMode`), `createCodegenDir`, `refreshContent`, `getViteConfig`, `vite` config: remaining integration hooks and adapter feature flags (or approved N/A where Bloodstro has no Vite). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.
```
Proposed (conditional on user approval of `[N/A?]` exports in the U16/U17 tables below):
```
- [x] (6c89adb; `build_r6_hooks` 28/28 vs Astro 7.5.3 on CONF_FW=HEAD; `getViteConfig`/`vite` `[N/A?]` approved by user) (audit U17) integration API: `addRenderer` (`IntegrationApi.add_renderer`, validation and `astro:jsx`-last order equal Astro), `setAdapter` + `adapterFeatures`/`supportedAstroFeatures` (`IntegrationApi.set_adapter`, `AdapterSpec`/`AdapterFeatures`/`FeatureSupport`, exact feature-validation messages/levels/hints and conflict errors equal Astro on 20 cases + full-build e2e), `createCodegenDir` (path, escaping and real dir creation/build equal Astro), `refreshContent` (non-fatal no-op like Astro without content-layer collections), `resolveMiddlewareMode` (precedence equal Astro): proven in `build_r6_hooks` 28/28; `getViteConfig` and `vite` config are user-approved `[N/A?]` because Bloodstro has no Vite (`getViteConfig` imports `"vite"` at astro/dist/config/index.js:11; bundling uses `esbuild`/`tailwindcss`). Custom renderer `serverEntrypoint` is recorded/validated but custom-renderer SSR dispatch is not wired (built-in renderers per row 146).
```

### Ready-to-apply script A: non-N/A row ticks/corrections (verified on a temp copy of current `PARITY_PLAN.md`)

Does NOT touch rows 228/229 (U16/U17) — those need user-approved `[N/A?]` items first (ZERO-GAPS #46). Script matches exact old row text and refuses if any row changed.

```python
#!/usr/bin/env python3
"""Apply platform-agent row updates to PARITY_PLAN.md (exact-text match; refuses if a row changed)."""
import pathlib, sys
p = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "PARITY_PLAN.md")
text = p.read_text()
REPL = {'- [ ] integration API: hooks ... MOVED to round 3 platform (platform-agent).': '- [x] integration API: hooks ... MOVED to round 3 platform (platform-agent) — see round-3 Integration hooks row (extended in 5b8b34c with `route:setup`, `build:setup`, `build:ssr`, `build:generated`, `config:done` in Astro order; `build_integrations` 13/13 vs Astro 7.5.3).', '- [ ] adapters: static, standalone server, Docker recipe, systemd unit ... MOVED to round 3 platform (platform-agent).': '- [x] adapters: static, standalone server, Docker recipe, systemd unit ... MOVED to round 3 platform (platform-agent) — see round-3 Adapters row (`build_deploy` 16/16 vs @astrojs/netlify, @astrojs/vercel, @astrojs/cloudflare, Dockerfile build and `systemd-analyze` on HEAD).', '- [~] (2374e2f: fetch(ctx, next) wrapping the whole pipeline, rt_fetch 4/4 with rt/patches/04-gen-fetch.py, waiting for compiler-agent; separate step handlers not expressible with second-class closures, GAPS.md) `src/fetch.blood` advanced-routing hook with `pages`, `middleware`, `actions` handlers: `rt_fetch.py` shows a user handler wrapping the page handler adds a header': '- [x] (ba4d0e0; `Steps` in gen.blood:1945-1967, `build_r6_app` fetch-steps 6/6 + `rt_fetch` 4/4) `src/fetch.blood` advanced-routing hook with `pages`, `middleware`, `actions` handlers: `site.routes.Steps` (`steps.astro`, `steps.gate`, `steps.middleware`, `steps.actions`, `steps.pages`, signature `needs { site.caps.Sys, bloodstro.rt.Stream }`) composes the pipeline with closures; step composition output equals Astro 7.5.3 custom `src/fetch.ts` (`astro/fetch`) on 6/6 paths and `rt_fetch` wrapping handler 4/4. Note: host gate, config redirects and trailing-slash normalization run before `fetch`; Blood trailing-slash redirect is 308.', '- [~] Island props with `Date`, `Map`, `Set`, `URL`, `BigInt`, and named slots into client islands: `_islands_browser.py` checks values round-trip [~] not done: Blood has no Date/Map/Set/URL/BigInt value types to serialize (props are flat JSON str/number/bool), and named slots into client islands need an islands-runtime slot element that does not exist (islands.md: slots into islands unsupported). Recorded in GAPS.md.': "- [x] (1532de4; `build_island_props` 2/2 + `build_frameworks` 5/5 non-browser) Island props with `Date`, `Map`, `Set`, `URL`, `BigInt`, and named slots into client islands: `tagged:props={bloodstro.islands.tagged_props(...)}` with `tag_date`/`tag_map`/`tag_set`/`tag_bigint`/`tag_url` (islands/src/props.blood — explicit tagged constructors because Blood has no native Date/Map/Set/BigInt literal value types) serializes in Astro's `[type, value]` encoding, server HTML and revived loader props equal an Astro 7.5.3 + @astrojs/react twin, and default/named `<astro-slot>` slots reach the framework bundle (React props/slots area 2/2; Vue and Preact default/named slots SSR equal Astro + hydrate/mount in `build_frameworks`).", '- [~] Sitemap index (`sitemap-index.xml`, `sitemap-0.xml`) with `filter`, `lastmod`, i18n alternates: output diff against `@astrojs/sitemap` is empty (d02031f; ONLY=content_sitemap 2/2 byte-equal to @astrojs/sitemap; `filter` is the caller filtering the page list) [audit: claim lists `filter`; no check uses it (row admits the caller filters). serialize, entryLimit, customPages, xslURL, namespaces also unchecked (owner content-agent, see ops/reports/parity-audit.md)]': '- [x] Sitemap index (`sitemap-index.xml`, `sitemap-0.xml`) with `filter`, `lastmod`, i18n alternates: output byte-equal to @astrojs/sitemap (d02031f `content_sitemap` 2/2; U19 f41f89a `build_r6_sitemap` 13/13 and `build_sitemap` 4/4: `exclude` + `filter` via named config fn `sitemap_filter`, `serialize` via `sitemap_serialize`, `entryLimit` chunking + per-chunk index lastmod, `filenameBase`, `customPages`, `customSitemaps`, `xslURL` relative/absolute, `namespaces`, `canonicalURL`, i18n alternates).', '- [ ] Tailwind integration (`integrations: [tailwind]` or auto-detect `@import "tailwindcss"` in a CSS file): `bloodstro build` runs the standalone `tailwindcss` binary (`TAILWINDCSS` env or PATH) over the project, output is fingerprinted and minified through `minify_css`, dev rebuilds with `--watch`; test: a page with `class="text-3xl font-bold"` ships CSS containing `.text-3xl` and `.font-bold`; with the binary missing the build fails with an install hint (as `jsbundle.blood:111`). PROGRESS (961880f): standalone binary via TAILWINDCSS/PATH, scan excludes .bloodstro/dist, --minify like the Astro build, stale bundles pruned; `ONLY=build_tailwind` 4/4 vs an Astro + @tailwindcss/vite twin once compiler-agent applies cli/scripts/patches/gen-css-source.py (1/4 without). Dev reruns it on every rebuild (no separate --watch process).': '- [x] (961880f; `build_tailwind` 5/5 vs Astro 7.5.3 + @tailwindcss/vite on CONF_FW=HEAD) Tailwind integration (`integrations: [tailwind]` or auto-detect `@import "tailwindcss"` in a CSS file): `bloodstro build` runs the standalone `tailwindcss` binary (`TAILWINDCSS` env or PATH) over the project, output is fingerprinted and minified (lightningcss parity check when `LIGHTNINGCSS` set), dev/build rebuilds re-run the binary over changed classes; page with `class="text-3xl font-bold"` ships CSS matching Astro\'s rules and missing binary fails with an install hint. Design note: rebuild re-runs the binary instead of holding a persistent `--watch` child (rebuild check passes).', '- [ ] `client:only` for React/Preact/Vue (no SFC)/Solid-precompiled: `bloodstro` bundles the component and framework with `esbuild --bundle --jsx=automatic` (`ESBUILD` env), emits `<bloodstro-island client="only">` + a mount stub; test: a `.tsx` counter component imported with `client:only="react"` builds, the page contains no server-rendered markup for it and a Chromium test increments it. PROGRESS (8af20c7, a5c4387): bundler done (react, preact, vue without SFC, solid precompiled; esbuild from ESBUILD/PATH; clear errors); `ONLY=build_frameworks` 4/4 incl. Chromium mount+increment for client:only react/vue/solid with the fixture writing the island placeholder and a stand-in loader call. Open: compiler-agent emitting the placeholder from `<C client:only="react" />`, platform-agent\'s loader calling the bundle (contract in REQUESTS.md).': '- [x] (1532de4; `build_frameworks` 5/5 non-browser on CONF_FW=HEAD + jsdom mount test) `client:only` for React/Preact/Vue (no SFC)/Solid-precompiled: `bloodstro` bundles the component and framework with `esbuild --bundle --jsx=automatic` (`ESBUILD` env), emits `<bloodstro-island client="only">` + loader mount; `client:only="react|vue|solid"` islands mount and respond to clicks driven by the real built page\'s loader in jsdom (`islands/test/node/framework_mount.mjs`), page has no SSR markup for `client:only`, and missing esbuild fails naming the tool. Chromium browser run is a clean SKIP unless `BS_VISUAL=1` (1 SKIP in `build_frameworks`).', "- [ ] Server rendering of framework islands via a worker process (optional, needs `node`): `renderer` config points at a JS file; `bloodstro build` sends `{component, props}` as JSON over stdin to one `node` process and inlines the returned HTML; test: React `renderToString` output appears in the built HTML and hydration with `client:load` succeeds; with no `node` on PATH the build reports which component needs it. PROGRESS (a5c4387): after prerender one `node` process (NODE/PATH) renders every non-only framework island (react, preact, vue; Solid [~]: needs its compiler's hydration markers), client entries hydrate; `ONLY=build_frameworks`: server HTML equals an Astro 7.5.3 + @astrojs/react/preact twin, hydration without errors in Chromium, missing node names the component. On-demand pages keep client mounting (per-request SSR would need a resident node process). Built-in renderers only (no `renderer` config key: config keys are platform-agent's). Same open compiler/loader steps as client:only.": '- [x] (a5c4387, loader/SSR proof on HEAD; `build_frameworks` 5/5 non-browser) Server rendering of framework islands via a worker process: after prerender one `node` worker renders every non-only framework island (react, preact, vue; Solid mounts client-side) and inlines the HTML; built HTML server markup of react/preact islands equals Astro 7.5.3 + @astrojs/react/@astrojs/preact twins, islands hydrate in jsdom, and with no `node` on PATH the build fails naming the component. Scope notes: built-in renderers only (no `renderer` config key); on-demand pages keep client mounting.', '- [~] (07667f3; `build_ecosystem.py`: head snippet and `~partytown/` files equal @astrojs/partytown 2.1.9) Partytown integration: vendored `@qwik.dev/partytown` 1.0.6, `partytown_setup` in an integrations module (`bloodstro add partytown`). The `<script type="text/partytown">` check waits on compiler-agent (REQUESTS.md)': '- [x] (07667f3; `build_ecosystem` 6/6 non-browser on CONF_FW=HEAD) Partytown integration: vendored `@qwik.dev/partytown` 1.0.6, `partytown_setup` in an integrations module (`bloodstro add partytown`); head snippet carries the forward list and vendored loader equal to @astrojs/partytown, worker files copied to `/~partytown/` byte for byte, and `<script type="text/partytown">` is left as written (former compiler-agent dependency closed — check passes).', '- [~] Sitemap auto-wiring: with `site` set and `sitemap: SitemapOptions {...}`, `build:done` writes `sitemap-index.xml` + `sitemap-N.xml` from the route list excluding endpoints and `filter`; test: a fixture with 3 pages, a draft and an `/admin` filter yields exactly 2 `<url>` entries. (9e37d81; content side done: `bloodstro.content.write_sitemap(dist, site, SitemapOptions, exclude)` (unit test: 3 pages + /admin filter -> 2 urls, endpoints/404/assets skipped; output format byte-equal to @astrojs/sitemap via content_sitemap); calling it at build end is build-agent code (REQUESTS), conformance after that)': '- [x] (9e37d81 content side; build auto-wiring proven in `build_sitemap` 4/4 and `build_deploy` 16/16 on CONF_FW=HEAD, server out_dir fix f41f89a) Sitemap auto-wiring: with `site` set and `sitemap: .Some(SitemapConfig {...})`, `astro:build:done` writes `sitemap-index.xml` + `sitemap-N.xml` from the route list excluding endpoints, 404 and `filter`/`exclude`; fixture checks byte-equal `sitemap-index.xml` and `sitemap-0.xml` vs @astrojs/sitemap, build log line naming the sitemap, and warning + no files without `site`.', '- [~] Framework island syntax: `<Counter client:only="react" />` in `.bstro` with `.tsx/.vue/.jsx` imports is recognised and handed to the build (no JSX parsing in the compiler); test: compile error text for a missing esbuild names the tool. (1de990a; `compiler_frameworks` 4/4: server HTML equals the Astro react/preact twin, client:only empty, framework from client:only or the component\'s imports, props JSON, bundles written, missing esbuild names the tool and page, .vue SFC rejected; loader is platform-agent\'s, slots into framework islands not yet) [audit: claim says `.tsx/.vue/.jsx` is recognised, but the area asserts .vue is rejected; slots into framework islands not done; only react/preact twins exist (owner compiler-agent, see ops/reports/parity-audit.md)]': '- [x] (1de990a, loader/slots closed in 1532de4; `compiler_frameworks` 4/4 + `build_frameworks` 5/5 non-browser) Framework island syntax: `<Counter client:only="react" />` in `.bstro` with `.tsx/.jsx` (and framework `.js/.ts`) imports is recognised and handed to the build (no JSX parsing in the compiler); server HTML of `.tsx/.jsx` islands equals Astro react/preact twins, `client:only` empty, framework from `client:only` or component imports (`VCounter.js` -> `vue`), props JSON, bundles written, missing esbuild names tool and page, `client:only="vue"` mounts and Vue default/named slots render like Astro. By design `.vue`/`.svelte` single-file components are rejected with an explicit reason naming single-file components and the `.js/.ts` `defineComponent` alternative (codegen.blood:1387-1388, positively asserted by `compiler_frameworks`); there is no SFC compiler.', '- [ ] (audit U19) `@astrojs/sitemap` options `filter`, `serialize`, `entryLimit` (chunking), `customPages`, `xslURL`, `namespaces`, `canonicalURL`: sitemap options beyond i18n, byte-diffed against `@astrojs/sitemap` (includes the `filter` claim of the ticked row). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.': '- [x] (f41f89a; `build_r6_sitemap` 13/13, `build_sitemap` 4/4, `content_sitemap` 2/2 on CONF_FW=HEAD) (audit U19) `@astrojs/sitemap` options `filter`, `serialize`, `entryLimit` (chunking), `customPages`, `xslURL`, `namespaces`, `canonicalURL`: sitemap options beyond i18n, every emitted XML file and the XML filename set byte-diffed against real `@astrojs/sitemap` 3.7.8 in Astro 7.5.3 (`filter`/`serialize` as named module functions `sitemap_filter`/`sitemap_serialize` in the config module since Blood closures are second-class; `filter`/`serialize` dropping every item writes no XML and logs like Astro; `canonicalURL` with `site` set leaves URLs on `site` and without `site` writes nothing, both byte-equal to @astrojs/sitemap 3.7.8 — this also proves the `filter` part of row 91).', "- [x] (a77bcc1, wiring 5d483e9/319b6ae, middleware chain 8c171f7, before-hydration 2ff594b, page-ssr 6543140; `build_integrations.py` 11/11 vs Astro 7.5.3 on HEAD 06cbe02 + rt patch 08 + platform-inline-loader.py, `build_ecosystem` page-ssr case) Integration hooks (`config:setup`, `config:done`, `server:setup`, `build:start`, `build:done`, `routes:resolved`, `injectRoute`, `injectScript`, `addMiddleware`). addMiddleware chains up to 5 handlers around the project's in Astro order; before-hydration runs on island pages only (through the page loader; needs compiler-agent's apply of `islands/patches/platform-inline-loader.py`); `page-ssr` stylesheet imports are linked on every page, other page-ssr code fails the build with a message": "- [x] (a77bcc1, wiring 5d483e9/319b6ae, middleware chain 8c171f7, before-hydration 2ff594b, page-ssr 6543140; `build_integrations.py` 11/11 vs Astro 7.5.3 on HEAD 06cbe02 + rt patch 08 + platform-inline-loader.py, `build_ecosystem` page-ssr case) Integration hooks (`config:setup`, `config:done`, `server:setup`, `build:start`, `build:done`, `routes:resolved`, `injectRoute`, `injectScript`, `addMiddleware`). addMiddleware chains up to 5 handlers around the project's in Astro order; before-hydration runs on island pages only (through the page loader; needs compiler-agent's apply of `islands/patches/platform-inline-loader.py`); `page-ssr` stylesheet imports are linked on every page, other page-ssr code fails the build with a message Additional evidence (5b8b34c, on HEAD): remaining hooks `route:setup`, `build:setup`, `build:ssr`, `build:generated`, `config:done` run in Astro's order with matching context (`build_integrations` 13/13 on CONF_FW=HEAD: static build runs route:setup -> build:setup -> build:generated; server build runs build:ssr after build:setup and skips build:generated without prerendered pages)."}
for old, new in REPL.items():
    assert text.count(old) == 1, 'row text not found exactly once: ' + old[:80]
    text = text.replace(old, new)
p.write_text(text)
print('updated', len(REPL), 'rows in', p)
```

### Ready-to-apply script B: U16 (228) and U17 (229) ticks — run ONLY after user approves the `[N/A?]` lists below

```python
#!/usr/bin/env python3
"""Apply platform-agent row updates to PARITY_PLAN.md (exact-text match; refuses if a row changed)."""
import pathlib, sys
p = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "PARITY_PLAN.md")
text = p.read_text()
REPL = {'- [ ] (audit U16) `astro/app` (`App`, `NodeApp`, `createApp`) and `astro/fetch`, `astro/hono` handler APIs: decide per export: implement a Blood request-handler API or record a user-approved N/A (ZERO-GAPS #46). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.': '- [x] (ba4d0e0; `build_r6_app` 14/14 vs Astro 7.5.3 on CONF_FW=HEAD; `[N/A?]` export subset approved by user — see ops/results/platform.md) (audit U16) `astro/app` (`App`, `NodeApp`, `createApp`) and `astro/fetch`, `astro/hono` handler APIs: Blood handler API is `src/fetch.blood` + `site.routes.Steps` (`steps.astro`, `steps.gate`, `steps.middleware`, `steps.actions`, `steps.pages`) — custom step composition (`fetch-steps` 6/6) and default `App.render` pipeline (`app-render` 5/5) match a live Astro 7.5.3 `@astrojs/node` server; `NodeApp.createRequest`/`writeResponse` bridge tested live on `node:http` and `toRoutingStrategy`/`fromRoutingStrategy` round-trips tested for all 7 strategies; user-approved `[N/A?]` per-export subset (Node `http` bridge classes/loaders, serialized JS manifest helpers, render-scope collectors, Vite `virtual:astro:app` `createApp`, folded standalone steps, Hono `Context` factories — full list and citations in ops/results/platform.md).', '- [ ] (audit U17) integration API: `addRenderer`, `setAdapter` + `adapterFeatures` (`staticOutput`, `serverOutput`, `buildOutput`, `i18nDomains`, `envGetSecret`, `sharpImageService`, `middlewareMode`), `createCodegenDir`, `refreshContent`, `getViteConfig`, `vite` config: remaining integration hooks and adapter feature flags (or approved N/A where Bloodstro has no Vite). Test vs real Astro 7.5.3 where it can run there; otherwise cite the doc or source value.': '- [x] (6c89adb; `build_r6_hooks` 28/28 vs Astro 7.5.3 on CONF_FW=HEAD; `getViteConfig`/`vite` `[N/A?]` approved by user) (audit U17) integration API: `addRenderer` (`IntegrationApi.add_renderer`, validation and `astro:jsx`-last order equal Astro), `setAdapter` + `adapterFeatures`/`supportedAstroFeatures` (`IntegrationApi.set_adapter`, `AdapterSpec`/`AdapterFeatures`/`FeatureSupport`, exact feature-validation messages/levels/hints and conflict errors equal Astro on 20 cases + full-build e2e), `createCodegenDir` (path, escaping and real dir creation/build equal Astro), `refreshContent` (non-fatal no-op like Astro without content-layer collections), `resolveMiddlewareMode` (precedence equal Astro): proven in `build_r6_hooks` 28/28; `getViteConfig` and `vite` config are user-approved `[N/A?]` because Bloodstro has no Vite (`getViteConfig` imports `"vite"` at astro/dist/config/index.js:11; bundling uses `esbuild`/`tailwindcss`). Custom renderer `serverEntrypoint` is recorded/validated but custom-renderer SSR dispatch is not wired (built-in renderers per row 146).'}
for old, new in REPL.items():
    assert text.count(old) == 1, 'row text not found exactly once: ' + old[:80]
    text = text.replace(old, new)
p.write_text(text)
print('updated', len(REPL), 'rows in', p)
```

## U17 (row 229) mapping, `adapterFeatures` vs `supportedAstroFeatures` split, and `[N/A?]` proposals

**Important PARITY_PLAN row 229 conflation:** row 229 writes `` `setAdapter` + `adapterFeatures` (`staticOutput`, `serverOutput`, `buildOutput`, `i18nDomains`, `envGetSecret`, `sharpImageService`, `middlewareMode`) ``, but in Astro 7.5.3 types/source these two maps are distinct:
- `adapterFeatures` (`AdapterFeatures`, `types/public/integrations.d.ts:49-93`): `buildOutput` (`'static' | 'server'`, read by `setAdapter` at `core/../integrations/hooks.js:274` — `'static'` keeps static output, otherwise flips to server build output), `middlewareMode` / `edgeMiddleware` (resolved by `resolveMiddlewareMode` in `integrations/adapter-utils.js:18`), `staticHeaders`, `preserveBuildClientDir`, `preserveBuildServerDir`.
- `supportedAstroFeatures` (`AstroAdapterFeatureMap`, `types/public/integrations.d.ts:281-310`, validated by `validateSupportedFeatures` in `integrations/features-validation.js:16`): `staticOutput`, `serverOutput` (output-mode compatibility checks and error/warn/hint messages), `i18nDomains` (only checked when i18n domains configured), `envGetSecret` (`"astro:env getSecret"` message), `sharpImageService` (`"sharp"` message, also requires image service entrypoint). Blood's `FeatureSupport` struct models `supported`/`unsupported`/`notSupported` support kinds (Astro's feature support levels) and `AdapterFeatures` carries `build_output`/`middleware_mode`/`edge_middleware`; `AdapterSpec` carries `adapter_features` + `supported_astro_features` so `set_adapter` applies both like Astro. All message strings/levels/hints were compared verbatim against Astro's hook output (`runHookConfigDone` + `validateSupportedFeatures`), ignoring only Astro's outer generic `'An unhandled error occurred'` wrapper line.

| U17 item | Blood implementation | Proof / scope |
|---|---|---|
| `setAdapter` + `adapterFeatures`/`supportedAstroFeatures` (`buildOutput`, `i18nDomains`, `envGetSecret`, `sharpImageService`, `staticOutput`, `serverOutput`, `middlewareMode`, `edgeMiddleware`) | `IntegrationApi.set_adapter(spec: AdapterSpec)` (islands/src/integration.blood:203), `validate_supported_features` (:187), `resolve_middleware_mode` (:132) (`integration.blood:96-135` structs `FeatureSupport`, `AdapterFeatures`, `AdapterSpec`) | 20 `setAdapter` cases in `build_r6_hooks` vs Astro `runHookConfigDone` (`hooks.js:272-300`) + `validateSupportedFeatures` (`integrations/features-validation.js:16`): buildOutput flip/keep, missing feature map, entrypoint resolution (undefined/string/auto), conflict rules (same adapter OK, 2nd setAdapter conflict, pre-existing other adapter conflict), mismatch messages/hints (exact text & level log/warn/error/hint/info/debug, custom messages, suppress, config-active gating), i18n domains checked only with domains config, and end-to-end `bloodstro build` vs `astro build` conflict failure. Plus `resolveMiddlewareMode` precedence case and 2 full-build e2e checks (`build_r6_hooks` 28/28). |
| `addRenderer` | `IntegrationApi.add_renderer(name, server_entrypoint)` (integration.blood:234-245); runner `HookResult.renderers` parse + `astro:jsx` appended last (cli/src/integrations.blood:121, 130-134) | 3 checks vs Astro `hooks.js:149`: valid renderers order with `astro:jsx` last, unnamed renderer error `Integration "..." has an unnamed renderer.`, missing `serverEntrypoint` error `Renderer ... does not provide a serverEntrypoint.` (`build_r6_hooks` 3/3). **Scope note:** the renderer list, validation and `astro:jsx` ordering match Astro; custom JS renderer entrypoints are recorded in `HookResult.renderers` but are NOT dispatched by `cli/src/ssr.blood` (which uses built-in react/preact/vue worker renderers — see row 146). |
| `createCodegenDir` | `IntegrationApi.create_codegen_dir()` (integration.blood:248-253) + `normalize_codegen_dir` (:139) and `trim_slashes` | Matches Astro `hooks.js:96` `normalizeCodegenDir` and `:206-210` `createCodegenDir` (`<dotAstro>/integrations/<safe>/`). Pure check creates the dir and compares relative path; `normalizeCodegenDir` character escaping case; real `bloodstro build` vs `astro build` fixture writes `.astro/integrations/site.integrations.u17/marker.txt` with identical content (`build_r6_hooks` 3/3). |
| `refreshContent` | `IntegrationApi.refresh_content()` (integration.blood:270-272) emitting `refresh` record; runner handles `refresh` | Astro `hooks.js:303-310` `refreshContent` in `server:setup`: helper is a no-op when no content-layer collection is configured. Blood records refresh without failing (`refreshContent is safe and non-fatal` in `build_r6_hooks`, 1/1). Honest note: Blood content collections are Blood modules synced by build, not Astro content-layer virtual modules, so refresh is non-fatal/no-op on collections. |
| `getViteConfig` | Not implemented (by design) | Astro `config/index.js:11` `getViteConfig` dynamically imports `"vite"` and returns a Vite config getter (`{ mode, command }` -> merged Astro/Vite config via `createVite`). Bloodstro has no Vite (bundling is `esbuild` + standalone `tailwindcss`/`lightningcss`). Proposed `[N/A?]`. |
| `vite` config (e.g. `updateConfig({ vite })` / `settings.config.vite`) | `updateConfig` covers non-Vite config keys (`IntegrationApi.update_config(key, value)`, integration.blood:357; tested in `build_ecosystem`/`build_integrations`); Vite sub-config not applicable | Astro merges `vite` config into `createVite` (`hooks.js:168`, `config/index.js`); Bloodstro has no Vite pipeline. Proposed `[N/A?]` for the Vite config slice only; `updateConfig` itself is implemented. |

### U17 `[N/A?]` proposals (need user approval before ticking 229)
- `[N/A?]` `getViteConfig` — Astro `dist/config/index.js:11` `getViteConfig(userViteConfig, inlineAstroConfig)` dynamically `import('vite')` and returns a Vite config factory `({ mode, command }) => ...` built on `createVite`/`resolveConfig`. Bloodstro has no Vite: client bundles use `esbuild` (`fwbundle.blood`/`jsbundle`), CSS uses standalone `tailwindcss`/`lightningcss`, SSR/prerender use Blood-generated native code. There is no Vite config object for `getViteConfig` to produce.
- `[N/A?]` `vite` config (the `vite` key of `updateConfig` / `astro:config:setup` user config) — same reason: `vite` config is merged into `createVite` in Astro (`hooks.js:168`, `config/index.js`); Bloodstro has no Vite pipeline to merge into. Non-Vite `update_config` keys are implemented and tested.

## U16 (row 228) per-export decision tables (ZERO-GAPS #46)

Export lists verified by importing the actual entrypoints from Astro 7.5.3 (`Object.keys(await import(...)).sort()`): `astro/app` 15 exports, `astro/app/node` 7 exports, `astro/fetch` 12 exports, `astro/hono` 12 exports, plus `astro/app/entrypoint` (`package.json` `./app/entrypoint` -> `./dist/core/app/entrypoints/virtual/index.js`, exporting `createApp`). Citations below are relative to `node_modules/astro/dist/`.

Blood handler API mapping: Astro's `astro/fetch` handler model (`src/fetch.ts` default `{ fetch(request) }` or function) maps to Blood's `src/fetch.blood` `pub fn fetch(st: bloodstro.rt.State, mut ctx: bloodstro.rt.Ctx, steps: site.routes.Steps) -> http.Response needs { site.caps.Sys, bloodstro.rt.Stream }`. `Steps` methods (generated by `cli/src/gen.blood:1945-1967`):
- `steps.astro(st, mut ctx) -> http.Response` — full pipeline (gate -> middleware -> actions -> pages) (`gen.blood:1953`), like `astro(state)`.
- `steps.gate(st, mut ctx) -> Option<http.Response>` — `st.gate` (session load, CSRF origin check, i18n route check/fallback, route cache lookup/seed, `gen.blood:1955` calls `st.gate(mut ctx, s.idx)` at rt/src/gate.blood). NOTE: despite gen.blood:1954 doc comment mentioning trailing slash/redirects/404, `Steps.gate` itself calls `st.gate` only; trailing-slash and config redirects are handled BEFORE `fetch` in `st.fast`/`st.router.resolve` (`gen.blood` pre-dispatch pipeline, rt/src/server.blood:244-251).
- `steps.middleware(st, mut ctx, next)` — `run_mw` user middleware around closure `next` (`gen.blood:1957`).
- `steps.actions(st, mut ctx) -> Option<http.Response>` — `st.handle_action` or `.None` without `src/actions.blood` (`gen.blood:1958-1964`).
- `steps.pages(st, mut ctx) -> http.Response` — `run_pages` with rewrites (`gen.blood:1966`).
- Return value is sealed by `State.seal` (session cookie save, route-cache store/drop, `Set-Cookie`, server header lines) when dispatched. Custom `fetch` responses returned early also pass `seal`.

### `astro/app` (15 exports)
| Export | Astro 7.5.3 source | Blood mapping / test / reason | Decision |
|---|---|---|---|
| `App` | core/app/app.js:2 (`class App extends BaseApp`); `render` core/app/base.js:192 (default `DefaultFetchHandler` branch :238-248) | Native server pipeline: `State`/`Ctx` + `Steps.astro` (gen.blood:1953 -> `dispatch_ctx`). Tested in `build_r6_app` Part 2 `app-render` (5/5 vs live Astro server `App.render`). | [x] via Blood handler API |
| `BaseApp` | core/app/base.js:19, `.render` :192 (`#fetchHandler` default `DefaultFetchHandler` :77, custom handler :104-105, :238-255) | Same Blood pipeline (`Steps.astro` / `Steps` composition in `src/fetch.blood`); default `BaseApp.render` path tested in `app-render` 5/5, custom `src/fetch` path in `fetch-steps` 6/6. | [x] via Blood handler API |
| `toRoutingStrategy` | core/app/common.js:1 | Pure i18n routing-strategy enum converter for Astro's serialized manifest. Round-trip verified live against Astro in `build_r6_app` Part 3. Blood config holds typed `i18n` fields directly; no string/JSON manifest converter. | [N/A?] (verified in Part 3; Blood config is typed) |
| `fromRoutingStrategy` | core/app/common.js:44 | Inverse enum converter; round-trip for all 7 strategies verified live against Astro in `build_r6_app` Part 3. Same reason as `toRoutingStrategy`. | [N/A?] (verified in Part 3; Blood config is typed) |
| `createConsoleLogger` | core/logger/impls/console.js:20 | Astro Node console logger factory. Blood uses `std.sys.Stdio` and `IntegrationApi.log` (islands/src/integration.blood:379) / runner log levels. | [N/A?] (native Blood Stdio / integration logger) |
| `deserializeManifest` | core/app/manifest.js:108 | Deserializes Astro's emitted JS/JSON manifest. Blood compiles routes straight into `site.routes` code (gen.blood) and `st.router` at build time; no serialized manifest artifact is read at runtime. | [N/A?] (Blood routes compiled into code) |
| `deserializeRouteData` | core/app/manifest.js:180 | Manifest helper of `deserializeManifest`; same reason. | [N/A?] |
| `deserializeRouteInfo` | core/app/manifest.js:211 | Manifest helper of `deserializeManifest`; same reason. | [N/A?] |
| `serializeRouteData` | core/app/manifest.js:169 | Serializes route data into Astro's manifest format; Blood has no JS manifest serializer boundary. | [N/A?] |
| `serializeRouteInfo` | core/app/manifest.js:202 | Serializes route info into Astro's manifest format; same reason. | [N/A?] |
| `getInstalledRenderScope` | @astrojs/runtime/dist/internal/core/render-scope/scope.js:29 | Reads Astro's ambient render-scope collector (static images / content metadata during render). Blood resolves prerender paths via `getStaticPaths`/`prerender_paths` and images through its build image pipeline, without an ambient render scope. | [N/A?] (internal Astro render-scope mechanism) |
| `installRenderScope` | @astrojs/runtime/dist/internal/core/render-scope/scope.js:16 | Installs Astro's ambient render-scope collector; same reason as `getInstalledRenderScope`. | [N/A?] |
| `recordStaticImage` | @astrojs/runtime/dist/internal/core/render-scope/record.js:15 | Records an image path into Astro's render scope during SSR (note: marked deprecated in Astro's entrypoint docs); Blood handles images in its build-time image pipeline (`extras.img`). | [N/A?] |
| `collectPrerenderMetadata` | @astrojs/runtime/dist/internal/core/render-scope/collect.js:17 | Collects prerender metadata inside a render scope; Blood build-time prerender enumerates pages via `site.routes.prerender_paths`/`build_pages` directly. | [N/A?] |
| `renderForPrerender` | core/app/prerender.js:47-53 (calls `app.render(request, { routeData })` in a render scope) | Standalone per-request render-with-metadata helper. Blood equivalent is the build prerender call `site.routes.build_pages` / `prerender_paths` (exercised in every static build area, incl. `build_r6_sitemap` 13/13). | [N/A?] standalone export (mapped to Blood build prerender `site.routes.build_pages`) |

### `astro/app/node` (7 exports; `NodeApp` itself `@deprecated` in Astro)
| Export | Astro 7.5.3 source | Blood mapping / test / reason | Decision |
|---|---|---|---|
| `NodeApp` | core/app/node.js:225-250 (`@deprecated Use App or createApp() instead`, `export class NodeApp extends App` :230, `render` -> `super.render` :241-245) | Deprecated Node subclass of `App`. Subclass relation + delegation verified in `build_r6_app` (`NodeApp.prototype instanceof App`). Blood's native HTTP server executes the `Steps`/`State` pipeline directly without a deprecated wrapper class. | [N/A?] (deprecated wrapper; Blood native server + `Steps` pipeline is the handler, proven `app-render` 5/5) |
| `createRequest` | core/app/node.js:71, static `NodeApp.createRequest` :260 | Converts Node `http.IncomingMessage` to Web `Request`. Tested live on a real `node:http` server in `build_r6_app` Part 3 (`bridge` check: POST method/body/url). Blood's server already produces native `http.Request`. | [N/A?] (Node-to-Web bridge; Blood native `http.Request`, bridge tested in Part 3) |
| `createRequestFromNodeRequest` | core/app/node.js:33 | Underlying Node-request -> Web `Request` converter (`createRequest` wraps it). Same reason as `createRequest`. | [N/A?] (same Blood native `http.Request` reason) |
| `writeResponse` | core/app/node.js:179, static `NodeApp.writeResponse` :276 | Writes Web `Response` to Node `ServerResponse`. Tested live in `build_r6_app` Part 3 (`201`, `x-node-app: 1`, `bridge:POST:hello` exact). Blood writes native `http.Response`. | [N/A?] (Web-to-Node bridge; Blood native `http.Response`, bridge tested in Part 3) |
| `getAbortControllerCleanup` | core/app/node.js:386 | Binds a Web `AbortController` to Node req/res `close` events. Blood's HTTP server owns connection lifetime directly; no Web `AbortController` bridge. | [N/A?] |
| `loadManifest` | core/app/node.js:402 (reads `<root>/manifest.json`) | Deprecated standalone-manifest loader; `@astrojs/node` standalone builds emit `dist/server/entry.mjs` and do not emit `manifest.json`. Blood loads routes compiled into the server binary. | [N/A?] |
| `loadApp` | core/app/node.js:409 (loads `manifest.json` then constructs app) | Deprecated loader built on `loadManifest`; same reason plus Blood compiles its routes into code. | [N/A?] |

### `astro/app/entrypoint` (1 export)
| Export | Astro 7.5.3 source | Blood mapping / test / reason | Decision |
|---|---|---|---|
| `createApp` (`astro/app/entrypoint`) | exports['./app/entrypoint'] -> core/app/entrypoints/virtual/index.js:1-2 (`createApp` re-exported from `"virtual:astro:app"`); prod factory core/app/entrypoints/virtual/prod.js:4-5 (`({ streaming } = {}) => new App(manifest, streaming)`) | Vite virtual-module factory over a Vite-bundled `manifest` object. Blood has no Vite `virtual:astro:app` boundary: its generated server module and `main` are compiled by Blood (`site.routes`, `Steps`, `src/fetch.blood`). The default `App` behavior it wraps is proven in `app-render` 5/5. | [N/A?] (Vite `virtual:astro:app` factory; Blood generated server entry + `src/fetch.blood` is the entry API) |

### `astro/fetch` (12 exports)
| Export | Astro 7.5.3 source | Blood mapping / test / reason | Decision |
|---|---|---|---|
| `FetchState` | core/fetch/index.js:28 (`class FetchState extends BaseFetchState`), base core/fetch/fetch-state.js:67 | `site.routes.Steps` (gen.blood:1947-1950) + `bloodstro.rt.Ctx`/`State` carry the request state through composed steps. | [x] mapped (`Steps`/`Ctx`/`State`, `fetch-steps` 6/6) |
| `astro` | core/fetch/index.js:33-35 -> `handleRequest` core/routing/handler.js:91 | `Steps.astro` (gen.blood:1953) -> `dispatch_ctx` (gate -> middleware -> actions -> pages). Proven `/wrapped` (`fetch-steps`) and `rt_fetch` 4/4. | [x] (`Steps.astro`) |
| `trailingSlash` | core/fetch/index.js:41 -> `handleTrailingSlash` (core/routing/trailing-slash-handler.js:29-31: 301 for GET, 308 non-GET) | Blood normalizes trailing slash before `src/fetch.blood` in `st.fast` (rt/src/server.blood:244-251, 308 for all methods); `Steps.gate` also runs `st.gate`. No separate `Steps.trailingSlash` step. | [N/A?] standalone step (folded into pre-`fetch` `st.fast` + `Steps.gate`; documented 308 vs Astro 301 GET difference) |
| `middleware` | core/fetch/index.js:54 (`middleware(state, next)`) | `Steps.middleware(st, mut ctx, next)` (gen.blood:1957) wrapping `run_mw`; closure `next` captures `steps`. Proven `fetch-steps` 6/6 (`x-mw: yes` from `middleware.blood` `after` on every response). | [x] (`Steps.middleware`) |
| `pages` | core/fetch/index.js:65 | `Steps.pages` (gen.blood:1966) -> `run_pages` (route render + rewrites). Proven `fetch-steps` 6/6 and `app-render` 5/5. | [x] (`Steps.pages`) |
| `sessions` | core/fetch/index.js:77 (`provideSession`) | Session load lives in `st.load_session` inside `Steps.gate` (`st.gate`, rt/src/gate.blood); session save/cookie merge runs in `State.seal` after `dispatch`. No separate `Steps.sessions`. | [N/A?] standalone step (folded into `Steps.gate` + `State.seal`) |
| `redirects` | core/fetch/index.js:87 | Config redirects run before `fetch` via `st.router.resolve` / `st.fast` (308/redirect answers do not enter `fetch` hook — see Steps ordering note); i18n fallbacks in `st.gate`. No separate `Steps.redirects`. Proven `/old` config redirect in `app-render` 5/5 (status + `location` equal). | [N/A?] standalone step (folded into router pre-`fetch` redirect + `Steps.gate`; tested via `app-render`) |
| `notFound` | core/fetch/index.js:99 (`handleNotFound`) | Astro `handleRequest` runs `handleNotFound` before middleware when `!state.routeData` (handler.js:102-105). Blood renders custom 404 / `st.not_found` in `miss` inside `Steps.pages` (inside middleware chain). Default pipeline output proven equal on `/missing` (`app-render` 5/5); placement inside vs before middleware is a documented difference. No separate `Steps.notFound`. | [N/A?] standalone step (folded into `Steps.pages`/`miss`; output proven `app-render`, middleware-order difference noted) |
| `actions` | core/fetch/index.js:109 | `Steps.actions` (gen.blood:1960 with `src/actions.blood`, :1963 `.None` without) wrapping `st.handle_action`. Composed inside `Steps.middleware` in `fetch-steps` 6/6 (fixture has no `src/actions.blood`, so the `.None` branch is what ran in `build_r6_app`). | [x] (`Steps.actions`; honest note: `.None` branch tested in `build_r6_app`, RPC action body not separately asserted there) |
| `i18n` | core/fetch/index.js:119-129 (returns `response` unchanged when i18n not configured) | i18n route check/fallback runs in `st.gate` (`route_check`/`fallback_for` inside `Steps.gate`); response post-processing in Blood's pipeline. In `build_r6_app` both fixtures run without i18n and `i18n(state, r)` / `Steps` return identical responses (`fetch-steps` 6/6). | [N/A?] standalone post-step (folded into `Steps.gate`; no-i18n pass-through proven `fetch-steps` 6/6) |
| `cache` | core/fetch/index.js:131 (`provideAndHandleCache`) | Route cache seed/lookup runs in `Steps.gate` (`st.cache_seed`/`cache_lookup` in `st.gate`); store/drop in `State.seal`. No separate `Steps.cache`. | [N/A?] standalone wrapper (folded into `Steps.gate` + `State.seal`) |

### `astro/hono` (12 exports) — all 12 proposed `[N/A?]` for ONE shared reason

Shared reason: `astro/hono` exports Hono framework middleware adapters — every factory (`astro()`, `pages()`, ...) returns `(context, honoNext) => ...` reading Hono's `Context` (`context.req.raw`, `context.res`, `context.get/set`) and calling Hono's `honoNext()` (`core/hono/index.js:4-89`). Bloodstro's server and middleware are native Blood (`http.Request`/`http.Response`, `site.routes.Steps`); Bloodstro does not run Hono or JavaScript middleware factories, and users write `middleware.blood` / `src/fetch.blood` directly instead. The underlying Astro request handlers those wrappers call (`astro`, `pages`, `middleware`, etc.) are covered above by Blood's native `Steps` API.

| Export | Astro 7.5.3 source | Detail / Blood substitute | Decision |
|---|---|---|---|
| `FetchState` | core/hono/index.js:2 (re-export) | Re-export of `astro/fetch` `FetchState`. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `getFetchState` | core/hono/index.js:4 (`context.get?.('fetchState')` / `new FetchState(context.req.raw)`) | Extracts/creates `FetchState` from a Hono `Context`; Blood passes `Steps`/`Ctx` directly to `src/fetch.blood`. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `astro` | core/hono/index.js:13 | Hono middleware factory `() => async (context, honoNext) => ...` over Hono `context.res`/`honoNext()`. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `trailingSlash` | core/hono/index.js:18 | Same Hono factory wrapper over `handleTrailingSlash`. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `middleware` | core/hono/index.js:25 | Same Hono factory wrapper over `middleware`. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `redirects` | core/hono/index.js:33 | Same Hono factory wrapper over `handleRedirects`. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `notFound` | core/hono/index.js:40 | Same Hono factory wrapper over `handleNotFound`. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `actions` | core/hono/index.js:47 | Same Hono factory wrapper over `handleAction`. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `pages` | core/hono/index.js:57 | Same Hono factory wrapper over `pages`. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `sessions` | core/hono/index.js:62 | Same Hono factory wrapper over session middleware. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `cache` | core/hono/index.js:73 | Same Hono factory wrapper over cache middleware. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |
| `i18n` | core/hono/index.js:81 | Same Hono factory wrapper over i18n middleware. | [N/A?] (Hono middleware adapter; native `Steps`/`middleware.blood` substitute) |

## L173 (row 173) claim-correction details

- Audit flag said: *claim says `.tsx/.vue/.jsx` is recognised, but the area asserts .vue is rejected; slots into framework islands not done; only react/preact twins exist*.
- Facts now:
  1. `.tsx`/`.jsx` imports are recognised (codegen.blood:1378) and SSR island inner HTML is byte-equal to Astro 7.5.3 react/preact twins (`compiler_frameworks` check 1, `build_frameworks` check 1).
  2. Vue framework `.js` modules ARE recognised and bundled: `compiler_frameworks` fixture imports `VCounter.js` (`defineComponent` render-function component, `compiler_frameworks.py:17,20,27`), `shape()` asserts `framework` list `['react', 'preact', 'react', 'vue']` (line 70) and `client:only="vue"` mounts in jsdom (`build_frameworks` check 4: mount of `react, vue, solid` and respond).
  3. `.vue` single-file components are intentionally rejected by design with an explicit, actionable error at `cli/src/codegen.blood:1387-1388`: `` `${decl.path}`: single-file components need the framework's compiler, which Bloodstro does not run; write `$alias` as .js/.ts (Vue: defineComponent with a render function) `` — `compiler_frameworks` `sfc` check (`compiler_frameworks.py:86-92`) positively asserts that build failure reason and passes (`compiler_frameworks` 4/4). The error text is already accurate and specific, so **no change to `codegen.blood` is needed or proposed**.
  4. Slots into framework islands ARE now done for Vue/Preact (`build_frameworks` check 5: default/named slots render in SSR like Astro and hydrate/mount on client) and tagged-props/slots for React (`build_island_props` 2/2).
- Replacement row text is line 173 in script A above. It changes the claim from bare `.tsx/.vue/.jsx` recognition to truthful scope (`.tsx/.jsx` + framework `.js/.ts` incl. Vue render-function modules, with `.vue` SFC explicitly rejected and asserted). If the user considers `.vue` SFC support mandatory for row 173, SFC support alone should be recorded `[N/A?]` (no SFC compiler in Bloodstro, GAPS.md) rather than leaving a false `[x]`.

## Cross-owner changes (all minimal, committed on this branch for lead merge)

Owned by platform per `ops/AGENTS.md` and brief: `bloodstro/cli/src/{integrations,adapters,project}.blood`, `bloodstro/islands/**`, platform conformance areas `build_frameworks.py`, `build_integrations.py`, `build_island_props.py`, `build_tailwind.py`, `build_ecosystem.py`, `build_deploy.py`, `build_sitemap.py`, and new `build_r6_sitemap.py`, `build_r6_hooks.py`, `build_r6_app.py`. (Note: `bloodstro/cli/src/{sitemap,fwbundle}.blood` and `build_island_props.py` / `build_sitemap.py` are also platform-adjacent and touched only by us; not in build-agent's `main,build,islands,util,post,dev` list except `islands.blood` noted below.)

Files outside platform ownership touched, and why:
1. `bloodstro/cli/src/main.blood` (build-agent): wire `build:setup`, `build:ssr`, `build:generated` hooks into `cmd_build` in Astro's order (`build:setup` after codegen before server binary/build, `build:ssr` after server binary build, `build:generated` after prerender before sitemap `build:done`; skip `build:generated` when server build has no prerendered pages like Astro's `generatePages`); pass `out_dir` to `build:done` and `write_build_sitemap` (fixes server-mode sitemap path + passes `root`/`fw` for U19 callback compilation); use `integrations_routes_ready` in `prepare`. Full diff below.
2. `bloodstro/rt/src/config.blood` (rt-agent, brief explicitly allowed): extend `SitemapConfig` with U19 fields (`custom_pages`, `xsl_url`, `canonical_url`, `namespaces: SitemapNamespaces`) and add `SitemapNamespaces`/`SitemapLink`/`SitemapItem` structs — all fields defaulted so existing struct literals compile unchanged. Full diff below.
3. `bloodstro/cli/src/gen.blood` (compiler-agent): framework-island pages with no Blood islands now also get the island loader `<script type="module">` tag (`fw_flags` per page), needed so Vue/framework slots and `client:only` islands hydrate/mount without any `.blood` island on the page. `Steps` code itself is untouched. Also 1-line Process `needs` addition in `adapters.blood` `sitemap_route` (owned by us) for the same `33de9c7` `SystemProcess` cause. Full `gen.blood` diff below.
4. `bloodstro/cli/src/islands.blood` (build-agent): always emit the `__loader` asset entry (moving `if files.len() == 0 { return out }` to AFTER `out.push(("__loader", ...))`) so framework-only pages can reference the loader URL in `gen.blood`. Full diff below.
5. `bloodstro-demo` (demo-owner): 4 files, 1 line each adding `std.sys.Process` to `needs` — exact diff below (commit `5699a2c9c6b9884424402b5b3742f4ec89e3b157`).

### Exact committed diff of cross-owner files (`main.blood`, `gen.blood`, `islands.blood`, `rt/src/config.blood`)
```diff
diff --git a/bloodstro/cli/src/gen.blood b/bloodstro/cli/src/gen.blood
index e89231e..20bf83f 100644
--- a/bloodstro/cli/src/gen.blood
+++ b/bloodstro/cli/src/gen.blood
@@ -1428,9 +1428,10 @@ pub fn generate(root: str, fw: str, dev: bool, island_urls: Vec<(str, str)>, out
         if k >= own_texts.len() { own_texts.push(ot); own_w.push(w) } else { own_w[k] += w }
         own_idx.push(k)
     }
+    let fw_flags: Vec<bool> = []
     for pi in 0..pages.len() {
         let pg = pages[pi]
-        if pg.kind == PK_ENDPOINT { heads.push(""); heads.push(""); continue }
+        if pg.kind == PK_ENDPOINT { heads.push(""); heads.push(""); fw_flags.push(false); continue }
         let idx = find_unit(units, pg.file).unwrap_or(0)
         let seen: Set<u64> = Set.new()
         let css: Vec<str> = []
@@ -1483,6 +1484,9 @@ pub fn generate(root: str, fw: str, dev: bool, island_urls: Vec<(str, str)>, out
         let marks = std.bytes.Bytes.new()
         for n in isl { marks.push_str(n); marks.push_str(",") }
         heads.push(marks.to_str() ?? "")
+        let has_fw = false
+        for sidx in seen.items_view() { if units[sidx].compiled.fw_islands { has_fw = true; break } }
+        fw_flags.push(has_fw)
     }
     if errors.len() > 0 { return GenResult { errors, cfg, routes: 0, pages, assets: [], changed: false } }
 
@@ -1628,6 +1632,9 @@ pub fn generate(root: str, fw: str, dev: bool, island_urls: Vec<(str, str)>, out
     out_line(mut r, "pub fn heads() -> Vec<str> {")
     out_line(mut r, "    let h: Vec<str> = []")
     out_line(mut r, "    let b = http.HtmlBuf.new()")
+    let fw_loader_url = "/$aseg/bloodstro-islands.js"
+    for iu in island_urls { if iu.0 == "__loader" { fw_loader_url = iu.1.clone() } }
+    let fw_loader_tag = "<script type=\"module\" src=\"${abase}${fw_loader_url}\"></script>"
     let hi: u64 = 0
     for pi in 0..pages.len() {
         let pg = pages[pi]
@@ -1642,7 +1649,7 @@ pub fn generate(root: str, fw: str, dev: bool, island_urls: Vec<(str, str)>, out
         let mkey = island_set_key_of(marks)
         if !mkey.is_empty() && !merged_url(merged, mkey).is_empty() { head_text = head_text.replace(router_tag, "") }
         if marks.is_empty() {
-            out_line(mut r, "    h.push(${blood_str(head_text)})")
+            out_line(mut r, "    h.push(${blood_str(if fw_flags[pi] { "${head_text}${fw_loader_tag}" } else { head_text })})")
         } else {
             let names = std.bytes.Bytes.new()
             let first = true
diff --git a/bloodstro/cli/src/islands.blood b/bloodstro/cli/src/islands.blood
index 3054248..44d4852 100644
--- a/bloodstro/cli/src/islands.blood
+++ b/bloodstro/cli/src/islands.blood
@@ -71,7 +71,6 @@ fn slim_tools_id() -> str needs { std.sys.Process } {
 pub fn build_islands(root: str, fw: str) -> Vec<(str, str)> needs { std.sys.Fs, std.sys.Process, std.sys.Stdio, std.sys.Env } fails { std.sys.IoError } {
     let out: Vec<(str, str)> = []
     let files = island_files(root)?
-    if files.len() == 0 { return out }
     let assets = asset_dir(root)
     std.sys.Fs.make_dir_all(assets)?
     let min = std.path.join(fw, "islands/assets/bloodstro-islands.min.js")
@@ -81,6 +80,7 @@ pub fn build_islands(root: str, fw: str) -> Vec<(str, str)> needs { std.sys.Fs,
     let lname = "bloodstro-islands.${sub(hash_hex_of(loader.view_of()), 0, 10)}.js"
     std.sys.Fs.write(std.path.join(assets, lname.clone()), loader)?
     out.push(("__loader", "/${std.path.file_name(assets) ?? "_bs"}/$lname"))
+    if files.len() == 0 { return out }
 
     // Private workspace with a fixed layout: `client` (the runtime), `isl` (every island source, one file each,
     // `i0.blood`, `i1.blood`, ... in file order) and `entry` (the wasm exports). Each island is built by pointing
diff --git a/bloodstro/cli/src/main.blood b/bloodstro/cli/src/main.blood
index 0c910dc..66cf006 100644
--- a/bloodstro/cli/src/main.blood
+++ b/bloodstro/cli/src/main.blood
@@ -228,6 +228,7 @@ fn cmd_build(root: str, output: str, force: bool, out_arg: str, want_pc: bool) -
     }
     let t_gen = ms_since(t0)
     let bs_err = integrations_build_start(root, fw)
+    if bs_err.is_empty() { for e in integrations_build_setup(root, fw, res.pages.clone()) { bs_err.push(e.clone()) } }
     if !bs_err.is_empty() { for e in bs_err { std.sys.Stdio.eprintln("error: $e") }; let _ = finish_islands(root)?; return 1 }
     let t1 = std.sys.Clock.now()
     let bin = build_binary(root, res.cfg.server)?
@@ -246,6 +247,8 @@ fn cmd_build(root: str, output: str, force: bool, out_arg: str, want_pc: bool) -
     if std.sys.Fs.exists(dist)? { std.sys.Fs.remove_tree(dist)? }
     let out_dir = if res.cfg.server { std.path.join(dist, "client") } else { dist.clone() }
     std.sys.Fs.make_dir_all(out_dir)?
+    let bssr_err = integrations_build_ssr(root, fw, res.pages.clone(), out_dir.clone(), res.cfg.server)
+    if !bssr_err.is_empty() { for e in bssr_err { std.sys.Stdio.eprintln("error: $e") }; return 1 }
     let t2 = std.sys.Clock.now()
     let n_public = copy_tree(public_root(root), out_dir)?
     prune_stale_assets(asset_dir(root), res.assets.clone())
@@ -288,8 +291,11 @@ fn cmd_build(root: str, output: str, force: bool, out_arg: str, want_pc: bool) -
     }
     // no whole-document minify pass: template text is compressed at generation exactly like Astro 7.5.3's default
     // compressHTML "jsx" (codegen compress_text), and Astro writes expression output and comments as rendered
-    // @astrojs/sitemap's astro:build:done (cli/src/sitemap.blood), before the .br/.gz copies
-    let sm_line = write_build_sitemap(res.cfg.clone(), out_dir.clone(), if res.cfg.server { "${res.cfg.out_dir}/client" } else { res.cfg.out_dir.clone() })
+    // astro:build:generated (skipped when no page is prerendered, like Astro's generatePages), then @astrojs/sitemap's astro:build:done
+    let prerendered_any = !res.cfg.server || html_files_in([out_dir.clone()]).len() > copied.len()
+    let bg_err = integrations_build_generated(root, fw, out_dir.clone(), res.pages.clone(), prerendered_any)
+    if !bg_err.is_empty() { for e in bg_err { std.sys.Stdio.eprintln("error: $e") }; return 1 }
+    let sm_line = write_build_sitemap(res.cfg.clone(), out_dir.clone(), if res.cfg.server { "${res.cfg.out_dir}/client" } else { res.cfg.out_dir.clone() }, root.clone(), fw.clone())
     if !sm_line.is_empty() { std.sys.Stdio.eprintln(sm_line) }
     phase_time(root, "asset prune + sitemap", ms_since(t_prune))
     let t3b = std.sys.Clock.now()
@@ -311,7 +317,7 @@ fn cmd_build(root: str, output: str, force: bool, out_arg: str, want_pc: bool) -
     // files written by the toolchain are mode 0600; web servers running as another user need to read them
     write_deploy_files(root, if res.cfg.server { std.path.join(dist.clone(), "client") } else { dist.clone() })?
     run_cmd("chmod", ["-R", "u+rwX,go+rX", dist.clone()], "", false)?
-    let bd_err = integrations_build_done(root, fw, dist.clone(), page_patterns(res.pages.clone()))
+    let bd_err = integrations_build_done(root, fw, out_dir.clone(), page_patterns(res.pages.clone()))
     if !bd_err.is_empty() { for e in bd_err { std.sys.Stdio.eprintln("error: $e") }; return 1 }
     phase_time(root, "deploy files + build:done", ms_since(t_fin))
     let total = ms_since(t0)
@@ -409,7 +415,7 @@ pub fn prepare(root: str, fw: str, dev: bool, output: str) -> GenResult needs {
     phase_time(root, "islands planned (builds run in the background)", ms_since(t_isl))
     let t1 = std.sys.Clock.now()
     let r = generate(root, fw, dev, isl, output)?
-    if r.errors.is_empty() { for e in integration_compile_errors(integrations_routes_resolved(root, fw, route_patterns(r.pages.clone()), dev)) { r.errors.push(e.clone()) } }
+    if r.errors.is_empty() { for e in integration_compile_errors(integrations_routes_ready(root, fw, r.pages.clone(), dev)) { r.errors.push(e.clone()) } }
     phase_time(root, "generate sources", ms_since(t1))
     r
 }
diff --git a/bloodstro/rt/src/config.blood b/bloodstro/rt/src/config.blood
index 3ebd918..53bd47a 100644
--- a/bloodstro/rt/src/config.blood
+++ b/bloodstro/rt/src/config.blood
@@ -145,8 +145,10 @@ pub struct Config {
     pub sitemap: Option<SitemapConfig> = .None
 }
 
-/// Options of `@astrojs/sitemap` (docs.astro.build/en/guides/integrations-guide/sitemap/). `exclude` stands for
-/// `filter`: pages whose path starts with one of these prefixes are left out (e.g. `["/secret/"]`).
+/// Options of `@astrojs/sitemap` (docs.astro.build/en/guides/integrations-guide/sitemap/). `exclude` drops path
+/// prefixes. `filter` and `serialize` callbacks are module functions in `bloodstro.config.blood` (Blood closures are
+/// second-class): `pub fn sitemap_filter(u: str) -> bool` and `pub fn sitemap_serialize(it: bloodstro.rt.SitemapItem)
+/// -> Option<bloodstro.rt.SitemapItem>` (return `.None` to drop an item; `priority` < 0 omits `<priority>`).
 pub struct SitemapConfig {
     pub exclude: Vec<str> = []
     /// `changefreq` (`"weekly"`), `lastmod` (ISO date), `priority` (0.0..1.0; negative = none).
@@ -160,6 +162,37 @@ pub struct SitemapConfig {
     /// `i18n`: default locale key and (locale key, hreflang) pairs, e.g. `[("en", "en-US"), ("fr", "fr-FR")]`.
     pub default_locale: str = ""
     pub locales: Vec<(str, str)> = []
+    /// `customPages`: extra URLs listed alongside the built pages.
+    pub custom_pages: Vec<str> = []
+    /// `xslURL`: stylesheet processing instruction added to sitemap chunks and the sitemap index.
+    pub xsl_url: str = ""
+    /// `canonicalURL`: accepted like the integration option (with `site` set Astro 3.7.8 does not change the output for it).
+    pub canonical_url: str = ""
+    /// `namespaces`: which `xmlns:*` declarations to emit (all true by default).
+    pub namespaces: SitemapNamespaces = SitemapNamespaces {}
+}
+
+/// `namespaces` of `@astrojs/sitemap` (`news`, `xhtml`, `image`, `video` default true).
+pub struct SitemapNamespaces {
+    pub news: bool = true
+    pub xhtml: bool = true
+    pub image: bool = true
+    pub video: bool = true
+}
+
+/// An alternate link of a sitemap item (`<xhtml:link rel="alternate" hreflang lang href="url"/>`).
+pub struct SitemapLink {
+    pub lang: str = ""
+    pub url: str = ""
+}
+
+/// A sitemap item passed to `serialize` (Astro's `{ url, links, lastmod, changefreq, priority }`); `priority` < 0 omits `<priority>`.
+pub struct SitemapItem {
+    pub url: str = ""
+    pub links: Vec<SitemapLink> = []
+    pub lastmod: str = ""
+    pub changefreq: str = ""
+    pub priority: f64 = -1.0
 }
 
 /// Where sessions live. The cookie carries a signed random id; values stay on the server.
```

### Exact `adapters.blood` diff (owned by platform, sitemap route `Process` need included for context)
```diff
diff --git a/bloodstro/cli/src/adapters.blood b/bloodstro/cli/src/adapters.blood
index 2b1131c..4bc16ca 100644
--- a/bloodstro/cli/src/adapters.blood
+++ b/bloodstro/cli/src/adapters.blood
@@ -378,7 +378,7 @@ pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) {
 """
 
 fn sitemap_route(ns: str, which: str) -> str {
-    "\nnamespace site.integrations.$ns\n\n// ${which}, the file @astrojs/sitemap writes: every prerendered page except the 404 page and endpoints\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random } {\n    // listing pages renders nothing, so it never streams\n    let paths = try { provide { bloodstro.rt.Stream.Off } { site.routes.prerender_paths(site.config.config())? } } catch { _ => return http.Response.text(500, \"sitemap error\") }\n    let base = if ctx.site.ends_with(\"/\") { ctx.site[0..ctx.site.len() - 1].clone() } else { ctx.site.clone() }\n    let pages: Vec<str> = []\n    for p in paths {\n        let last = p.split(\"/\")\n        if p != \"/404\" && !last[last.len() - 1].contains(\".\") { pages.push(if p == \"/\" { \"$$base/\" } else { \"$$base$$p\" }) }\n    }\n    let parts = try { bloodstro.content.sitemap_files(base, pages, bloodstro.content.SitemapOptions {})? } catch { _ => return http.Response.text(500, \"sitemap error\") }\n    let want = \"${which}\"\n    for x in parts { if x.0 == want { return http.Response.text(200, x.1.clone()).with_content_type(\"application/xml\") } }\n    http.Response.text(404, \"not found\")\n}\n"
+    "\nnamespace site.integrations.$ns\n\n// ${which}, the file @astrojs/sitemap writes: every prerendered page except the 404 page and endpoints\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process } {\n    // listing pages renders nothing, so it never streams\n    let paths = try { provide { bloodstro.rt.Stream.Off } { site.routes.prerender_paths(site.config.config())? } } catch { _ => return http.Response.text(500, \"sitemap error\") }\n    let base = if ctx.site.ends_with(\"/\") { ctx.site[0..ctx.site.len() - 1].clone() } else { ctx.site.clone() }\n    let pages: Vec<str> = []\n    for p in paths {\n        let last = p.split(\"/\")\n        if p != \"/404\" && !last[last.len() - 1].contains(\".\") { pages.push(if p == \"/\" { \"$$base/\" } else { \"$$base$$p\" }) }\n    }\n    let parts = try { bloodstro.content.sitemap_files(base, pages, bloodstro.content.SitemapOptions {})? } catch { _ => return http.Response.text(500, \"sitemap error\") }\n    let want = \"${which}\"\n    for x in parts { if x.0 == want { return http.Response.text(200, x.1.clone()).with_content_type(\"application/xml\") } }\n    http.Response.text(404, \"not found\")\n}\n"
 }
 
 /// Integration recipes shipped with the CLI: (name, [(file, text)]).
```

### Exact `bloodstro-demo` diff (commit 5699a2c9c6b9884424402b5b3742f4ec89e3b157)
```diff
diff --git a/bloodstro-demo/ondemand/src/lib/sitemap.blood b/bloodstro-demo/ondemand/src/lib/sitemap.blood
index 9536aa1..c97c87c 100644
--- a/bloodstro-demo/ondemand/src/lib/sitemap.blood
+++ b/bloodstro-demo/ondemand/src/lib/sitemap.blood
@@ -2,7 +2,7 @@ namespace site.lib.sitemap
 
 // the sitemap files of a build (@astrojs/sitemap equivalent). This is the server build version (overlays src/lib/sitemap.blood), which opens the guestbook database for the pages build_pages renders.
 
-pub fn sitemap_parts(site_url: str) -> Vec<(str, str)> needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream } fails { std.sys.IoError, bloodstro.content.ContentError, std.NotFound, std.Malformed, std.json.Bad, bloodstro.rt.PrerenderError, bloodstro.extras.img.Error, sql.Error } {
+pub fn sitemap_parts(site_url: str) -> Vec<(str, str)> needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process, bloodstro.rt.Stream } fails { std.sys.IoError, bloodstro.content.ContentError, std.NotFound, std.Malformed, std.json.Bad, bloodstro.rt.PrerenderError, bloodstro.extras.img.Error, sql.Error } {
     // every page the build writes (the stable generated API), like the pages Astro hands to the sitemap integration
     let paths = provide { bloodstro.rt.Stream.Off, sql.sqlite.Open(bloodstro.db.db_file(), .{}) } { site.routes.build_pages(site.config.config())? }
     let base = if site_url.ends_with("/") { site_url[0..site_url.len() - 1].clone() } else { site_url.clone() }
diff --git a/bloodstro-demo/src/lib/sitemap.blood b/bloodstro-demo/src/lib/sitemap.blood
index 2651027..3b0c4cd 100644
--- a/bloodstro-demo/src/lib/sitemap.blood
+++ b/bloodstro-demo/src/lib/sitemap.blood
@@ -3,7 +3,7 @@ namespace site.lib.sitemap
 // the sitemap files of a build (@astrojs/sitemap equivalent). The server build overlays this file with
 // ondemand/src/lib/sitemap.blood, whose pages need the database.
 
-pub fn sitemap_parts(site_url: str) -> Vec<(str, str)> needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream } fails { std.sys.IoError, bloodstro.content.ContentError, std.NotFound, std.Malformed, std.json.Bad, bloodstro.rt.PrerenderError, bloodstro.extras.img.Error } {
+pub fn sitemap_parts(site_url: str) -> Vec<(str, str)> needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process, bloodstro.rt.Stream } fails { std.sys.IoError, bloodstro.content.ContentError, std.NotFound, std.Malformed, std.json.Bad, bloodstro.rt.PrerenderError, bloodstro.extras.img.Error } {
     // every page the build writes (the stable generated API), like the pages Astro hands to the sitemap integration
     let paths = provide { bloodstro.rt.Stream.Off } { site.routes.build_pages(site.config.config())? }
     let base = if site_url.ends_with("/") { site_url[0..site_url.len() - 1].clone() } else { site_url.clone() }
diff --git a/bloodstro-demo/src/pages/sitemap-0.xml.blood b/bloodstro-demo/src/pages/sitemap-0.xml.blood
index f0a32f0..196771c 100644
--- a/bloodstro-demo/src/pages/sitemap-0.xml.blood
+++ b/bloodstro-demo/src/pages/sitemap-0.xml.blood
@@ -4,7 +4,7 @@ namespace site.sitemap_0
 pub const prerender: bool = true
 
 // sitemap-0.xml, the same file @astrojs/sitemap writes (site.lib.sitemap.sitemap_parts)
-pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream } {
+pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process, bloodstro.rt.Stream } {
     let parts = try { site.lib.sitemap.sitemap_parts(ctx.site)? } catch { _ => return http.Response.text(500, "sitemap error") }
     if parts.len() <= 1 { return http.Response.text(500, "sitemap error") }
     http.Response.text(200, parts[1].1.clone()).with_content_type("application/xml")
diff --git a/bloodstro-demo/src/pages/sitemap-index.xml.blood b/bloodstro-demo/src/pages/sitemap-index.xml.blood
index 83c2254..52ace54 100644
--- a/bloodstro-demo/src/pages/sitemap-index.xml.blood
+++ b/bloodstro-demo/src/pages/sitemap-index.xml.blood
@@ -4,7 +4,7 @@ namespace site.sitemap_index
 pub const prerender: bool = true
 
 // sitemap-index.xml, the same file @astrojs/sitemap writes (site.lib.sitemap.sitemap_parts)
-pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream } {
+pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process, bloodstro.rt.Stream } {
     let parts = try { site.lib.sitemap.sitemap_parts(ctx.site)? } catch { _ => return http.Response.text(500, "sitemap error") }
     if parts.len() <= 0 { return http.Response.text(500, "sitemap error") }
     http.Response.text(200, parts[0].1.clone()).with_content_type("application/xml")
```

## Exclusions and items deliberately left to lead post-merge
- `demo_compare` (byte/request scoreboard on real demo): NOT run by platform. It archives `/home/ubuntu/dev` HEAD (`DEV`) and historical `weights_cli` and writes shared `~/.cache/bs-compare` — it does not test an unmerged worktree branch and would touch `/data/workspace/dev`. Please run it after merging all branches (`CONF_FW=HEAD` on merged master).
- `demo_lighthouse` / benchmarks: excluded per no-benchmarks rule.
- `demo_clean`: archives master `bloodstro` from `DEV` (`/home/ubuntu/dev`), so it does not test our branch either; excluded.
- Browser checks (`BS_VISUAL=1` Chromium): never enabled per rules; all Chromium checks SKIP cleanly (10 browser SKIPs in non-demo combined run, 3 more in selected demo run). Lead runs `ops/visual.sh` in the visual phase.
- Remaining documented differences to consider in `ops/reports` or future rows (none block the proposed row texts above except where explicitly noted):
  - Trailing-slash redirect status: Astro `handleTrailingSlash` uses 301 for GET and 308 for non-GET (`core/routing/trailing-slash-handler.js:29-31`); Blood normalizes with 308 (`rt/src/server.blood:247,251`) before `src/fetch.blood`.
  - `notFound` middleware placement: Astro `handleRequest` answers 404 before user middleware when `!state.routeData` (`core/routing/handler.js:102-105`); Blood's `miss` (custom 404 page) runs inside `run_pages` inside the middleware chain (verified equal response status/body/headers on `/missing` in `app-render`, but a middleware adding headers also sees 404 on Blood).
  - Config redirect status observation in `build_r6_app` `app-render`: both Astro and Blood returned 301 with `location: /new` for `/old`; status + location match.
