# Agent roster (lead keeps this current)

Machine: 16 cores, 32 GB. bsrun has 6 slots, BLOOD_JOBS=2, BLOOD_CACHE_MAX_GB=40. Every agent: private CONF_RUN_ID, private BLOODSTRO_STORE, own ports, pathspec commits, `git push origin master:main` after each verified step.

## Streams

| Stream | Goal | Gap |
|---|---|---|
| A. Parity 100/100 | every PARITY_PLAN.md row [x] with an Astro-checked test | #46 |
| B. Bench | Bun 1.5 AOT variants, tuned-Astro track, final.sh both tracks | #44, #45 |
| C. Quality | independent review of recent commits, parity-claim audit | #47, #48 |
| D. Release | docs from code, visual-phase readiness (Playwright installed, BS_VISUAL dry run of one area) | #49, #50 |

## Agents

| Agent | Stream | Rows / scope | Ports | CONF_PORT_OFFSET |
|---|---|---|---|---|
| rt | A | PARITY 10, 60, 68, 69, 72, 83, 169 | 4400-4409 | 0 |
| compiler | A | PARITY 25, 75, 78, 84, 85, 86, 136, 138 | 4410-4419 | 3000 |
| content | A | PARITY 36, 39, 40, 93, 95, 96, 97, 158, 159, 160, 164 | 4420-4429 | 6000 |
| build | A | PARITY 43, 102, 103, 105, 131; #32 patched-blood feasibility | 4430-4439 | 9000 |
| demo | A | PARITY 180; twin pages for every feature | 4440-4449 | 6000/9000 |
| platform | A | PARITY 45, 47, 82, 144, 145, 146, 149, 165 | 4450-4459 | 0/3000 |
| perf | B | A6 Bun AOT, tuned Astro, final.sh tracks | 4500-4529 | n/a |
| review-runtime | C | review rt/, db/, extras/, security | read-only + tests | 0 |
| review-build | C | review cli/ (gen, codegen, css*, islands, build, dev) | read-only + tests | 3000 |
| parity-audit | C | verify every [x] row has a real Astro-compared test | read-only + tests | 6000 |
| docs | D | docs/guides/parity.md and README from code (PARITY 50, 107) | none | n/a |
| visual-prep | D | Playwright + Chromium in islands/.venv; BS_VISUAL=1 on one area only | 4480-4489 | 9000 |

Lead only: idle-machine bench/final.sh, full conformance, SCOREBOARD, user reports.

## Limits learned
- 2026-12-25: with 15 Kiro sessions at once the provider answered "sending requests faster than your rate limit allows" (review-runtime-2 failed at start). Keep at most 12 concurrent agents; queue the rest. review-runtime-2's scope went to security-agent.
- 2026-12-25 later: review-build-2 hit the same limit at 12 sessions (after committing a15a3b8). New cap: 10. Queue (start when a slot frees, in this order): review-build-3 (gen.blood, codegen, islands/jsbundle, build/dev, storegc/distprune, project/integrations, islands/**, conformance harness; the CSS files are done: 8b78680, a15a3b8).
- HEAD did not parse twice today (codegen hunks landing out of order: 1381329, fixed 5bd24b2). Every agent must build the CLI from its own commit before pushing.
- 2026-12-25: security-agent and docs-agent hit the rate limit at 9-10 sessions. New cap: 8.
- 2026-12-25: compiler-agent parity failed on the limit with 8 running (rows 136, 138, 84, 85 done). The limit is a shared request rate, not a session count: New cap 6. Queue order: 1. security-agent (#55) STARTED as security-agent (2), 2. compiler-agent parity (continue: rows 75, 86, 25/78 and its round 6 rows), 3. docs-agent (from the notices checker), 4. review-build-3.
- 2026-12-25: rt-agent parity also failed on the limit (WIP in the tree: rt_fetch step handlers, rt_server, rt_stream). Queued after compiler: 2b. rt-agent parity (continue). Also queued: 5. size-headroom (compare+compiler: folder margin over Astro is only 599 B at c540351; win back several KB without losing per-page margins).
