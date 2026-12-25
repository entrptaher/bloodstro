# Bloodstro scoreboard: win every row against Astro 7.5.3

Live referee: `/compare/score` on both demo twins and `_work/score.json` (compare-agent, generated from measured data at each snapshot) supersede the "now" column below.

Rule: every row must end with Bloodstro better than the BEST Astro variant (Node, Bun-built, Bun runtime, `bun build --compile --aot` machine-code AOT, Bun static serving; see `bench/final.sh`, plus a separately tuned Astro track). A row is only "won" for final reporting with a measurement from the final idle-machine benchmark or a conformance check.

Status note (2026-12-25, lead): the final idle-machine benchmark and the Bun 1.5.0 `--compile --aot` + tuned-Astro tracks have **not** been run yet. Load/build numbers below are the last recorded non-idle measurements (2026-12-23, Astro = Node single variant) and are **provisional**; static/size rows 7–11 are from the 2026-12-25 referee snapshot. Parity count is live from `PARITY_PLAN.md` on master.

| # | metric (same Field Notes site) | Astro | Bloodstro now | target | owner |
|---|---|---|---|---|---|
| 1 | SSR page req/s, 3 cores, keep-alive | 1,231 req/s (Node, 12-23) | 1,721 req/s (single variant, 12-23; earlier 3-worker run saw ~21,500 on a shared machine) | beat BEST Astro variant, >= 30,000 | perf + rt |
| 2 | SSR p99 latency | 161.3 ms (Node, 12-23) | 45.9 ms (12-23; earlier 3-worker run saw 4.0–5.2 ms) | < 5 ms and below BEST Astro | perf + rt |
| 3 | static/prerendered asset req/s | not measured | not measured | >= 80,000, p99 < 2 ms | perf |
| 4 | server RSS idle / under load | 142 MB / 343 MB (12-23) | 6.4 MB / 6.9 MB (12-23) | < 15 MB, below BEST Astro | perf |
| 5 | server cold start to first 200 | 0.24 s (12-23) | 0.011 s (12-23) | < 10 ms, below BEST Astro | perf |
| 6 | deploy artifact | 127.2 MB / 10,282 files (12-23) | 2.4 MB / 32 files (12-23) | ONE file, smaller than Bun-compiled Astro | perf + build |
| 7 | script shipped per page (brotli, typical / home / all) | 5.6 KB / 5.9 KB / 107.8 KB | 3.0 KB / 6.3 KB / 71.6 KB (referee 12-25) | below Astro on every page | platform |
| 8 | requests per page (median / all) | 4 / 83 | 4 / 71 (referee 12-25) | below Astro on median and all | platform |
| 9 | CSS per page (brotli) | 5.9 KB (5,904 B) | 4.5 KB (4,545 B) (referee 12-25) | stay below Astro | compiler + content |
| 10 | HTML per page (brotli) | 2.7 KB (2,726 B) | 2.6 KB (2,571 B) (referee 12-25) | stay below Astro | compiler |
| 11 | static output folder | 1209.8 KB, 126 files | 1224.6 KB, 137 files (1224.6 KB without .br/.gz copies) (referee 12-25) | below Astro (fewer/smaller files, not just net bytes) | build |
| 12 | cold build wall | 2.81 s (12-23) | 13.25 s recorded in score.json (12-23; later WIP unverified) | below Astro (2.81 s) | build + compiler |
| 13 | cold build peak RAM | 450 MB (12-23) | 939 MB recorded in score.json (12-23) | < 450 MB (below BEST Astro) | build |
| 14 | warm one-page edit rebuild | 2.24 s (12-23) | 0.87 s (12-23) | < 0.5 s and below Astro | compiler + build |
| 15 | dev server start / HMR CSS swap | 3.29 s / 0.53 s (12-23) | 11.81 s / 0.003 s (12-23) | beat Astro on both | build |
| 16 | Lighthouse perf / a11y / best practices / SEO | 100 (12-23) | 100 (12-23) | 100 on all, every page | design + demo |
| 17 | feature parity rows (`PARITY_PLAN.md`) | definition | 146 ticked / 10 [~] / 5 open of 161 (HEAD 12-25) | 100% proven rows (or user-approved N/A), [~] and [ ] at zero | all owners + lead |
| 18 | demo parity checks | definition | 111/111 checks, 27/27 rows green (score.json 12-24) | keep 100% on HEAD | demo + all owners |
| 19 | integrations ecosystem (`integrations-audit.md`) | definition | audit in `_work/integrations-audit.md`; platform agent verifying | every feasible integration shipped and tested | platform + content |
