# Bloodstro scoreboard: win every row against Astro 7.5.3

Live referee: `/compare/score` on both demo twins and `_work/score.json` (compare-agent, generated from measured data at each snapshot) supersede the "now" column below.

Rule: every row must end with Bloodstro better than the BEST Astro variant (Node, Bun-built, Bun runtime, `bun build --compile` binary, Bun static serving; see bench/final.sh) (or equal where equality is the definition, e.g. byte-identical output). A row is only "won" with a measurement from the final idle-machine benchmark or a conformance check. Owners keep their row current; the lead updates "now" from progress files.

| # | metric (same Field Notes site) | Astro | Bloodstro now | target | owner |
|---|---|---|---|---|---|
| 1 | SSR page req/s, 3 cores, keep-alive | 1,230 | ~21,500 (3 workers, 1a6b469 perf-08, shared machine) | >= 30,000 | perf-agent (+rt) |
| 2 | SSR p99 latency | 161 ms | 4.0-5.2 ms (1a6b469) | < 5 ms | perf-agent |
| 3 | static/prerendered asset req/s | (nginx/node) | not measured | >= 80,000, p99 < 2 ms | perf-agent |
| 4 | server RSS idle / under load | 142 / 343 MB | 6.4 / 7.0 MB | < 15 MB | perf-agent (won) |
| 5 | server cold start to first 200 | 0.24 s | 0.01 s | < 10 ms | perf-agent (won) |
| 6 | deploy artifact | 127 MB, many files | 2.4 MB + dist/client | ONE file (`--compile`), smallest | perf-agent + build |
| 7 | script shipped per page (brotli, typical / home / all) | 5.6 / 5.9 / 101.7 KB | 7.9 / 17.7 / 173.8 KB | below Astro on every page | platform-agent |
| 8 | requests per page (median / all) | 3 / 56 | 5 / 98 | below Astro | platform-agent |
| 9 | CSS per page (brotli) | 9.2 KB | 9.2 KB | below Astro (per-page split, unused-rule removal) | design-agent + compiler |
| 10 | HTML per page (brotli) | 5.2 KB | 4.8 KB | stay below | compiler (won, keep) |
| 11 | static output folder | 171 KB | 551 KB (incl .br/.gz copies) | below Astro (precompressed copies optional or only in --compile) | build-agent |
| 12 | cold build wall | 2.9 s | 3.4-4.3 s | below Astro | build + compiler (content data file, strings file) |
| 13 | cold build peak RAM | 450 MB | 704 MB (bd6133c: emit +525 MB, whole program) | below Astro | build-agent (investigate blood flags / process split / upstream fix) |
| 14 | warm one-page edit rebuild | 2.24 s | dev edit to served 0.17 s median, 0.24 s worst (75408fe perf.sh devedit, shared machine) | < 0.5 s | compiler (strings file) + build |
| 15 | dev server start / HMR CSS swap | measure | measure | faster than Astro dev | build-agent |
| 16 | Lighthouse perf / a11y / best practices / SEO | measure | measure | 100 on all, every page | design + demo |
| 17 | feature parity rows (PARITY_PLAN.md) | - | 51 ticked / 27 [~] / 56 open of 134 | all ticked; every [~] re-examined for a Blood path | all owners |
| 18 | demo parity checks | - | 85/91, 15/23 rows green | all green | demo + owners |
| 19 | integrations ecosystem (integrations-audit.md) | - | round 5 in progress | every feasible one shipped | all owners |
