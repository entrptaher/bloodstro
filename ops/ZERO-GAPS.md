# Zero-gap list (user rule, 2026-12-24: no test gaps, everything valid, beautiful, fast, small)

A gap is closed only by a test that passes. No skipping, no "known gap" notes. Update this file when one closes.

| # | Gap | Owner | Proof when closed |
|---|---|---|---|
| 1 | e2e `ssr html minified` (compress_text must match Astro compressHTML byte for byte) | build | e2e 217/217 |
| 2 | ~~rt_stream `/inlayout` (layout slot streaming)~~ CLOSED: deferred slots (Slots.start_lazy) | rt | rt_stream 5/5 (ONLY=rt_stream conformance/run.sh) |
| 3 | ~~rt_redirect_pages 1/5~~ CLOSED: rt patch 06 applied; rt_redirect_pages 5/5 | compiler | `ONLY=rt_redirect_pages` 5/5 |
| 4 | ~~rt_headers fingerprinted stylesheet 404~~ CLOSED: fixture lacked `inline_stylesheets: "never"` (its Astro twin builds with never; small CSS is now inlined by default); rt_headers 12/12 (`RT_ASTRO_PORT` if 4409 is taken) | compiler | rt_headers 12/12 |
| 5 | HEAD demo build breaks (sql.Db in sitemap needs rows) | demo | build.sh + demo areas green |
| 6 | demo_island 0/3 (same cause as 5) | demo | 3/3 |
| 7 | content_images Picture/Image fixture builds (store unreadable) | content | 10/10 |
| 8 | ~~/search +1.9 KB and /directives +252 B script vs Astro~~ CLOSED: /search 2,696 vs 5,887 B br, /directives 5,952 vs 5,952 (tie, 0 B margin) | platform | `compare/build.sh`: every page <= Astro (script+wasm, 18 pages, total 54,362 vs 101,720 B br); `bash bloodstro/islands/test/node/router_rerun.sh <demo dist>` (jsdom router re-run, 22 checks). Why /search is plain JS: the wasm filter was 4,096 B br of which the allocator is about 1.1 KB raw of 8,060; an allocation-free ABI cannot save the 1.9 KB needed (the JSON scan, case folding and DOM op code stay), so `Search.bstro` is a `<site-search>` custom element like the Astro twin's (0.5 KB br); the wasm search example stays in `bloodstro/islands/examples/search` |
| 9 | #10 HTML 2,776 vs 2,671 B; #11 static 1,385 vs 1,129 KB | compiler | compare/build.sh |
| 10 | Browser-only checks (compiler_islands, compiler_transition, router re-run, theme toggle, CopyCode, hover/light theme) never run | lead | BS_VISUAL=1 run, all pass |
| 11 | #13 build RAM, #15 dev start, #12 cold build | build, compiler | scoreboard rows beat Astro |
| 12 | Full conformance and e2e at HEAD, no skips | lead | conformance/RESULTS.md all pass |
| 13 | ~~e2e router asset differs from extras bs-router.min.js~~ CLOSED: gen.blood wraps the router in a once-only guard (`if(!globalThis.__bsRouter){...}`), so the e2e now compares against guard + extras file + `\n}\n` | platform | e2e 217/217 (`bsrun bash bloodstro/cli/fixtures/e2e.sh`, `bsrun bash bloodstro/cli/scripts/test.sh`) |
| 14 | ~~rt_cache "tag invalidation" failed once under load~~ CLOSED: test timing, not a runtime race. Scenarios shared the maxAge 2 / swr 3 page `/p`, so the entry of one scenario aged into the next. On the failing run Astro still held it (STALE) while Bloodstro's had passed maxAge+swr (MISS); the two servers cross that boundary at different moments under load. Reproduced with 48 busy loops under a second bsrun slot (1 failure in 8 runs). Fix: each scenario has its own page (p1, p2, p3, pt, pp) in conformance/areas/rt_cache.py | rt | rt_cache 20/20 in 10 consecutive runs under 48-process CPU load (load avg 54) plus 2 unloaded; rt_server 29/29, rt_session 18/18 (`~/.cache/bs-rt/loop.sh rt_cache 10` with `~/.cache/bs-rt/load.sh`) |
| 15 | ~~compiler_frameworks~~ CLOSED: build_frameworks.ensure_deps installs react, preact, vue, solid-js@1 and the Astro twin into ~/.cache/bs-build once; compiler_frameworks 4/4, build_frameworks 3/3 | compiler | 4/4 |
| 16 | dev.blood must write/clear the dev-subset marker (REQUESTS 385089e) or #15 dev start does not change | build | dev start measured at first 200 on `/` |
| 17 | generated code 251 KB vs 120 KB budget (50 KB page text, 20 KB head strings, rest render code) | compiler | demo generated code size reduced further; budget revisited with numbers |
| 18 | compare snapshot not regenerated after CSS fix (#8/#10/#11 unmeasured through build.sh) | compare | compare/build.sh run at the new HEAD, weights committed |
| 19 | e2e "dev: no refused or dropped connection across two swaps and two failed builds" got 1 wanted 0 once under load (find the race in dev swap, fix) | build | 10 consecutive e2e dev runs pass, 3 under load |
| 19b | #19 cause found: pkg/http closes accepted-but-unread connections as idle at worker shutdown. Try a bloodstro-side fix first (stop accepting, drain grace, old worker lives until new one is ready and idle-connections are read), else write the upstream request and ask lead about vendoring | build | swapstress.sh 0 failed over 10 swaps x 3 runs |
| 20 | #13 build peak RAM 934 MB vs Astro 450 MB (not improved); #15 first 200 5.2 s vs Astro 3.3 s (measured at load 54: re-measure idle) | build | scoreboard rows |
| 21 | demo_compare 8/9 (stale weights); run-all.sh still reports 109/109, so its total counts a failing check as passing (reporting bug: find and fix so the total is honest) | compare (weights), demo (run-all) | demo_compare 9/9; run-all total drops when any check fails (prove with a deliberately failing check) |
| 22 | rt-agent has not reviewed db-agent's gate.blood/config.blood session-redis change (bcb4c27/9abf9ad); full e2e + test.sh not run for db commits | rt, lead | review noted; e2e and test.sh green at HEAD |
