# Bloodstro tracker

Generated 2026-12-24 10:31 UTC at 9dc5fb3. Regenerate: `python3 ops/tracker.py`.

## Plan: 82 done, 37 partial, 21 open of 140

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
| round 5: compiler | 0 | 0 | 3 |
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
| 6 | deploy artifact | 127 MB in 10282 files | 2.4 MB in 32 files | bloodstro |
| 7 | script shipped per page (brotli, typical / home / all) | 5.6 KB / 5.9 KB / 101.7 KB | 5.8 KB / 10.9 KB / 122.2 KB | astro |
| 8 | requests per page (median / all) | 3 / 56 | 5 / 98 | astro |
| 9 | CSS per page (brotli) | 9.5 KB | 9.5 KB | bloodstro |
| 10 | HTML per page (brotli) | 2.6 KB | 2.5 KB | bloodstro |
| 11 | static output folder | 1135.0 KB, 108 files | 1909.5 KB, 330 files (1396.1 KB without .br/.gz copies) | astro |
| 12 | cold build wall | 2.81 s | 13.25 s | astro |
| 13 | cold build peak RAM | 450 MB | 939 MB | astro |
| 14 | warm one-page edit rebuild | 2.24 s | 0.87 s | bloodstro |
| 15 | dev server start / HMR CSS swap | 3.29 s / 0.53 s | 11.81 s / 0.003 s | split |
| 16 | Lighthouse perf / a11y / best practices / SEO | 100 | 100 | tie |
| 17 | feature parity rows (PARITY_PLAN.md) | definition | 82 ticked / 37 [~] / 21 open of 140 | open |
| 18 | demo parity checks | definition | 91/96 checks, 20/24 rows green | open |
| 19 | integrations ecosystem (integrations-audit.md) | definition | not measured | none |

## Agents: last progress line

- **build**: 2026-12-24T09:57Z 6c4bbfe security probes use Host: localhost (Vite/Astro preview allowedHosts semantics kept), ONLY=security 110/110 | next: idle
- **compare**: | demo_compare 3/7 report | fixed (7ce0dbb, 32cd04d) | stale 09:39 result of the old check; CLI pinned for weights; 9/9 with BLOODSTRO=bs-demo CLI and _demo imported |
- **compiler**: 10:04 f1fed81 rt 04/05 + tailwind css_source applied; rt_fetch 4/4 rt_embed 9/9 build_tailwind 4/4
- **content**: 10:29 c165d11 demo #20 live error prefix; proof ONLY=content_live 5/5 + content units 123/123; full test.sh blocked by HEAD cli duplicate Compiled (0d85eac, not mine)
- **db**: - 10:11 db: HEAD fixed (structs.blood was untracked in the items 6-7 commit); clean-export unit tests 21/21, db_query 2/2; Hrana client WIP kept outside the repo (~/.cache/bs-db/wip/hrana)
- **demo**: 10:28 9acb712 SCORE #18: 20/24 green rows -> 23/27 green rows, 99/103 checks (red: Styles #19 compiler, Live #20 content, cwd #22 compiler .md prerender)
- **design**: - step 7 DONE (lead: bench ooze, header band, home scroll): bench: hanging drip grows under the leading edge (strand + bulb), drop detaches and falls 5rem (80 px) over the Astro bar (.bar.bs z-index 2), every 4.2 s stagg
- **perf**: SCORE #4: RSS 12 MB per worker under load (3 workers ~36 MB total + 1 MB sup) -> NOTE: <15 MB per process holds; total across workers does not. Consider threads-in-one-process is not available; reduce per-worker RSS (sto
- **platform**: - script weight, steps 2-3 (3601ef8 inline loader mechanism + gen patch script, 2a6936e lean loader -46 B br). Same private compare run with the inline patch: typical page 5741 -> 5654 B br (Astro 5560), / 10821 (5868), 
- **rt**: 09:12 82b28e6 #24 action_validated (all field errors like Zod) | rt_actions 21/21 vs Astro | #25 GAPS (language limit) | next: wait for gen patches 04/05

## Open requests by recipient (REQUESTS.md lines without DONE)

core-fix: 24, compiler-agent: 23, lead: 10, demo-agent: 8, build-agent: 7, platform-agent: 6, rt-agent: 6, all: 5, content-agent: 5, design-agent: 4, bench: 3, db-agent: 3, perf-agent: 2, conformance: 1, weight: 1, compare-agent: 1

## Machine

- load 4.48 3.80 3.72 on 6 cores; RAM available 6288 MB; swap used 3369 MB
- disk 51 GB used of 95 GB (53%)
- caches: /home/ubuntu/.cache/bloodstro/store: 3.2G /home/ubuntu/.cache/blood: 6.5G
- largest agent workspaces: /home/ubuntu/.cache/rt-agent: 806M /home/ubuntu/.cache/bs-content: 1.6G /home/ubuntu/.cache/bs-platform: 2.1G /home/ubuntu/.cache/bs-db: 2.5G /home/ubuntu/.cache/bs-compiler: 2.6G /home/ubuntu/.cache/bs-build: 4.4G

## Recent commits

```
9dc5fb3 compare: build the CLI from the exported weights commit too (cached per commit in ~/.cache/bs-compare/cli/<sha>), in build.sh and demo_compare; weights_cli is that commit
5a3bd92 lead: fix master build: rename compile.blood's Compiled to CompiledApp (duplicate_definition with codegen.blood since 0d85eac)
4abdf16 compare: reply on demo_compare 3/7 (stale result; 9/9 at 32cd04d with demo-agent's CLI)
48e1ebb content: requests (#20 done, HEAD cli break)
c165d11 content: live loader errors like Astro (thrown -> 'Unexpected error loading collection <name>: <msg>', returned error passes through with its own name, get_live_entry_thrown) + conformance vs Astro runtime
618ad5c demo: parity rows that only run in the visual phase (Lighthouse, Back/Forward) are hidden before it
9acb712 demo: parity table refreshed (Actions 10/10, Guestbook, HTML audits)
520a80b demo: demo_audit (Lighthouse's HTML-only audits on every page of both twins, with a negative test) and demo_lighthouse + lh-all.mjs (real Lighthouse, 4 categories, mobile and desktop, visual phase); fixes: hidden h2 before post and showcase cards (heading-order), meta description on the .html page
32cd04d compare: snapshot, weights and score of c4eef7c
c4eef7c lead: scoreboard compares against the best Astro variant incl. Bun
03163ae demo: /guestbook over the local database (ondemand/db schema + seed, site.lib.guestbook queries with bound parameters, POST inserts and redirects 303), server builds copy ondemand/db; demo_guestbook 4/4 over HTTP (Chromium in the visual phase); row ticked
7ce0dbb compare: pin the CLI binary used for the weights (manifest weights_cli, copy in ~/.cache/bs-compare/cli); demo_compare rebuilds with it, so runners with another BLOODSTRO (demo-agent's conf.sh) re-measure the same thing
ce6e61b platform: request wasm-slim patch
eb201bc islands: wasm-slim.sh (wasm-opt -Oz, then wasm-metadce drops allocator exports for islands that never allocate: ThemeToggle 1894 -> 1457 B br, Counter 2581 -> 2169, BenchCard 2031 -> 1579); loaders pass inputs above the module's memory when there is no blood_alloc; tools/weight.sh, tools/build.sh use it; cli patch script
51c04f8 lead: scoreboard points to the live referee
```
