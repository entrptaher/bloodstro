# Bloodstro tracker

Generated 2026-12-24 10:59 UTC at fb4140b. Regenerate: `python3 ops/tracker.py`.

## Plan: 85 done, 37 partial, 18 open of 140

| section | done | partial | open |
|---|---|---|---|
| runtime | 11 | 1 | 0 |
| compiler | 7 | 1 | 0 |
| content | 4 | 3 | 0 |
| build + CLI | 2 | 1 | 2 |
| after all | 0 | 0 | 2 |
| round 3: rt | 11 | 3 | 1 |
| round 3: compiler | 5 | 7 | 0 |
| round 3: content | 5 | 6 | 0 |
| round 3: build | 2 | 0 | 4 |
| round 3: platform | 5 | 2 | 0 |
| round 3: demo | 11 | 0 | 1 |
| round 4: compiler | 3 | 1 | 1 |
| round 5: build | 0 | 0 | 3 |
| round 5: platform | 4 | 3 | 0 |
| round 5: content | 3 | 5 | 0 |
| round 5: rt | 2 | 1 | 0 |
| round 5: compiler | 3 | 0 | 0 |
| round 5: demo | 2 | 0 | 1 |
| round 5: db | 5 | 3 | 3 |

## Scoreboard (live referee: /compare/score)

| # | metric | Astro | Bloodstro | result |
|---|---|---|---|---|
| 1 | SSR page req/s, 3 cores, keep-alive | 1,231 req/s | 1,721 req/s | bloodstro |
| 2 | SSR p99 latency | 161.3 ms | 45.9 ms | bloodstro |
| 3 | static/prerendered asset req/s | not measured | not measured | none |
| 4 | server RSS idle / under load | 142 MB / 343 MB | 6.4 MB / 6.9 MB | bloodstro |
| 5 | server cold start to first 200 | 0.24 s | 0.011 s | bloodstro |
| 6 | deploy artifact | 127.2 MB / 10,282 files | 2.4 MB / 32 files | bloodstro |
| 7 | script shipped per page (brotli, typical / home / all) | 5.6 KB / 5.9 KB / 101.7 KB | 5.8 KB / 10.9 KB / 122.2 KB | astro |
| 8 | requests per page (median / all) | 3 / 56 | 5 / 98 | astro |
| 9 | CSS per page (brotli) | 9.5 KB (9,531 B) | 9.5 KB (9,493 B) | bloodstro |
| 10 | HTML per page (brotli) | 2.6 KB (2,628 B) | 2.5 KB (2,520 B) | bloodstro |
| 11 | static output folder | 1137.0 KB, 108 files | 1912.3 KB, 330 files (1398.0 KB without .br/.gz copies) | astro |
| 12 | cold build wall | 2.81 s | 13.25 s | astro |
| 13 | cold build peak RAM | 450 MB | 939 MB | astro |
| 14 | warm one-page edit rebuild | 2.24 s | 0.87 s | bloodstro |
| 15 | dev server start / HMR CSS swap | 3.29 s / 0.53 s | 11.81 s / 0.003 s | split |
| 16 | Lighthouse perf / a11y / best practices / SEO | 100 | 100 | tie |
| 17 | feature parity rows (PARITY_PLAN.md) | definition | 84 ticked / 37 [~] / 19 open of 140 | open |
| 18 | demo parity checks | definition | 99/103 checks, 23/26 rows green | open |
| 19 | integrations ecosystem (integrations-audit.md) | definition | not measured | none |

## Agents: last progress line

- **build**: SCORE #13: cold build peak RSS 705 MB (unchanged); Astro 634 MB on the same site. Tried: BLOOD_JOBS/THREADS/QUERY_CACHE/WORKERS, no package tests (no effect: tests are not staged), separate site/islands processes (peak i
- **compare**: | best-Astro referee | done (39b37d3) | score.py METRICS: best Astro variant per row from final.json (site keys astro*, ssr variants, optional best_astro override), Node column kept; score_test.py 11/11; demo_compare 9/9
- **compiler**: 10:54 2dd3ba7 import_raw/slots.render string bug fixed
- **content**: 10:54 3685ce1 #22 md images build-time (patch for compiler); proof ONLY=content_images 9/9 with patch; test.sh 481+215
- **db**: - SCORE #19 (db perf, shared machine, 10k-row table, median of 5, `bash bloodstro/db/bench/run.sh`): bloodstro.db vs @astrojs/db client stack (libSQL+drizzle, same file, both WAL/synchronous=NORMAL). open 1046 vs 7969 us
- **demo**: - Next: Tailwind + React client:only demo pages.
- **design**: - SCORE #9 (CSS per page, brotli, design/scripts/cssweight.py, shared machine, 98-100 built pages): before 9.2 KB median (Astro twin 9.3) -> monolith cleanup (dead drip/mask rules, --hdrip, old living drips) + split into
- **perf**: SCORE #4 note: compiled app copies the archive into each worker heap: idle RSS 3 workers+sup 53 MB vs 40 MB. Needs lazy bodies (offset into the mmap, assets.blood Variant change) to stay < 15 MB per process.
- **platform**: - script weight, steps 2-3 (3601ef8 inline loader mechanism + gen patch script, 2a6936e lean loader -46 B br). Same private compare run with the inline patch: typical page 5741 -> 5654 B br (Astro 5560), / 10821 (5868), 
- **rt**: 10:35 8c417fa redirect pages + header parity | rt_redirect_pages 5/5, rt_headers 12/12 vs Astro; e2e 211/213 (2 old expectations, build-agent) | next: wait for gen 04/05/06, post 07

## Open requests by recipient (REQUESTS.md lines without DONE)

compiler-agent: 26, core-fix: 24, demo-agent: 11, lead: 10, build-agent: 10, rt-agent: 8, platform-agent: 7, all: 5, content-agent: 4, design-agent: 4, bench: 3, db-agent: 3, perf-agent: 3, conformance: 1, weight: 1, compare-agent: 1

## Machine

- load 3.64 3.95 4.13 on 6 cores; RAM available 6354 MB; swap used 3073 MB
- disk 51 GB used of 95 GB (54%)
- caches: /home/ubuntu/.cache/bloodstro/store: 3.2G /home/ubuntu/.cache/blood: 7.0G
- largest agent workspaces: /home/ubuntu/.cache/bs-demo: 1.1G /home/ubuntu/.cache/bs-content: 1.8G /home/ubuntu/.cache/bs-platform: 2.1G /home/ubuntu/.cache/bs-compiler: 2.7G /home/ubuntu/.cache/bs-db: 2.8G /home/ubuntu/.cache/bs-build: 3.2G

## Recent commits

```
fb4140b build: scoreboard #15/#12/#13 requests
c661c15 db: prepared-statement cache for builder queries, bench vs @astrojs/db (bench/run.sh), build.sh workspace no longer shared with an agent's private one
6be9cbd compiler: requests
2dd3ba7 compiler: slots.render rewrite skips string literals (import_raw text containing slots.render stays as written)
7078d79 demo: build.sh skips the /compare snapshot refresh outside a git checkout (exported tree, demo_clean broke since 9706c2c)
369a418 content: #22 requests
3685ce1 content: build-time Markdown images (imgmd.resolve_page_images, lexical .. paths) + gen.blood patch for compiler-agent + conformance: server-output .md image served with src/assets removed (passes with the patch)
55afb34 build: static builds write no .br/.gz copies by default like Astro (--precompress or BLOODSTRO_PRECOMPRESS=1 opts in; server builds keep them, the bloodstro server serves them) - demo static folder 5.94 MB/435 files -> 4.93 MB/161 files (Astro 5.22 MB/145), no-change rebuild 3.7 s -> 1.2 s (shared machine)
094f42f build: request done (8c417fa parity)
8a48124 build: Astro parity after rt 8c417fa: e2e expects Cache-Control public, max-age=0 (no must-revalidate) and the redirect canonical (absolute once gen patch 06 lands); post.blood skips redirect pages (rt patch 07); transport probes send Host: localhost (preview host check, like security) - test.sh 476 unit + 215 e2e, http 69/69, security 110/110
ede1793 demo+twin: per-page CSS split (design-agent's design/patches/css_split.py, SCORE #9): global.css core + feature files, imports on ~38 files per twin
b414f3d perf: supervisor cold-start patch
c4835fe compiler: requests
e633984 compiler: tick check options
c1de3f5 compiler: bloodstro check --watch, --minimumFailingSeverity, --output json (cli/src/diag.blood) + conformance compiler_check
```
