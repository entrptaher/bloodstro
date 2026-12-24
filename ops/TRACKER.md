# Bloodstro tracker

Generated 2026-12-24 16:00 UTC at 91f4fcf. Regenerate: `python3 ops/tracker.py`.

## Plan: 93 done, 32 partial, 15 open of 140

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
| round 3: platform | 7 | 0 | 0 |
| round 3: demo | 11 | 0 | 1 |
| round 4: compiler | 3 | 1 | 1 |
| round 5: build | 0 | 0 | 3 |
| round 5: platform | 6 | 1 | 0 |
| round 5: content | 3 | 5 | 0 |
| round 5: rt | 2 | 1 | 0 |
| round 5: compiler | 3 | 0 | 0 |
| round 5: demo | 2 | 0 | 1 |
| round 5: db | 7 | 4 | 0 |

## Scoreboard (live referee: /compare/score)

| # | metric | Astro | Bloodstro | result |
|---|---|---|---|---|
| 1 | SSR page req/s, 3 cores, keep-alive | 1,231 req/s | 1,721 req/s | bloodstro |
| 2 | SSR p99 latency | 161.3 ms | 45.9 ms | bloodstro |
| 3 | static/prerendered asset req/s | not measured | not measured | none |
| 4 | server RSS idle / under load | 142 MB / 343 MB | 6.4 MB / 6.9 MB | bloodstro |
| 5 | server cold start to first 200 | 0.24 s | 0.011 s | bloodstro |
| 6 | deploy artifact | 127.2 MB / 10,282 files | 2.4 MB / 32 files | bloodstro |
| 7 | script shipped per page (brotli, typical / home / all) | 5.6 KB / 5.9 KB / 101.7 KB | 2.2 KB / 7.3 KB / 64.6 KB | split |
| 8 | requests per page (median / all) | 4 / 77 | 4 / 82 | split |
| 9 | CSS per page (brotli) | 5.9 KB (5,904 B) | 5.8 KB (5,836 B) | bloodstro |
| 10 | HTML per page (brotli) | 2.7 KB (2,671 B) | 2.8 KB (2,782 B) | astro |
| 11 | static output folder | 1129.1 KB, 118 files | 1501.4 KB, 128 files (1501.4 KB without .br/.gz copies) | astro |
| 12 | cold build wall | 2.81 s | 13.25 s | astro |
| 13 | cold build peak RAM | 450 MB | 939 MB | astro |
| 14 | warm one-page edit rebuild | 2.24 s | 0.87 s | bloodstro |
| 15 | dev server start / HMR CSS swap | 3.29 s / 0.53 s | 11.81 s / 0.003 s | split |
| 16 | Lighthouse perf / a11y / best practices / SEO | 100 | 100 | tie |
| 17 | feature parity rows (PARITY_PLAN.md) | definition | 93 ticked / 32 [~] / 15 open of 140 | open |
| 18 | demo parity checks | definition | 109/109 checks, 27/27 rows green | tie |
| 19 | integrations ecosystem (integrations-audit.md) | definition | not measured | none |

## Agents: last progress line

- **build**: 15:34 c0c70b6 e2e unsets precompress/output env (500.html.br from a leaked BLOODSTRO_PRECOMPRESS); check options already on HEAD (16a0a72); e2e 215/216: ssr html minified red since 012bed0 (perf-01 minify_fast), reported
- **compare**: | referee regen at HEAD fa5636c | done (4b4dad0) | clean HEAD build (CLI + fresh seed from fa5636c); #7 split, #8 split (4/82 vs 4/77), #9 Bloodstro (5,836 vs 5,904 B), #10 Astro (2,782 vs 2,671 B), #11 Astro (1501 vs 11
- **compiler**: 13:04 be6d798 client env; compiler_scripts 13/13; next (lead steer): inlineStylesheets auto + union CSS prune (REQUESTS 4f36e14), then table-driven routes.blood
- **content**: 13:07 02385a4 rss demo cmp silent; gallery diff = webp encoder (0.94% @t8, 0.07% @t16, png identical); live #20 closed by demo 5ff847d
- **db**: - 15:45 tilde review: items 2,3 re-verified on clean HEAD 892ef64 (unpatched CLI): db_local 5/5, db_build 5/5, db_query 2/2, unit 23/23
- **demo**: 15:15 e8cda2c DISK: ~/.cache/bs-demo 2.8 GB -> 1.5 GB (deleted e2e, testws, perf, compare, cliws-0650, shots-tmp, fw-38b3125, fw-c38bab3; private store 284 MB, shared store and ~/.cache/blood untouched).
- **design**: - mobile header toggle selector independent of the ThemeToggle island (demo-agent replaces it with an inline script); Header.bstro untouched.
- **perf**: DISK: ~/.cache/bs-perf 2.4 GB -> 1.8G (removed ws2, ws3, brotli-ws, old dist/variant/symbol binaries, perf data); private store 624 MB (< 1 GB, no prune needed; never blood cache prune).
- **platform**: - SCORE #7/#8 on HEAD 69fd39d (header toggle inline, lead): committed HEAD 71905 B br / 74 req (Astro 107588 / 83); with my two pending patches 66409 / 71. Pages above Astro then: / +52, /about +99, /directives +262, /se
- **rt**: - 2026-12-24T15:08:21Z 012bed0 HEAD layout build fix + perf-01/02/05rt/06 + affinity + session sql; e2e 215/215

## Open requests by recipient (REQUESTS.md lines without DONE)

compiler-agent: 41, core-fix: 24, demo-agent: 14, lead: 13, build-agent: 12, rt-agent: 11, content-agent: 8, platform-agent: 7, perf-agent: 7, all: 6, compare-agent: 6, bench: 3, db-agent: 3, design-agent: 3, conformance: 1, weight: 1

## Machine

- load 3.50 3.23 2.99 on 6 cores; RAM available 9605 MB; swap used 265 MB
- disk 59 GB used of 95 GB (62%)
- caches: /home/ubuntu/.cache/bloodstro/store: 3.0G /home/ubuntu/.cache/blood: 11G
- largest agent workspaces: /home/ubuntu/.cache/bs-demo: 1.8G /home/ubuntu/.cache/bs-perf: 2.2G /home/ubuntu/.cache/bs-build: 2.3G /home/ubuntu/.cache/bs-content: 2.4G /home/ubuntu/.cache/bs-platform: 2.8G /home/ubuntu/.cache/bs-compiler: 3.8G

## Recent commits

```
91f4fcf lead: RESUME rule, no Blood compiler builds while agents run
7b6dbbf lead: tilde-review ticks (db items 2-3)
4e5ec23 db: re-verify items 2-3 on clean HEAD 892ef64 (db_local 5/5, db_build 5/5, db_query 2/2, unit 23/23)
ddc0e4e demo: sitemap_parts and the sitemap endpoints declare bloodstro.rt.Stream (generated build_pages needs it since rt 08 / 9ceaf40)
4b4dad0 compare: snapshot, weights and score of fa5636c (clean HEAD build, CLI + fresh seed from fa5636c): #8 requests now 4/82 vs 4/77 (CSS modules add stylesheet requests), #9 CSS 5,836 vs 5,904 B, #10 HTML 2,782 vs 2,671 B (Astro wins), #11 1501 vs 1129 KB
2d4f50a requests: e2e ssr minify regression (rt/perf), check options already on HEAD, 500.html.br from env
c0c70b6 e2e: unset BLOODSTRO_PRECOMPRESS/BLOODSTRO_OUTPUT from the caller's environment (a leaked BLOODSTRO_PRECOMPRESS=1 made the default static build write dist/500.html.br etc.)
fa5636c demo: sitemap_parts provides Stream.Off around build_pages (demo did not build at HEAD since 9ceaf40; fix tested by compare-agent fe2d402; lead)
0cf7357 compare: source snapshot of d8d6011 (weights still of 556cfa9: HEAD's demo does not build, see REQUESTS)
fe2d402 compare: request: HEAD demo build fails (build_pages needs Stream since 9ceaf40), verified one-line fix
892ef64 db: key bsdb build workspace/store and the per-site tool workspace by framework path; re-lock on workspace change (demo-agent report)
d8d6011 extras: lossy WebP encoder rewrite (i4x4 RD modes, 16x16/chroma SSE preselection, skip flag, per-image token probability updates, dead-zone quantizer, loop filter level search by decode). Gallery q80: 44862/45690/51336 B -> 21768/9144/26330 B vs sharp (cwebp -q 80) 21928/10088/26530 B at equal PSNR (34.88/32.31/33.86 dB vs 34.97/32.19/33.87). extras unit 207/207, content_images 10/10, content_imgsvc 8/8
3f11085 compare: build.sh makes a fresh seed (cli/scripts/seed.sh) per measured commit next to its CLI; demo_compare uses it
e8cda2c demo: parity README notes the 2 GB workspace rule and what is scratch
d25d5a9 requests: Blood 0.0.22 evaluation (no upgrade now), rt-sizedempty for rt-agent
```
