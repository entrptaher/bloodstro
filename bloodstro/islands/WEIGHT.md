# WEIGHT progress (islands + demo bytes)

Measure: `python3 bloodstro-demo/scripts/weight.py bloodstro-demo/dist` (static build); Astro twin: `... weight.py astro-compare/dist-static`.

| item | state | proof |
|---|---|---|
| lean wasm runtime ABI 2 (bs_mount + bs_event only) | done | `cd bloodstro/islands && blood test` |
| cli entry exports ABI 2 | done by core-fix (7e7ebc7); stale digest cache needed manual clear (REQUESTS) | `ls -l bloodstro-demo/dist/_bs/*.wasm` |
| lean loader 2.7 KB raw / 1.45 KB gz / 1.23 KB br; long one is `assets/bloodstro-islands.full.js` | done, misses the 1 KB gz target | `gzip -9c bloodstro/islands/assets/bloodstro-islands.min.js \| wc -c` |
| ThemeToggle 4.2 KB br, Counter 4.9 KB br, Search 6.4 KB br | done | `scripts/weight.py` |
| browser tests: lean (10 scenarios) + full (12) | done | `bloodstro/islands/test/browser/run.sh` |
| demo: compare.py, test/islands.py (server + static), routes.sh | pass | `bloodstro-demo/scripts/weight.py` |
| drop std.hot table (-1 KB br/island) | blocked on std API ([to:core-fix] 4) | |
