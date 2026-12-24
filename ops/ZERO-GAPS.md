# Zero-gap list (user rule, 2026-12-24: no test gaps, everything valid, beautiful, fast, small)

A gap is closed only by a test that passes. No skipping, no "known gap" notes. Update this file when one closes.

| # | Gap | Owner | Proof when closed |
|---|---|---|---|
| 1 | e2e `ssr html minified` (compress_text must match Astro compressHTML byte for byte) | build | e2e 217/217 |
| 2 | ~~rt_stream `/inlayout` (layout slot streaming)~~ CLOSED: deferred slots (Slots.start_lazy) | rt | rt_stream 5/5 (ONLY=rt_stream conformance/run.sh) |
| 3 | rt_redirect_pages 1/5 (apply rt/patches/06-gen-redirect-pages.py) | compiler | 5/5 |
| 4 | rt_headers fingerprinted stylesheet 404 | compiler | rt_headers all pass |
| 5 | HEAD demo build breaks (sql.Db in sitemap needs rows) | demo | build.sh + demo areas green |
| 6 | demo_island 0/3 (same cause as 5) | demo | 3/3 |
| 7 | content_images Picture/Image fixture builds (store unreadable) | content | 10/10 |
| 8 | ~~/search +1.9 KB and /directives +252 B script vs Astro~~ CLOSED: /search 2,696 vs 5,887 B br, /directives 5,952 vs 5,952 (tie, 0 B margin) | platform | `compare/build.sh`: every page <= Astro (script+wasm, 18 pages, total 54,362 vs 101,720 B br); `bash bloodstro/islands/test/node/router_rerun.sh <demo dist>` (jsdom router re-run, 22 checks). Why /search is plain JS: the wasm filter was 4,096 B br of which the allocator is about 1.1 KB raw of 8,060; an allocation-free ABI cannot save the 1.9 KB needed (the JSON scan, case folding and DOM op code stay), so `Search.bstro` is a `<site-search>` custom element like the Astro twin's (0.5 KB br); the wasm search example stays in `bloodstro/islands/examples/search` |
| 9 | #10 HTML 2,776 vs 2,671 B; #11 static 1,385 vs 1,129 KB | compiler | compare/build.sh |
| 10 | Browser-only checks (compiler_islands, compiler_transition, router re-run, theme toggle, CopyCode, hover/light theme) never run | lead | BS_VISUAL=1 run, all pass |
| 11 | #13 build RAM, #15 dev start, #12 cold build | build, compiler | scoreboard rows beat Astro |
| 12 | Full conformance and e2e at HEAD, no skips | lead | conformance/RESULTS.md all pass |
| 13 | ~~e2e router asset differs from extras bs-router.min.js~~ CLOSED: gen.blood wraps the router in a once-only guard (`if(!globalThis.__bsRouter){...}`), so the e2e now compares against guard + extras file + `\n}\n` | platform | e2e 217/217 (`bsrun bash bloodstro/cli/fixtures/e2e.sh`, `bsrun bash bloodstro/cli/scripts/test.sh`) |
| 14 | rt_cache "tag invalidation" failed once under load (flake or race: find the cause, fix it) | rt | rt_cache 20/20 in 10 consecutive runs, including one under load |
| 15 | compiler_frameworks 2 checks fail: `vue` cannot be resolved (needs npm install in the fixture) | compiler | compiler_frameworks all pass |
| 16 | dev.blood must write/clear the dev-subset marker (REQUESTS 385089e) or #15 dev start does not change | build | dev start measured at first 200 on `/` |
| 17 | generated code 251 KB vs 120 KB budget (50 KB page text, 20 KB head strings, rest render code) | compiler | demo generated code size reduced further; budget revisited with numbers |
| 18 | compare snapshot not regenerated after CSS fix (#8/#10/#11 unmeasured through build.sh) | compare | compare/build.sh run at the new HEAD, weights committed |
| 19 | e2e "dev: no refused or dropped connection across two swaps and two failed builds" got 1 wanted 0 once under load (find the race in dev swap, fix) | build | 10 consecutive e2e dev runs pass, 3 under load |
