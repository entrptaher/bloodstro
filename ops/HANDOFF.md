# Handoff: Bloodstro moves to instabox-dev-1 (2026-12-24 16:10 UTC)

Read this first, then `RESUME.md` (agent rules), `ops/RESUME-LEAD.md` (lead procedures), `SCOREBOARD.md`, `PARITY_PLAN.md` and `REQUESTS.md`.

## What the project is

Bloodstro is an Astro 7.5.3 clone written in Blood (toolchain blood 0.0.19). The user's goal: win every `SCOREBOARD.md` row against the **best** Astro variant (Node, Bun build, Bun runtime, `bun build --compile`, Bun static), with full feature parity. Repo `github.com/entrptaher/bloodstro`. Local branch `master` is pushed to `main` (`git push origin master:main`).

## Where things are on this machine

| What | Where |
|---|---|
| Repo (T3 project "bloodstro") | `/data/workspace/dev` |
| Compatibility symlinks | `/home/ubuntu -> /data/home`, `/home/ubuntu/dev -> /data/workspace/dev` (many scripts hardcode `/home/ubuntu/dev` and `~/.cache`) |
| Blood toolchain | `~/.blood` (copied; `~/.blood/bin/blood`, 0.0.19). Not on PATH: use `~/.blood/bin/blood` or `export PATH=$HOME/.blood/bin:$PATH` |
| Blood package cache | `~/.cache/blood/{pkgs,k2-std,toolchain}` (copied; 19 packages). `objs` (11 GB) was not copied; it rebuilds |
| `_ref/` study checkouts | re-cloned from `ops/ref-repos.txt` by `~/ref-clone.sh` (log `~/ref-clone.log`, ends with DONE) |
| `_work/` notes | copied (progress files, score.json, review notes). `_work/shots` and `_work/content` were not copied |
| Tools installed | wrk, brotli, hyperfine, nginx (`/usr/sbin/nginx`, service disabled), python3 PIL + fonttools, bun, node, chromium, docker |
| Kiro | `~/.local/bin/kiro-cli` 3.14.0, signed in; T3's Kiro provider was enabled in `~/.t3-instabox/.../userdata/settings.json` |

Not copied, rebuild when needed: the Bloodstro compile store (`~/.cache/bloodstro/store`, recreated by builds), the seed (`bloodstro/cli/scripts/seed.sh`), node_modules of `astro-compare/` and the framework twins (`npm ci`), each agent's `~/.cache/bs-<agent>` workspace, Bun under bs-perf (bun is installed system-wide here).

## Uncommitted work

Every agent's uncommitted edits at the moment they were stopped are restored in the working tree here (35 files, from branch `wip/snapshot-20261224-1603`). `git status` shows them. They belong to the agent that owns each path (ownership table in `RESUME.md`). Several were mid-change:
- **compiler-agent:** fixing CSS output (see "Open work" #1) and the `gen.blood` partytown/Stream items.
- **content-agent:** WebP encoder size work. It was failing on the spatter image at q84 when stopped.
- **rt-agent:** rewriting the session storage layer ("memory copy synced with one shared file").
- **platform-agent:** had applied its inline-loader and page-modules patches and was about to build the CLI.
- **db-agent:** libSQL/Hrana runtime reads. 5/5 against a real `sqld`; it was about to rerun `db_hrana` before committing.
- **perf-agent:** setting up the Astro twin's SSR copy for the Bun A3/A4 numbers.
- **demo-agent:** about to commit a fix and rerun every area on a HEAD CLI.

Check each diff before committing. Commit with pathspecs only, or via a private `GIT_INDEX_FILE` when a file has other agents' edits.

## Scoreboard now (referee `score.json` at fa5636c, plus later perf runs)

| # | Row | Astro (best measured) | Bloodstro | Result |
|---|---|---|---|---|
| 1 | SSR req/s, 3 cores | 1,231 (Node) | ~21,500 (1a6b469, shared machine; referee still shows 1,721) | Bloodstro |
| 2 | SSR p99 | 161 ms | 4.0-5.2 ms (target < 5 ms) | Bloodstro |
| 3 | static req/s | Bun 3 procs: CSS 115.6k, woff2 148.7k | 3 workers: CSS 118-120k, woff2 127-144k | not in referee yet |
| 4 | server RSS idle/load | 142 / 343 MB (Bun static 22 MB) | 6.4 / 6.9 MB | Bloodstro |
| 5 | cold start | 0.24 s (Bun static 0.022 s) | 0.011 s | Bloodstro |
| 6 | deploy artifact | 127 MB (bun --compile 162 MB) | 2.4 MB (`--compile` 10.6 MB) | Bloodstro |
| 7 | script per page | 5.6 / 5.9 / 101.7 KB | 2.2 / 7.3 / 64.6 KB | split: loses on /, /about, /search, /directives |
| 8 | requests per page | 4 / 77 | 4 / 82 | split |
| 9 | CSS per page | 5,904 B | 5,836 B | Bloodstro |
| 10 | HTML per page | 2,671 B | 2,782 B | Astro (regressed by CSS inlining) |
| 11 | static folder | 1,129 KB | 1,501 KB | Astro (207 KB repeated inline CSS + WebP 209 vs 86 KB) |
| 12 | cold build | 2.81 s | 13.25 s (old bench) | Astro |
| 13 | build peak RAM | 450 MB | 704-939 MB | Astro (Blood emits the whole program) |
| 14 | warm edit | 2.24 s | 0.17 s median in dev | Bloodstro |
| 15 | dev start / CSS HMR | 3.29 s / 0.53 s | 14.6 s cold / 0.003 s | split |
| 16 | Lighthouse | 100 | 100 | tie |
| 17 | parity plan | | 93 done / 32 partial / 15 open of 140 | open |
| 18 | demo checks | | 109/109, 27/27 rows | tie |
| 19 | integrations | | not measured | none |

Bun variants (A1-A5) are wired into `bench/final.sh` (perf-agent, bfee8ea). The referee and `bench/export.py` take the best Astro per row. Rows 1-6 and 12-15 need the final idle-machine run.

## Open work, in priority order

1. **CSS output fix (compiler-agent; it costs #8, #10 and #11).** Small modules are inlined on every page that uses them: 9 blocks, 207 KB repeated across 81 HTML files. Rule to implement: small modules used by 2 or more pages merge into the shared core file; inline only single-page modules; a page links at most core + one bundle. Measure with `bloodstro-demo/scripts/compare/build.sh` (compare-agent's referee).
2. **WebP encoder (content-agent; #11).** About 2-3.5x Astro/sharp's bytes at q80. Port the libwebp ideas (BSD-3, credit it): segments/sns, all intra predictors, loop filter, token probability updates. Target within 10% of sharp at similar PSNR.
3. **Island-heavy pages (platform-agent; #7/#8).** Apply `platform-inline-loader.py` and `platform-page-modules.py` (fast lane), merge router + page loader into one file, shrink the /search filter (4.2 KB).
4. **#1 to 30k req/s (perf-agent).** Per-process content-store cache (perf-agent's design in REQUESTS.md; it was told to build it end to end). Then re-profile. Also make codegen `compress_text` match Astro's compressHTML byte for byte (the e2e "ssr html minified" check, build-agent 2d4f50a).
5. **Generated code size (compiler-agent).** 263 KB vs the 120 KB budget. `routes.blood` is 71 KB; make it table-driven. Also have generated `build_pages` provide `Stream.Off` itself.
6. **#13 build memory (build-agent).** Blood's emit step is +525 MB regardless of the edit. Options: a framework library compiled once, or the upstream patch (b) in GAPS.md. The private Blood compiler build (`blood.drive.main`, about 5 GB) is now allowed **on this 16-core / 32 GB machine, one at a time, with other heavy jobs paused**.
7. **#15 dev start (compiler + build).** Compile on demand (first build only the requested page). 8.2 s of the 14.6 s is Blood type-checking generated code, so it also shrinks with #5.
8. **db-agent.** Apply `db/patches/gen-db-scope.py` itself (items 6, 9 and 10 wait only on it). Then item 8 (runtime PostgreSQL/libSQL reads, nearly done in the WIP) and the Redis session driver.
9. **rt-agent.** Streaming made adaptive (fast routes skip the 9 µs render-task handoff); perf-02 (unblocks `--compile` #6), perf-06 (vendored blood-brotli, -16.7% .br).
10. **Final phase (lead).** Visual phase with `BS_VISUAL=1` (Lighthouse, pixel diffs, screenshots incl. hover/light theme/islands; the theme toggle and CopyCode were never tested in a browser), then `bench/final.sh` on an idle machine with all agents paused, then update SCOREBOARD, the demo bench data and the README card.

## Decisions already made (don't reopen without the user)

- Pathspec commits only; private-index commits for files with others' edits. Push `master:main` after each step.
- gen.blood fast lane: any agent with a self-tested patch applies it under `flock /tmp/gen-blood.lock` and notifies compiler-agent. The lead may apply cross-owner one-liners.
- A library change that needs a gen/codegen change lands in the same push (two HEAD breaks today: 3886175 and the demo Stream break, fixed in 9ceaf40 and fa5636c).
- Never touch `~/.cache/blood` (no `blood cache prune`, no rm). Never `pkill -f`; kill exact PIDs.
- Disk budget: each agent keeps `~/.cache/bs-<agent>` under 2 GB.
- Browser work only in the lead's visual phase (`BS_VISUAL=1`).
- Reuse: MIT, Apache-2.0, BSD, ISC, MPL-2.0, zlib, Unicode, CC0 OK, with a `THIRD-PARTY-NOTICES.md` entry in the same commit. No GPL/LGPL/AGPL. No GPL file is tracked now (FreeSerif was replaced by OFL Liberation Serif, renamed Field Serif).
- No Blood 0.0.22 upgrade (no gain; kit in `bloodstro/cli/scripts/agent/blood-0.0.22/`).
- pkg/http is not forked (upstream ask in GAPS.md).
- Streaming stays on by default but becomes adaptive.
- Prerendered pages keep the build-time minifier (smaller HTML for #10).
- `parity.json`/`bench.json` are read at render time, not compiled in.
- Precompressed .br/.gz are off by default in static output (like Astro), on in server builds and `--compile`.
- One wasm module per page (not one site-wide module).
- Header theme toggle is an inline script; the wasm ThemeToggle stays only on /directives.
- `db verify` matches Astro (exit 1 only on data loss).
- Visual style: solid bars, deep blood palette (#6d0010/#a3001b/#3d0008), #dc1f3a only for type and stamps.

**Still waiting on the user:** whether to ask two outside authors (ChandlerBaskins' Blood Web and the `blood-html-template` author) for a license. The recommendation is not to ask, because nothing from them is used.

## Agents

The 10 implementation agents (rt, compiler, content, build, platform, demo, db, design, compare, perf) were stopped on the old machine. Their briefs are in `ops/briefs/bs-*.txt` (common rules in `bs-common.txt`). Relaunch them here with `delegate_task` (provider kiro, model default), one brief each plus this handoff and their latest `_work/progress-<agent>.md`.

Concurrency here: 16 cores / 32 GB instead of 6 / 11.6. Raise `bsrun` to 4 slots and `BLOOD_JOBS` to 2. Keep the 20 min timeout. Workspaces stay in `~/.cache/bs-<agent>/`, never `/tmp` (here `/tmp` is a 985 MB tmpfs). Port ranges per agent are in `RESUME.md`.

## Lead routine

Each reporting cycle:
1. `cp _work/progress-*.md ops/progress/`
2. `python3 ops/tracker.py`
3. `bash ops/cleanup.sh`
4. `bash ops/snapshot.sh`
5. Commit `ops/` via a private index.
6. `git push origin master:main`

Watch load, memory and disk. Report to the user in plain language, with numbers and their source.

## Update 2026-12-24 (lead, this machine)
- Latest Bun is 1.5.0 (released 2026-12-18). Installed at `~/.bun/bin/bun`; system `/usr/local/bin/bun` is still 1.4.4. The final bench must run with `BUN=$HOME/.bun/bin/bun bash bench/final.sh` so the Astro baselines use the newest Bun (A2 build, A3 runtime, A4 `--compile` and `--compile --minify --bytecode`, A5 static). Record the Bun version in the results.
- wasm-opt etc. are in `~/.local/bin`; put it on PATH for builds and the final run.
- blood prunes the shared `~/.cache/blood` itself once it passes `BLOOD_CACHE_MAX_GB` (default 10; `objs` alone is 11 GB) and that removed package trees (ansi, brotli, image...). bsrun now exports `BLOOD_CACHE_MAX_GB=40`. If builds say "cannot read safe package tree", copy the trees back (`cp -an <complete pkgs>/. ~/.cache/blood/pkgs/`) or run `blood pkg fetch` in a generated project. Export the same variable in any shell that runs blood outside bsrun.
