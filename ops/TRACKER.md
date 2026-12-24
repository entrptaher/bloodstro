# Bloodstro tracker

Generated 2026-12-24 12:17 UTC at d867d5f. Regenerate: `python3 ops/tracker.py`.

## Plan: 87 done, 36 partial, 17 open of 140

| section | done | partial | open |
|---|---|---|---|
| runtime | 11 | 1 | 0 |
| compiler | 7 | 1 | 0 |
| content | 4 | 3 | 0 |
| build + CLI | 2 | 1 | 2 |
| after all | 0 | 0 | 2 |
| round 3: rt | 11 | 3 | 1 |
| round 3: compiler | 5 | 7 | 0 |
| round 3: content | 7 | 4 | 0 |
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
| round 5: db | 5 | 4 | 2 |

## Scoreboard (live referee: /compare/score)

| # | metric | Astro | Bloodstro | result |
|---|---|---|---|---|
| 1 | SSR page req/s, 3 cores, keep-alive | 1,231 req/s | 1,721 req/s | bloodstro |
| 2 | SSR p99 latency | 161.3 ms | 45.9 ms | bloodstro |
| 3 | static/prerendered asset req/s | not measured | not measured | none |
| 4 | server RSS idle / under load | 142 MB / 343 MB | 6.4 MB / 6.9 MB | bloodstro |
| 5 | server cold start to first 200 | 0.24 s | 0.011 s | bloodstro |
| 6 | deploy artifact | 127.2 MB / 10,282 files | 2.4 MB / 32 files | bloodstro |
| 7 | script shipped per page (brotli, typical / home / all) | 5.6 KB / 5.9 KB / 101.7 KB | 5.8 KB / 10.9 KB / 122.5 KB | astro |
| 8 | requests per page (median / all) | 4 / 77 | 5 / 98 | astro |
| 9 | CSS per page (brotli) | 5.9 KB (5,875 B) | 5.3 KB (5,306 B) | bloodstro |
| 10 | HTML per page (brotli) | 2.7 KB (2,652 B) | 2.5 KB (2,520 B) | bloodstro |
| 11 | static output folder | 1137.7 KB, 116 files | 1611.5 KB, 139 files (1611.5 KB without .br/.gz copies) | astro |
| 12 | cold build wall | 2.81 s | 13.25 s | astro |
| 13 | cold build peak RAM | 450 MB | 939 MB | astro |
| 14 | warm one-page edit rebuild | 2.24 s | 0.87 s | bloodstro |
| 15 | dev server start / HMR CSS swap | 3.29 s / 0.53 s | 11.81 s / 0.003 s | split |
| 16 | Lighthouse perf / a11y / best practices / SEO | 100 | 100 | tie |
| 17 | feature parity rows (PARITY_PLAN.md) | definition | 86 ticked / 36 [~] / 18 open of 140 | open |
| 18 | demo parity checks | definition | 100/103 checks, 24/26 rows green | open |
| 19 | integrations ecosystem (integrations-audit.md) | definition | not measured | none |

## Agents: last progress line

- **build**: 11:57 clean HEAD 93f3b69: build_cli 22/22, build_deploy 12/12 (allowed-hosts e0d0e28, #23 c9ceb1c verified); REQUESTS ticked
- **compare**: | codegen size: no compiled-in source text | done (see commit "read their JSON at render time") | generated `.bloodstro/gen/site/**/*.blood` of the demo: 418,668 -> 297,561 B (-121,107); /compare pages' generated files 1
- **compiler**: 12:12 05565f5 attribute order; compiler_expr 11/11
- **content**: 12:15 b9dd72c markdoc functions + table; proof ONLY=content_markdoc 13/13
- **db**: - 12:13 db item 8: Hrana client + CLI remote (db_hrana 3/3, db_hrana_cli 5/5); db_cli 11/11, db_local 5/5, unit 21/21 rerun
- **demo**: - SCORE #18: 24/26 rows -> 24/27 rows (new React+Tailwind row green; gallery red on #26). Final numbers after the rerun.
- **design**: - browser scripts gated (BS_VISUAL=1). css_prune --modules (lead's form): 5.2 -> 3.9 KB brotli median/page, max 7.2 -> 5.2; 0 bundles under 4 KB raw. No browser run.
- **perf**: BEST-ASTRO (bench commit bfee8ea): Bun 1.5.0 per-user at ~/.cache/bs-perf/bun. Dry run, tiny fixture, no load: all variants start and pass the route checks + 20/20 SSR proof tokens, except A3c. Build time only (tiny fixt
- **platform**: - SCORE #8 (requests): 5 per page (Astro 4-6 in its current dist, median 4): html, css, router, loader, one wasm module. Equal or below needs the router and the page loader in one file (rt/compiler request posted).
- **rt**: 10:35 8c417fa redirect pages + header parity | rt_redirect_pages 5/5, rt_headers 12/12 vs Astro; e2e 211/213 (2 old expectations, build-agent) | next: wait for gen 04/05/06, post 07

## Open requests by recipient (REQUESTS.md lines without DONE)

compiler-agent: 32, core-fix: 24, demo-agent: 13, rt-agent: 11, build-agent: 11, lead: 9, content-agent: 8, platform-agent: 7, all: 5, db-agent: 4, design-agent: 4, bench: 3, perf-agent: 3, compare-agent: 2, conformance: 1, weight: 1

## Machine

- load 2.91 2.85 2.95 on 6 cores; RAM available 6840 MB; swap used 2983 MB
- disk 55 GB used of 95 GB (58%)
- caches: /home/ubuntu/.cache/bloodstro/store: 3.3G /home/ubuntu/.cache/blood: 8.3G
- largest agent workspaces: /home/ubuntu/.cache/bs-demo: 1.5G /home/ubuntu/.cache/bs-content: 2.0G /home/ubuntu/.cache/bs-platform: 2.2G /home/ubuntu/.cache/bs-compiler: 2.9G /home/ubuntu/.cache/bs-db: 3.0G /home/ubuntu/.cache/bs-build: 3.9G

## Recent commits

```
d867d5f content: markdoc row + gaps
b9dd72c content: Markdoc built-in functions (equals, and, or, not, default) and the table tag; 13 goldens
741e186 db: libSQL over HTTP (Hrana) remote for push/verify/execute/shell, BLOODSTRO_DB_APP_TOKEN, DATABASE_URL alias; db_hrana, db_hrana_cli
53274ad compiler: requests
49b5696 compiler: requests
05565f5 compiler: attributes keep source order (class written where class/class:list appears, as Astro) + order-sensitive conformance case
0f71060 content: GAPS entries updated (webp/avif/exif, remote images, fonts, shiki)
de81f4c content: fonts rows updated
5b115e3 fonts: WOFF (zlib) and WOFF2 (brotli, transformed hmtx) metrics for fallbacks; downloaded providers google()/fontsource() in bloodstro.loaders.fonts (stub-tested); conformance: WOFF2 family fallback equals Astro
aa7952e perf: progress (best-Astro dry run)
5d200d3 perf: tell compare-agent the best-Astro field names
bfee8ea bench: Astro-at-its-best competitors (Bun build, Bun runtime, community adapter, bun build --compile, Bun.serve static), best-Astro scoring in export.py, NO_LOAD dry runs
b6668dd platform: request note (patches apply to HEAD)
f12d71e requests: forward compare-page structs FYI to compare-agent
2c1eba4 demo_lighthouse: audit /404.html (the 404 page with status 200) instead of a missing path, which Lighthouse scores 0 (design-agent)
```
