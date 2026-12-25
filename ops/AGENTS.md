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

## Active agents (all model `kmodel` via Qoder, `isolation: worktree`)

| Agent (branch result file) | Scope & deliverables | CONF_PORT_OFFSET | Server ports |
|---|---|---|---|
| `rt` (`ops/results/rt.md`) | rt parity rows (rounds 3/5 + round-6 U2, U6-U11, U13), security #52/#53 from parked WIP + #51 `host_gate` conformance checks. Owns `rt/**` (except `stream.blood`/`server_islands.blood` which compiler-defer may also touch -> report overlap), new `conformance/areas/rt_*.py` files | 0 (fallback 3000) | 4400-4409 |
| `compiler` (`ops/results/compiler.md`) | `slots.render` (25/78), `server:defer` with slots (75, end-to-end incl. `stream.blood`/`server_islands.blood` + codegen), row 86, open compiler rows, `?inline` audit row, round-6 U15/U21. Owns `cli/src/{parse,codegen,gen,css,front,ast,builtins}.blood` | 3000 (fallback 6000) | 4410-4419 |
| `content` (`ops/results/content.md`) | content open/partial rows (36, 39, 40, 93, 95, 96, 97, 158, 159, 160, 164 — verify what HEAD already proves), round-6 U3/U4/U5/U12, `entry.digest`/`filePath` + Image weak rows. Owns `content/**`, `loaders/**`, `extras/src/{img*,code*,font*}.blood`, `conformance/areas/content_*.py` | 6000 (fallback 9000) | 4420-4429 |
| `platform` (`ops/results/platform.md`) | platform rows 45, 47, 82, 144, 145, 146, 149, 165 + reopened framework-slots/`.vue` row + sitemap options U19 + round-6 U16/U17. Owns `cli/src/{integrations,adapters,project}.blood`, `islands/**`, platform `build_*` areas | 9000 (fallback 0) | 4450-4459 |
| `build` (`ops/results/build.md`) | Scoreboard #12 cold build wall and #13/#32 build RAM (toward Astro's <450 MB without regressing time), #32 private staging patch prep (no compiler binary build outside idle window), round-6 U1 `build.redirects`, U20 CLI flags, lead `experimental.*`/`legacy.*` decision proposal. Owns `cli/src/{main,build,islands,util,post,dev}.blood`, `cli/scripts/**`, `cli/fixtures/**` | 0 (fallback 9000) | 4430-4439 |
| `perf` (`ops/results/perf.md`) | Bun 1.5.0 `bun build --compile --aot` A6 variants (+ `--trim --minify`, recorded `--aot-order`), byte-identical check vs Node build, tuned Astro track in `bench/astro-tuned/`, `final.sh` stock+tuned tracks, real quick-mode measurements + smoke numbers. Owns `bench/**` (not `bench/results/final*.json` committed finals) | n/a | 4500-4529 |
| `security` (`ops/results/security.md`) | Gap #55: all GitHub advisories for `withastro/astro` and `@astrojs/*` tested against Bloodstro, review of uncovered code (`db/**`, image bounds, actions parser, server-island props, SSRF allowlist, body/header limits), safer defaults where behavior unchanged, `ops/SECURITY.md`. Owns `bloodstro/db/**`, `ops/SECURITY.md`, NEW `conformance/areas/security_*.py` files (and separate fix commits on `rt/` or `cli/` files only if minimal and disjoint — list every touched file in `ops/results/security.md`) | 3000 (fallback 6000) | 4460-4469 |

## Lead
- Idle-machine `bench/final.sh` (stock + tuned tracks), full visual phase (`BS_VISUAL=1`, see `ops/VISUAL.md`), full conformance, `SCOREBOARD.md` and user reports.
- `experimental.*` / `legacy.*` decision row (audit U18): propose defaults to user from build-agent's per-key analysis.
