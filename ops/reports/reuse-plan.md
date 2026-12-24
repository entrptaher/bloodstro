# Reuse plan (reuse-scout)

Date of the survey: 2026-12-24 (repository clocks). Author: reuse-scout. Read-only: no Blood builds, no servers, no edits to Bloodstro source. Reference clones are under `_ref/` (gitignored: `.gitignore` line 2 is `_ref/`, so none of them can reach a commit).

User rule applied to every row: no GNU-licensed code (GPL, LGPL, AGPL). MIT, Apache-2.0, BSD, ISC, MPL-2.0, Unicode, zlib, CC0 and Unlicense are fine. A project without a license file is **study-only**: the algorithm may be read, nothing may be copied.

Everything below was checked against the cloned LICENSE file and the GitHub license field, not against READMEs.

## 0. How the search was done, and its limits

- GitHub search API (topic `blood-lang`, 25 keyword queries for web, http, markdown, wasm, css, image, font, template, router, ORM, TLS, LSP, sitemap and others), the three community "awesome-blood" lists (`neiii/awesome-blood` with its 133-entry `projects.json`, `ExtraBinoss/awesome-blood`, `Ucok23/awesome-blood`), and blood-lang.org `llms.txt`.
- Codeberg returned no JSON (blocked or API change), GitLab returned only unrelated "blood" projects. No Blood project was found on either host.
- The Blood Discord was not reachable from this host. The awesome lists are the only community index I could read.
- GitHub search is rate-limited without a token, so a few niche projects may be missing. `neiii/awesome-blood` runs a daily discovery job; rerun this scout after the next list update.
- **Toolchain mismatch to remember:** Bloodstro builds with Blood **0.0.19** (`~/.blood/bin/blood --version` = `blood 0.0.19`). Several of the best projects declare 0.0.21 or 0.0.22. Nothing marked "depend" below is proven to compile on 0.0.19. The first acceptance test of each such item is `blood check` of the vendored copy in a scratch workspace through `bsrun`.

## 1. Project table

Verdict: **OK** = license permits reuse. **STUDY** = readable only (no license). **FORBIDDEN** = GNU license, do not read into our code and do not link.

| Project | URL | License (verified) | Last push | Maturity | Verdict | Use for Bloodstro |
|---|---|---|---|---|---|---|
| Blood (std, pkg/*, apps/*, examples/*) | github.com/anomalyco/blood | MIT, "Copyright (c) 2026 Anomaly"; THIRD-PARTY-NOTICES.md lists Unicode V3, Apache-2.0, BSD (zstd, jsdiff), MIT. No GNU entry (only a GPLv2 *compatibility clause* inside the Zstandard text). | 2026-12-23 | Official, 0.0.19, 90+ packages | OK | Already a dependency. More packages worth taking: `pkg/toml`, `pkg/watch`, `pkg/kv`, `pkg/redis`, `pkg/pg`, `pkg/ratelimit`, `pkg/cache`, `pkg/tree_sitter` |
| blood-brotli (`brotli_encode`) | github.com/arch-fan/blood-brotli | MIT, "Copyright (c) 2026 Vortex Dimensión Digital"; `LICENSE.brotli`: "Copyright (c) 2009, 2010, 2013-2016 by the Brotli Authors", MIT text | 2026-12-24 | 0.2.0, 7.8k lines, 12 levels, windows 1 KiB to 16 MiB, streaming, dictionaries, Google's encoder test suite | OK | Replace our single-strategy brotli encoder in `extras/src/compress.blood` (SCORE #7, #11, #3) |
| blood-woff (`woff`) | github.com/adonm/blood-woff | Apache-2.0 (full text, appendix placeholder `Copyright [yyyy] [name of copyright owner]` left unfilled) | 2026-12-24 | v0.1.0, 1.5k lines, declares Blood **0.0.19**, `caps: []` | OK | WOFF/WOFF2 to SFNT for font metrics (PARITY content line 40/97, tilde item 6) |
| blood-html + blood-css (now `pkg/html`, `pkg/css` in blood-web) | github.com/adonm/blood-web (also adonm/blood-html, adonm/blood-css) | Apache-2.0, same unfilled appendix | 2026-12-24 | html: 100% html5lib tree-construction (1,792/1,792), ~125 MB/s. css: Selectors L4 matcher, Bloom-filtered `RuleIndex`, 227/227 WPT CSS. Declare Blood **0.0.21/0.0.22**. | OK, version risk | Unused-CSS removal and per-page CSS split (SCORE #9); HTML validity check in conformance |
| blood-js (`pkg/js` in blood-web) | github.com/adonm/blood-web | Apache-2.0 | 2026-12-24 | ES2025 VM, Test262 99.74% on a 25k sample, DOM/CSSOM; `caps: []`; Blood 0.0.21/0.0.22 | OK, version risk | Run framework SSR bundles (React, Preact, Vue, Solid) without Node (PARITY round 5 build, "Server rendering of framework islands") |
| PsychoScript, Blood version | github.com/anomalyco/psychoscript (`blood/`) | MIT, "Copyright (c) 2026 Anomaly" | 2026-12-22 | Official, 886 stars, Blood 0.0.19, confined interpreter (no modules, no timers) | OK | Evaluate literal-free `bloodstro.config` pieces or small user scripts; not a React SSR host (allow-listed syntax) |
| fasttp | github.com/PhrolovaMoe/fasttp | MIT, "Copyright (c) 2026 Phrolova"; `vendor/tls` is a modified copy of Blood's tls (MIT, Anomaly) with FORK.md | 2026-12-23 | Experimental, 3.4k lines, TLS-only, handlers cannot wait | OK | Study and port ideas for SCORE #1-3 (see 2.1: the engine is not our bottleneck) |
| Blastro | github.com/phall1/blastro | MIT, "Copyright (c) 2026 Patrick Hall" | 2026-12-24 | Static sites only, 1.6k lines Blood | OK | Design check for ONE wasm for all islands (SCORE #7, #8); scoped-CSS rewrite in `packages/compiler/css.blood` (96 lines) |
| Blood Web / blood-clot | github.com/ChandlerBaskins/blood-clot | **No license file; GitHub reports none** | 2026-12-23 | One-commit spike: counter, `Signal<T>`, `webc` template compiler (1,958 lines), 37.8 KB wasm, 2.9 KB runtime.js | **STUDY** | Nothing to copy. It is larger than ours (see 2.3). Ask the author to add a license if we want the `webc` design |
| Artery (DavideCarvalho) | github.com/DavideCarvalho/artery | MIT, "Copyright (c) 2026 Davide Carvalho". GitHub shows NOASSERTION because LICENSE ends with a note: guide cards in `content/guide/` are vendored from Blood and keep their licenses. Many packages are ports of AdonisJS (MIT), so the chain carries an Adonis copyright. | 2026-12-24 | 75 modules, one commit in history, Blood 0.0.19 | OK (not the guide cards) | `artery-http/multipart.blood` (file uploads in actions), session cookie codecs, `artery-limiter`, `artery-i18n` negotiation as references |
| Artery (matthewp) | github.com/matthewp/artery | MIT, "Copyright (c) 2026 Matthew Phillips" | 2026-12-24 | Cloudflare Workers in Blood, 1.1 MB repo with `template/`, `bench/` | OK | Different project with the same name. Study its Workers build for the static adapters (PARITY adapters) |
| Rotkeeper Blood | github.com/drawmeanelephant/rotkeeper-blood | MIT, "Copyright (c) Rotkeeper contributors (drawmeanelephant) and Rotkeeper Blood contributors" | 2026-12-23 | 0.1.0-dev, own Markdown parser (1,946 lines), templates, navigation | OK | Nothing to adopt: we use `pkg/md` with GFM. Study link rewriting and heading-anchor tests only |
| hyper-blood | github.com/tunnckoCoreHQ/hyper-blood | MIT; THIRD-PARTY-NOTICES.md credits Hyper (Midday Labs AB), Blood and blood-nix | 2026-12-24 | 28k lines, typed API framework, OpenAPI and MCP | OK | Not relevant to Astro parity. Skip |
| Plasma | github.com/plasmaframework/plasma | MIT, "Copyright (c) 2026 The Plasma contributors" | 2026-12-23 | Remix-style routes, 4.3k lines, Blood 0.0.19 | OK | Skip (we have `rt/src/router.blood`) |
| Hyperblood | github.com/rian-dolphin/hyperblood | MIT, "Copyright (c) 2026 Rian Dolphin" | 2026-12-24 | htmx-style HTML-over-the-wire, Blood 0.0.22 | OK | Skip |
| blood-react-compiler | github.com/saadel/blood-react-compiler | MIT, "Copyright (c) 2026 Saad El" | 2026-12-24 | v0.4, 6.9k lines; `lexer.blood` 484, `parser.blood` 1,844, `codegen.blood` 1,465 | OK | TSX/JSX lexer and parser to drop the esbuild requirement for `<script lang="ts">` and `client:only` JSX (port, not depend) |
| bloody-mrkdwn | github.com/Mvrxel/bloody-mrkdwn | MIT, "Copyright (c) 2026 Marcel Bilski" | 2026-12-22 | 652/652 CommonMark 0.31.2, about 1.6 GB/s, no GFM, Blood 0.0.19 | OK | Not needed: markdown is not on a scored hot path and `pkg/md` has GFM. Keep as a fallback if build time of big collections matters |
| spatter | github.com/rvcas/spatter | MIT, "Copyright (c) 2026 rvcas" | 2026-12-24 | 11k lines, Drizzle-like typed query builder | OK | Study for the db query API (PARITY db item 3) |
| bloodbORM | github.com/pabloprx/bloodborm | MIT, "Copyright (c) 2026 pabloprx" | 2026-12-23 | 718 lines, struct to migration diff | OK | Study for `db push` diffing (we already ported `@astrojs/db` migration queries) |
| bgzip | github.com/smrdotgg/bgzip | MIT, "Copyright (c) 2026 Semere Tereffe" | 2026-12-23 | gzip and zstd, 8.1k lines | OK | Only if we add zstd precompression (browsers accept `zstd` since 2024). Not on the plan |
| blood-frontmatter | github.com/raythurman2386/blood-frontmatter | MIT, "Copyright (c) 2026 Muninn contributors" | 2026-12-22 | 414 lines, flat YAML only | OK | Skip: we use `pkg/yaml` and our own `frontmatter.blood` (264 lines) |
| blood-highlight | github.com/msalexms/blood-highlight | MIT, "Copyright (c) 2026 Alejandro Martín" | 2026-12-24 | 1.3k lines, line highlighter for Blood only | OK | Skip: `pkg/syntax` plus our `lex.blood` already cover 20+ languages |
| bsoup | github.com/dallas-ng/bsoup | MIT, "Copyright (c) 2026 Dallas Ng" | 2026-12-24 | HTML parse/search/edit, 14k lines | OK | Skip: `adonm/html` is stricter |
| SiteGore | github.com/PeterKruhoffer/SiteGore | MIT | 2026-12-23 | 82k lines, CMS-like | OK | Skip |
| blood-html-template | github.com/grierj/blood-html-template | **No license file; GitHub reports none** | 2026-12-23 | Context-aware escaping, bytecode VM, AVX2 escapers, Blood 0.0.20 | **STUDY** | Study context-aware escaping rules for our `{expr}` attribute and `<script>` contexts. Do not copy |
| Bi18n, BIntl, BTaffy (six-tech) | github.com/six-tech/Bi18n, BIntl, BTaffy | **No license file** (BAdk by the same author is Apache-2.0, these three are not) | 2026-12-23 | 9k to 14k lines | **STUDY** | Study MessageFormat 2 and CLDR plural data layout only |
| blood-media (mweinbach) | github.com/mweinbach/blood-media | **No license** | 2026-12-24 | Containers and codecs, no AVIF encoder found | **STUDY** | Nothing |
| ichor (MoonKraken) | github.com/MoonKraken/ichor | **Empty repository, no license** | 2026-12-23 | "Leptos-like full stack framework", no commits | **STUDY** | Nothing to read |
| ichor (terror) | github.com/terror/ichor | CC0-1.0 | 2026-12-24 | JS engine in Blood, 27 MB repo | OK | Backup to `adonm/js` for JS execution; not cloned |
| bliggity, bit | github.com/Den1zzDev/bliggity, maria-rcks/bit | **GPL-2.0** | 2026-12-23 | Git tools | **FORBIDDEN** | Not web related. Never copy |
| brep, bloodline (evalexpr), blood-calculator | maria-rcks/brep, evalexpr/bloodline, pedrohvsouza/blood-calculator | **GPL-3.0** | 2026-12-23 | grep tool, git viewer, calculator | **FORBIDDEN** | Never copy |

Not relevant to a web framework and left out: games, desktop apps, ML kernels, hardware tools, the OneNoted `blood-*` workshop apps (no license field on most of them, and they are applications).

## 2. Findings per scored area

### 2.1 SCORE #1-3 (SSR req/s, p99, static req/s): fasttp is not the lever

`_work/progress-perf.md` says the stock server is already io_uring and that static assets reach 52,887 to 77,869 req/s on one worker, limited by the load generator. SSR cost is application code: HTML minify was 36% and per-request JSON decode is next. Three workers on three cores gave 14,478 req/s, p99 8.6 ms.

fasttp wins 1.5x to 2.7x against axum on plain text and JSON over TLS, but its handlers cannot wait for anything and the TLS-only `conn.blood` has no plain HTTP path. Our targets (30,000 req/s SSR, p99 < 5 ms) are reached by cutting per-request work and keeping workers <= cores, not by swapping the engine. What is worth taking:

- `head.blood` (178 lines): parses the request head into offsets of the receive buffer, strict RFC 9112 grammar, no allocation. Port the idea into `rt/src/fastpath.blood` only if a profile shows head parsing or response-head building in the top ten.
- `conn.blood` `answer` path and `Conn.out` buffer reuse: the pre-built response head plus one write is what the embedded static path (`rt/src/embed.blood`) needs.
- `web/router.blood` (241 lines): segment tree where literal beats `{name}` beats `{*rest}` with backtracking. Compare with `rt/src/router.blood` before deciding; adopt only if the route-match cost shows in a profile.

Adopt-as: **port algorithm, MIT, header credit**. No package dependency (the TLS fork would drag in 25 files).

### 2.2 SCORE #7, #8, #11 (script bytes, requests, static folder): a better brotli encoder

Our `extras/src/compress.blood` encoder is one strategy: 131,072-entry hash heads, chain depth 64, WBITS fixed at 22, per-meta-block Huffman, no static dictionary and no block splitting. `arch-fan/blood-brotli` has Google's 12 quality levels, the static dictionary (`encoder/words.blood`), block splitting, context modelling and passes Google's v1.2.1 encoder suite, and claims smaller output than Google's at every level. Its release says it needs Blood 0.0.22 (`mise.toml`), so the version check comes first.

Where it pays: every precompressed `.br` we ship (JS loader, wasm, CSS, HTML, fonts excluded) and `--compile` embedding. It also helps the 72 KB `search.wasm` that dominates "all pages" script weight (SCORE #7: 173.8 KB vs Astro 101.7 KB).

### 2.3 SCORE #7 client runtime: we are already smaller than the Blood-based competitors

| Runtime | JS loader | wasm per island | Source |
|---|---|---|---|
| Bloodstro `bloodstro-islands.min.js` | 4,316 B raw, 1.45 KB gz | 4.2 to 4.9 KB br (theme toggle, counter), search 72 KB raw | `islands/WEIGHT.md` |
| Blastro `blastro.js` | 4,886 B raw, 2,083 B gz | one shared `islands.wasm`, entry `blastro_step(name, state, msg)` | `packages/cli/assets/blastro.js`, `packages/cli/plan.blood:151` |
| Blood Web / blood-clot | 2,950 B `runtime.js` | `app.wasm` 37,821 B for one counter | `dist/app.wasm` |

So nothing is smaller than what we have. Blastro does confirm the design in `islands/patches/platform-one-wasm.py` (REQUESTS "NOT APPLIED", tilde item 7): one module, steps any island by name, fewer requests (SCORE #8). Use Blastro's `browser_code` generator in `plan.blood` as the cross-check when that patch lands.

### 2.4 SCORE #9 (CSS per page): unused-rule removal needs a DOM and a selector matcher

`cli/src/css.blood` is 291 lines (comment and whitespace minify only). Removing unused rules per page needs an HTML tree and Selectors Level 4 matching. `adonm/html` builds the DOM arena and `adonm/css` has the matcher and `RuleIndex` with ancestor Bloom filters (0.77 ms for 1,000 rules). Both are Apache-2.0. Both are pure Blood with `caps: []`.

Risk: Blood version (0.0.21 for the standalone repos, 0.0.22 for the workspace) and that `css` pulls `color` and `motion` from Blood's own pkg tree. Take the standalone `blood-css` v0.5.0 and `blood-html` tags first. The reuse must run at build time only (in `cli/src/post.blood`), so a failure cannot reach the server binary.

### 2.5 Fonts (PARITY content line 40/97)

`adonm/blood-woff` v0.1.0 decodes WOFF (zlib via `std.compress.deflate`) and WOFF2 (Brotli via `pkg/brotli`) into SFNT, already built for Blood **0.0.19**. That removes the need to write `woff_to_sfnt` and `woff2_tables` (tilde review item 6). It rejects malformed input with typed errors and caps at 32 MiB.

### 2.6 Framework-island SSR without Node (PARITY round 5 build, L146)

Today the plan needs `node` plus esbuild and `babel-preset-solid` as shell-outs. `adonm/js` (Apache-2.0, ES2025, Test262 99.74% on the 25k sample) could run `react-dom/server` or `preact-render-to-string` bundles inside the server binary. This is a spike with real risk (bundle size, speed, 0.0.22 requirement). PsychoScript is not suitable for this: it allows only an allow-listed syntax subset with no modules.

### 2.7 TS and JSX without esbuild

`jsbundle.blood` calls esbuild for TypeScript when installed. `blood-react-compiler` has a TSX lexer (484 lines) and parser (1,844 lines) in MIT Blood. A type-erasing, JSX-lowering pass built on that parser would remove the optional esbuild requirement for hoisted scripts and `client:only`. Port only the lexer and parser (about 2.3k lines); the HIR, SSA and reactive-scope passes are the React Compiler itself and are not needed.

### 2.8 Rt and db items covered by official packages (no third-party code needed)

| Open item | Official package | Note |
|---|---|---|
| Dev `ctx.watcher` for loaders (tilde 35) | `pkg/watch` (inotify) | Already noted in tilde-review |
| Session drivers kv/redis/sql (db item 10) | `pkg/kv`, `pkg/redis`, `pkg/sql` | `artery-session` shows cookie and payload codecs; derived from `@adonisjs/session` (MIT) |
| PostgreSQL production provider (db item 8) | `pkg/pg` and `sql.pg.Open` | Already planned |
| Route cache memory provider | `pkg/cache` (`Lru`, `ShardedLru`) | Our `gate.blood` memory provider is a port of Astro's |
| TOML frontmatter and data files | `pkg/toml` (TOML 1.1, strict 1.0 mode, comment-preserving) | Replaces `content/src/toml.blood` |
| Multipart uploads in actions | `artery-http/multipart.blood` (third party) | `rt/src/actions.blood:181-189` skips files today |

## 3. Adoption lists per owner (PARITY_PLAN style)

Owners follow RESUME.md. Every item that adds code from a project also adds its section of `THIRD-PARTY-NOTICES.md` (section 4) in the same commit. Where RESUME gives an owner no file, the file's owner is named.

### perf-agent (rt/src/{embed,fastpath,static_serve}*.blood, cli/src/compile.blood, bench/**)
- [ ] adopt `arch-fan/blood-brotli` as a package dependency for build-time precompression of `--compile` assets (MIT, plus the Brotli Authors MIT notice): `blood check` of a scratch package with the dependency passes on 0.0.19 (if not, vendor and patch); a new `perf_compress.py` area shows total `.br` bytes of the demo `dist/client` at least 5% below the current encoder, and every `.br` still decodes with `pkg/brotli` and `brotli -d` to the original bytes.
- [ ] port the offset-based request head parse and prebuilt response head from `PhrolovaMoe/fasttp` (MIT) only if `perf record` shows them above 3% of CPU on the SSR page and the static asset: `bench/run.sh` rows SCORE #1 and #3 improve by at least 10% on the same cores, and `fastpath_tests.blood` proves byte-equal responses.
- [ ] compare `fasttp/web/router.blood` against `rt/src/router.blood` on the demo's 60 routes: keep ours unless the fasttp tree is faster in `bench` by 20% and passes `routing.py`.

### rt-agent (rt/**, extras wiring)
- [ ] adopt `arch-fan/blood-brotli` in `extras/src/compress.blood` (same dependency as above, wiring owner rt-agent with perf-agent): the `brotli()` function keeps its signature, `compress_tests.blood` and `content_images.py` stay green.
- [ ] port `artery-http/multipart.blood` (MIT, Davide Carvalho; upstream Adonis chain does not apply to this file) into `rt/src/actions.blood` so files in multipart actions reach the handler: `rt_actions` uploads a 2 MB file and a text field, both are visible to the action, and the oversize file returns 413 with the limits from the port.
- [ ] drop `x_*` duplicates only with `check-extras-sync.sh` proof (already in plan; no external code).
- [ ] db and session drivers: `pkg/kv` and `pkg/redis` only (official, no notice beyond the Blood entry).

### compiler-agent (cli/src/{parse,codegen,gen,css,front,ast}.blood)
- [ ] adopt `adonm/blood-html` and `adonm/blood-css` (Apache-2.0) as build-time dependencies of `cli` for unused-rule removal per page, behind `build.css.prune = true`: on the demo, `compiler_styles.py` shows per-page CSS brotli bytes below 9.2 KB (Astro) with no visual diff in the visual phase, and `blood check` of the CLI passes on 0.0.19 (if it does not, STOP and report the minimum Blood version).
- [ ] study (not copy) `phall1/blastro` `packages/compiler/css.blood` (96 lines) against `cli/src/css.blood` scoped selector rewriting: add a unit test per case Blastro covers that we fail.
- [ ] study `grierj/blood-html-template` context rules (no license, read only): add tests for `{expr}` inside `<script>`, `style=""`, `href`/`src` with `javascript:` and unquoted attributes to `codegen_tests.blood`; no code taken.

### content-agent (content/**, extras/src/{img,code}*.blood)
- [ ] adopt `adonm/blood-woff` v0.1.0 (Apache-2.0, declares 0.0.19) as a dependency of `extras` for WOFF/WOFF2 metric extraction: `content_fonts.py` computes fallback `size-adjust`, `ascent-override`, `descent-override` for a `.woff2` Google-style font equal to Astro's (capsize) to 3 decimals.
- [ ] replace `content/src/toml.blood` with `pkg/toml` (official, `Spec.V1_0`): `content/src/toml_tests` (and `content_data.py`) stay green and the file shrinks by the parser size.
- [ ] credit the Shiki theme palettes in `content/src/highlight.blood` (see section 5, item 7). No code change.
- [ ] keep `bloody-mrkdwn` as a measured fallback only: run its conformance on our `content_markdown` fixtures if `bloodstro build` of a 1,000-page collection spends more than 1 s in `pkg/md`.

### platform-agent (cli/src/{project,scaffold,integrations,adapters}.blood, islands/**)
- [ ] apply `islands/patches/platform-one-wasm.py` and cross-check the dispatch against Blastro's `browser_code` (MIT idea, no code copy): demo requests per page SCORE #8 drops for pages with 2+ islands, `build_island_api.py` stays green.
- [ ] spike `adonm/js` for server rendering of Preact `client:only`/SSR components inside the build: `bloodstro build` of a Preact island renders HTML with `hydration markers` equal to Astro's for the `build_ecosystem` Preact case, without `node` on `PATH`. Report binary size and render time. If it needs Blood 0.0.22, record that and stop.
- [ ] port the TSX lexer and parser from `saadel/blood-react-compiler` (MIT, 2.3k lines) as `cli/src/tsx.blood`: type annotations and `interface`/`type` are erased and JSX lowered to `jsx()` calls with no esbuild on `PATH`; `compiler_scripts.py` TypeScript case passes.

### build-agent (cli/src/{main,build,dev,...}.blood)
- [ ] `pkg/watch` in `dev.blood` for loader `ctx.watcher` (official, no notice).
- [ ] once `blood-brotli` and `html/css` land, report cold-build CPU and RSS deltas with `scripts/perf.sh cold` (SCORE #12, #13) and stop if either grows by more than 5%.

### db-agent (db/**)
- [ ] study `rvcas/spatter` typed select/insert/update/delete (MIT): the query API tests in `db_query` cover each shape spatter covers, with bound parameters; nothing copied unless a file is vendored with its header.
- [ ] `pkg/pg`, `pkg/kv`, `pkg/redis` for providers and session drivers (official).

### design-agent / demo-agent / lead
- [x] (6e46a80: OFL Liberation Serif Italic subset renamed Field Serif) replace `bloodstro-demo/src/assets/fonts/FieldSerifItalic.ttf` and its `astro-compare` twin (GNU FreeFont, GPLv3 with font exception): see section 5, item 1. Acceptance: no GNU-licensed file in `git ls-files`.
- [x] (design-agent: fonts + Blood look in THIRD-PARTY-NOTICES.md 6e46a80; OFL-*.txt in design/fonts, both public/fonts, cli/assets/design/fonts, src/assets/fonts/OFL.txt; code items 2-4, 6-8 belong to their owners) add the existing-code notices of section 5 to the root `THIRD-PARTY-NOTICES.md` and `OFL-*.txt` next to each shipped copy of Anton and Plex Mono.
- [~] (demo-agent: contacting outside authors is the user's decision, not an agent action; held for the user. Checked at HEAD: nothing from Blood Web or blood-html-template is in bloodstro-demo, astro-compare or bloodstro (git grep), and no GNU/FreeSerif file is tracked (git ls-files), so they stay study-only) ask the Blood Web author (ChandlerBaskins) and the `blood-html-template` author for a license if we want those designs. Until then they stay study-only.

## 4. Draft THIRD-PARTY-NOTICES.md sections

Paste a section into the root `THIRD-PARTY-NOTICES.md` in the commit that adopts the project. Where a license text is long (Apache-2.0), keep the full text once at the end of the file.

### arch-fan/blood-brotli — MIT License (with Brotli Authors MIT notice)
```
## blood-brotli — MIT License
Bloodstro uses the Brotli encoder from blood-brotli (extras/src/compress.blood and its dependency `brotli_encode`).
- Source: https://github.com/arch-fan/blood-brotli
- Copyright (c) 2026 Vortex Dimensión Digital
- License: MIT (text below)

The encoder follows the design of the Brotli Authors' encoder, partly through Dropbox's translation of it
to Rust, and its static dictionary table comes from the format specification (RFC 7932).
- Copyright (c) 2009, 2010, 2013-2016 by the Brotli Authors
- License: MIT (text below)
- Source: https://github.com/google/brotli

<full MIT text with each copyright line above>
```
Obligation: keep both copyright lines and the MIT text. The Dropbox rust-brotli chain is mentioned by the upstream but not licensed in its repo; before vendoring (rather than depending) confirm Dropbox's license (BSD-3-Clause and MIT dual) and add it.

### adonm/blood-woff — Apache License 2.0
```
## blood-woff — Apache License 2.0
Bloodstro uses blood-woff to read WOFF and WOFF2 web fonts (font metrics for fallback faces).
- Source: https://github.com/adonm/blood-woff (v0.1.0)
- Copyright: adonm and blood-woff contributors (the upstream LICENSE leaves the appendix placeholder
  "Copyright [yyyy] [name of copyright owner]" unfilled; confirm the holder with the author before release)
- License: Apache License, Version 2.0
Changes made by Bloodstro: <none, or list modified files>
```
Obligations (Apache-2.0 section 4): ship the license text, keep copyright, patent and attribution notices, mark modified files, and carry over any upstream NOTICE file (none exists in the repo today).

### adonm/blood-html and adonm/blood-css — Apache License 2.0
```
## blood-html and blood-css — Apache License 2.0
Bloodstro uses blood-html (WHATWG HTML5 parser, `pkg/html`) and blood-css (CSS parser and Selectors Level 4
matcher, `pkg/css`) to remove unused CSS rules at build time.
- Source: https://github.com/adonm/blood-web, https://github.com/adonm/blood-html, https://github.com/adonm/blood-css
- Copyright: adonm and blood-web contributors (upstream appendix placeholder unfilled; confirm)
- License: Apache License, Version 2.0
- Third-party data inside: the HTML named-character-reference table (WHATWG HTML Standard data) and
  html5lib-tests expectations used by upstream tests only (MIT, not shipped)
Changes made by Bloodstro: <list>
```

### adonm/blood-js — Apache License 2.0 (only if the spike is adopted)
Same wording as above, with "`pkg/js` ES2025 bytecode VM". Add the Test262 note only if test files are shipped (they are not).

### phall1/blastro — MIT License (idea only; notice only if code is copied)
```
## Blastro — MIT License
The single-module island dispatch (`browser_code` in packages/cli/plan.blood) informed islands/patches/platform-one-wasm.py.
- Source: https://github.com/phall1/blastro
- Copyright (c) 2026 Patrick Hall
- License: MIT (text below)
```
Obligation: only if lines are copied. Ideas alone need no notice; credit anyway because the user's rule is to credit.

### PhrolovaMoe/fasttp — MIT License (when code is ported)
```
## fasttp — MIT License
rt/src/fastpath.blood adapts the request-head parser (head.blood) and response buffer handling of fasttp.
- Source: https://github.com/PhrolovaMoe/fasttp
- Copyright (c) 2026 Phrolova
- License: MIT (text below)
- fasttp's vendor/tls is a modified copy of Blood's tls package (Copyright (c) 2026 Anomaly, MIT); Bloodstro does not use it.
```

### saadel/blood-react-compiler — MIT License (when the TSX parser is ported)
```
## blood-react-compiler — MIT License
cli/src/tsx.blood is a port of the lexer and parser of blood-react-compiler.
- Source: https://github.com/saadel/blood-react-compiler
- Copyright (c) 2026 Saad El
- License: MIT (text below)
```

### DavideCarvalho/artery — MIT License (when multipart is ported)
```
## Artery — MIT License
rt/src/actions.blood's multipart reader is adapted from packages/artery-http/multipart.blood.
- Source: https://github.com/DavideCarvalho/artery
- Copyright (c) 2026 Davide Carvalho
- License: MIT (text below)
```
If `artery-session` code is ever taken, also add AdonisJS (`@adonisjs/session`, MIT, copyright holders named in that package's LICENSE) because Artery says the module is a port of it. Do not take anything from `content/guide/` or the bundled fonts in `artery-telescope-ui/fonts.blood` (OFL fonts; separate notices).

## 5. Audit of existing Bloodstro code: what needs a notice or action

Checked: `git ls-files` for fonts, images, wasm, minified JS and vendored dirs; grep of headers and comments for "port of", "derived from", "vendored", "byte for byte"; comparison of `bloodstro/editor/syntaxes` with `_ref/blood/editors`. Current root `THIRD-PARTY-NOTICES.md` has only the Blood entry.

| # | Item | What it is | License | State | Action |
|---|---|---|---|---|---|
| 1 | `bloodstro-demo/src/assets/fonts/FieldSerifItalic.ttf`, `astro-compare/src/assets/fonts/FieldSerifItalic.ttf` (README: "GNU FreeFont FreeSerif Italic (GPLv3 with the font exception), subset ... with fontTools") | Demo font used by `/fonts` and `bloodstro/conformance/areas/demo_fonts.py` | **GPLv3 + font exception (GNU)** | **License blocker under the user's rule.** Tracked in git (also in `bench/work/` copies, which are not tracked) | Replace with an OFL/Apache/MIT italic serif (for example IBM Plex Serif Italic, OFL, or Source Serif 4 Italic, OFL) and update the README, `fonts.bstro`, `demo_fonts.py` goldens and the Astro twin together. Then `git rm` the TTF. Needs design-agent or demo-agent; lead decides the font |
| 2 | `bloodstro/islands/vendor/partytown/**`, `partytown-snippet.js`, `partytown.LICENSE` | `@qwik.dev/partytown@1.0.6` `lib/`, byte for byte | MIT, "Copyright (c) 2021 Builder.io" | LICENSE file present in the vendor dir, missing from root notices | Add notice entry (platform-agent) |
| 3 | `bloodstro/islands/vendor/alpine.min.js` | `alpinejs@3.17.6` `dist/cdn.min.js`, byte for byte | MIT, Alpine.js (Caleb Porzio and contributors) | **No LICENSE file in the vendor dir**, and the minified file carries no header | Add `alpine.LICENSE` with the upstream text and a root entry; the copyright line must be copied from the npm package's LICENSE (not verified here: no network install done) |
| 4 | `bloodstro/editor/syntaxes/blood.tmLanguage.json`, `blood-language-configuration.json`, `language-configuration.json` | `cmp` shows `blood.tmLanguage.json` is **identical** to `_ref/blood/editors/textmate/blood.tmLanguage.json`; language configuration also identical | MIT, "Copyright (c) 2026 Anomaly" | `bloodstro/editor/LICENSE` says Anomaly MIT, but root notices do not list it | Add notice entry: editor syntax from anomalyco/blood `editors/textmate` |
| 5 | Fonts `design/fonts/*.woff2`, copies in `bloodstro-demo/public/fonts`, `astro-compare/public/fonts`, `bloodstro/cli/assets/design/fonts` | Anton (OFL, "Copyright 2020 The Anton Project Authors") and `bsmono-*` (IBM Plex Mono, OFL, IBM Corp., renamed subset) | SIL OFL 1.1 | OFL text exists only in `design/fonts/OFL-*.txt`; the shipped copies in `public/` and the CLI assets have no license text next to them | Ship `OFL-Anton.txt` and `OFL-IBMPlexMono.txt` with every distributed copy (the CLI assets are embedded in the `bloodstro` binary: print them in `bloodstro --licenses` or the docs). Check the reserved font name "Plex" is not used for the renamed subset |
| 6 | Astro ports: `rt/src/actions.blood`, `rt/src/gate.blood` (memory cache provider), `rt/src/forwarded.blood`, `extras/src/env.blood` and `rt/src/x_env.blood`, `extras/src/i18n.blood` and `rt/src/x_i18n.blood`, `db/src/migrate.blood` (`@astrojs/db`), `extras/src/fonts.blood` (Astro fonts and capsize metrics), `content/src/feeds.blood` (`@astrojs/rss`, `@astrojs/sitemap` shape), `extras/assets/bs-router.js` (Astro `<ClientRouter />` behavior), transition animations, `content/src/mdoc.blood` (Markdoc output) | Logic ported from Astro 7.5.3 and its integrations; headers say "a port of" | Astro: MIT, "Copyright (c) 2021 Fred K. Schott" (verified in `astro-compare/node_modules/astro/LICENSE`) | Not credited in root notices | One Astro entry listing the packages ported from. For Markdoc add Stripe's MIT notice if code or tag semantics were transcribed (check `mdoc.blood` against `@markdoc/markdoc`), and capsize (MIT, SEEK) for the font metrics formulas |
| 7 | `content/src/highlight.blood` theme palettes (`github-dark`, `github-light`, `dracula`, `nord`, `one-dark-pro`, `vitesse-dark`, `monokai`) | Color tables equal to the Shiki bundled themes (for example Dracula `#282a36 #f8f8f2 #bd93f9`, Nord `#2e3440 #d8dee9`) | The named themes are MIT-licensed upstream (Dracula Theme, Nord, One Dark Pro, Vitesse, GitHub VS Code themes); Monokai is the VS Code built-in | Not credited | Add one entry crediting Shiki (MIT) and the theme authors; check each theme repo's copyright line when writing it |
| 8 | `extras/src/imgwebp.blood` | Lossy VP8 key-frame encoder; header says it uses "libwebp's forward DCT/WHT" and the VP8 tables of RFC 6386 | libwebp: BSD-3-Clause, "Copyright (c) 2010, Google Inc."; RFC 6386 code is under the IETF Trust BSD-style license | Not credited | Add an entry for libwebp and RFC 6386. If the constants were copied rather than re-derived, include the BSD-3-Clause text |
| 9 | `extras/src/compress.blood` brotli encoder, `pkg/brotli` use | Own encoder; no dictionary table copied (no `DICT` in the file). Decoder dictionary comes from `pkg/brotli` | Blood's notice already covers the dictionary | OK today | No action. If `blood-brotli` replaces it, section 4 applies |
| 10 | `extras/src/imgavif.blood`, `cli/src/tailwind.blood`, `cli/src/fwbundle.blood` | Shell out to `avifenc`, the Tailwind standalone binary and esbuild, nothing vendored | n/a | OK | None, but do not vendor those binaries without their licenses (Tailwind MIT, esbuild MIT, libavif BSD-2-Clause, aom BSD-2-Clause plus patent grant) |
| 11 | `rt/src/x_*.blood` | Generated copies of our own code (`check-extras-sync.sh`) | Ours | OK | None |
| 12 | `bloodstro-demo/src/assets/gallery/*.png`, `design/img/*.svg`, `design/brand/*` | Generated by our `design/gen_*.py` scripts | Ours | OK | None |
| 13 | `bloodstro/islands/vendor/bs-toolbar.js` | Ours (dev toolbar, header comment says so) | Ours | OK | None |
| 14 | `bench/tools/oha` | Load generator binary | MIT upstream | Not tracked by git (`git ls-files bench/tools` is empty) | None; do not commit it |
| 15 | `bloodstro/.blood/pkgs/**` | Blood package store (brotli, tls, yaml, ...) | Blood MIT | Gitignored (`.blood/`) | None |

No GPL, LGPL or AGPL **code** was found in the tree. The only GNU-licensed artifact is item 1.

## 6. Order of work by payoff

1. Replace `FieldSerifItalic.ttf` (blocker, small).
2. Root notices for items 2 to 8 of section 5 (small, removes the credit gap).
3. `blood-brotli` for the encoder (SCORE #7, #11 and `--compile` size).
4. `blood-woff` for fonts (a finished PARITY line without writing a decoder).
5. `blood-html` + `blood-css` for unused-CSS removal (SCORE #9, needs the 0.0.21+ check).
6. TSX parser port and `adonm/js` spike (removes optional Node and esbuild shell-outs).
7. fasttp ideas only after a profile says the HTTP head is hot.
