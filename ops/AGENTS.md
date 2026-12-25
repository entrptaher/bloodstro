# Agent roster (LEAD ONLY edits this file, PARITY_PLAN.md, REQUESTS.md and ops/ZERO-GAPS.md)

## Operating model since 2026-12-25 05:45 UTC (user decision: recreate agents on the current model, Qoder `kmodel`)

Kiro subagents were stopped (shared rate limits, broken HEAD `33de9c7` from mixed pathspec commits, heavy ticket churn).
Their uncommitted work is parked on branch `wip/kiro-park-20261225` (read hunks via `git show` / `git diff`, never merge blindly).

Rules that produce results:
1. **Every subagent works in its own git worktree** (branch from master HEAD), with its own `BS_WS`, `BLOODSTRO_STORE`, `E2E_TMP`, `CONF_RUN_ID` via `source ops/wt-setup.sh <agent-name>`. Never set `XDG_CACHE_HOME` (breaks Blood provenance receipts).
2. **Subagents never push to or commit on `master`/`main`.** They commit on their worktree branch, push their branch to `origin` as backup, and report in `ops/results/<agent>.md`.
3. **Lead is the merge gate.** Lead merges branches into `master` one at a time, resolves conflicts, runs `test.sh` + affected conformance (`CONF_FW=HEAD`) from merged HEAD, ticks `PARITY_PLAN.md` rows from `ops/results/<agent>.md`, and only then pushes `origin master:main`. Broken code never lands on master again.
4. **No shared markdown churn.** Agents do NOT edit `PARITY_PLAN.md`, `REQUESTS.md`, `ops/ZERO-GAPS.md`, `ops/AGENTS.md`, `SCOREBOARD.md` or `STATUS.md` in branches. Cross-file patches needed from another owner go in `ops/results/<agent>.md` as ready-to-apply diffs/scripts.
5. **Proof or it didn't happen.** A parity row is reported done only with a conformance check that runs against real Astro 7.5.3 (or cites exact Astro source/doc value where Astro cannot run it). Browser checks (Chromium) are written to skip cleanly unless `BS_VISUAL=1` and run in the lead's visual phase. No `[x]` self-consistency-only claims.
6. **Machine discipline.** Every blood build/test/e2e/conformance command runs through `/data/workspace/dev/_work/bin/bsrun`. One heavy command at a time per agent. Never `pkill -f`; kill only your own PIDs. Never `blood cache prune`/`clean` or touch `~/.cache/blood`. Do not build the Blood compiler (`_ref/blood`) binary except in a lead-announced idle window. Conformance `CONF_PORT_OFFSET` in {0, 3000, 6000, 9000}, obey the preflight busy-port check. Never leave background servers running.
7. **Reuse & licenses.** Prefer proven permissive Blood code (see `ops/reports/reuse-plan.md`, `_ref/`). MIT/Apache/BSD/ISC/MPL/zlib/CC0 only, NEVER GPL/LGPL/AGPL. Keep copyright headers and add `THIRD-PARTY-NOTICES.md` entries in the same commit (only that file entry in your own section/merge-friendly edit).

## Active agents (current wave, `lead/power-clean` branch, started from `main` `e0bb417`)

Earlier waves (`rt`, `compiler`, `content`, `platform`, `build`, `perf`, `security` and the 4 verification delegates) are **done and merged** (or parked on `wip/kiro-park-20261225`); do not treat their stale rows or worktrees as running owners. Max **3 concurrent T3 delegates** (`bsrun` has 3 machine-wide build slots).

| Delegate | Branch | Disjoint file scope | CONF_PORT_OFFSET |
|---|---|---|---|
| ~~`dev-fastedit`~~ (**merged** into `lead/power-clean` `a3dc0b8`: dev strings in `gen/strings/`, `--strings` loaded once per worker via `bloodstro.rt.dev_strs`, text edits skip `blood` from edit #1; port 3000 now free) | `t3/dev-strings-fastedit` | `cli/src/{gen,codegen,dev}.blood`, `rt/src/{devstr,config,ctx,server}.blood`, `conformance/areas/build_dev_fastedit.py` | 3000 (free) |
| ~~`infersize-ctx`~~ (**merged** into `main` `70f369e`: `infer_remote_size` live HTTP + redirect SSRF guard, `ctx` fields; `<Image inferSize>` template sugar dropped because widening `build_pages` caps broke user `needs` rows; port 6000 free) | `t3/infersize-ctx-fields` | `loaders/**`, `builtins.blood` IMG_SIG/inferSize | 6000 (free) |
| `docs-clean` (truthful `docs/guides/parity.md` + `docs/check.sh`; C left WIP uncommitted, lead finishing from backup patch `/data/home/.cache/bs-lead/docs-clean-wip.patch`) | `t3/docs-parity-refresh` | `bloodstro/docs/**`, `ops/results/docs-clean.md` | 9000 |
| lead (`wt-power`) | `lead/power-clean` | merge gate, `ops/AGENTS.md`, `PARITY_PLAN.md`, `SCOREBOARD.md`, private Blood staging toolchain benchmark | 0 |

## Lessons baked into operating rules (2026-12-25)

- `bsrun` defaults: `BLOOD_JOBS=2` (unless caller exports `BLOOD_JOBS`), `BLOOD_CACHE_MAX_GB=10`, CPU affinity `8-15` (8 cores) at `nice -n 15`, and skips launching while `MemAvailable < 3000` MB. It is re-entrant (`BSRUN_HELD`). Setting `BLOOD_JOBS=8` without measuring just oversubscribes cores 8–15 and inflates RSS.
- Never export `BLOOD_PKG_CACHE` to a per-agent dir: package provenance receipts and derived `k2-std` live in `~/.cache/blood`; a private empty cache forces a ~9 s / ~1 GB `k2-std` rebuild per workspace and breaks receipts. Never set `XDG_CACHE_HOME` in normal test envs (private `HOME` toolchains from `deploy-blood-staging.sh` are self-contained and set their own store paths).
- Before running router/transition conformance after editing `extras/assets/bs-router.js`, rebuild the gitignored minified bundle: `bsrun bash bloodstro/extras/scripts/build-assets.sh`. Always test a freshly built CLI from the exact merged HEAD (`bsrun bash bloodstro/cli/scripts/build.sh`); stale `cli/out/bloodstro` binaries cause misleading failures. Symlink `bloodstro/islands/.venv` in clean worktrees so browser tests use the flock/RSS-guarded interpreter.
- Partial `ONLY=` runs write `bloodstro/conformance/out/RESULTS.md` (every run overwrites it) — copy it aside immediately. `record()` area labels may differ from module filenames (`transport` -> `http`, `urls` -> `404`/`base`/`redirects`/etc., `data` -> `static-paths`).
- `compare/build.sh` resolves its workspace from the script path (`wt-power`), but `demo_compare.py` resolves `DEV` from `BS_DEMO_SRC` (default `/home/ubuntu/dev` -> main checkout, whose gitignored `extras/assets/dist/bs-router.min.js` may be stale!). Always export `BS_DEMO_SRC=$PWD` and pass the same `BS_COMPARE_WS` to both `compare/build.sh` and the `demo_compare` run so weights and assets match.
- Ticking `PARITY_PLAN.md` rows changes `demo_compare`'s parity count: regenerate `src/data/compare` via `bsrun bash bloodstro-demo/scripts/compare/build.sh <private-ws>` and update `SCOREBOARD.md` value columns only (never row numbers or metric/target/owner cells), then verify `ONLY=demo_compare` 9/9 green before pushing.
- Blood v0.0.19 capabilities often missed: `blood build --dev` uses `-O0` and in-process `libLLVM` by default (`BLOOD_DEV_CC=clang` opts out to external clang); `--no-fallback` is a dev-only flag; `blood build --emit dylib --dylib --state-type ...` builds shared libraries; `BLOOD_JOBS` bounds parallel workers. Side-by-side custom compilers must be built/deployed with `agent/blood-build.sh` + `agent/deploy-blood-staging.sh` (`BS_IDLE_WINDOW=1` only) into private `~/.cache/bs-build/` paths — never overwrite `~/.blood` or `_ref/blood`.

## Lead
- Idle-machine `bench/final.sh` (stock + tuned tracks), visual phase (`BS_VISUAL=1`, see `ops/VISUAL.md`), partitioned conformance, `SCOREBOARD.md` and user reports.
