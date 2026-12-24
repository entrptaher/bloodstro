# Benchmark harness

One command: `./final.sh` (about 1 to 1.5 h; `QUICK=1 ./final.sh` is a short smoke run). It snapshots both sites into `work/`
(so other agents can keep editing `astro-compare` and `bloodstro-demo`), rebuilds them, measures, writes `results/final.json`, renders
`RESULTS.md`, and exits non-zero if any correctness check fails.

Files: `final.sh` (entry), `final.py` (harness), `render.py` (JSON to markdown), `lua/load.lua` (wrk script: single and mixed routes),
`proof/` (harness-only SSR token endpoints, copied in for SSR builds only), `weight.mjs`, `lh.mjs`, `devreload.mjs` (Playwright dev reload probe),
`tools/oha` (downloaded by final.sh), `work/` (snapshots, stores, nginx dirs; gitignored).

Method: see the top of `RESULTS.md`. Key rules: one nginx config for both static outputs; server pinned to cores 0-2, load generator to 3-5;
interleaved A/B runs; 5 s warmup; N=5 load runs, N=10 builds; cold = all build caches removed; every phase waits for 1-min load < 1.0 for 30 s;
runs disturbed by other processes are repeated and the rejected attempts are kept in the JSON. A winner is marked only when ranges do not overlap.
Env knobs are listed at the top of `final.py`. `.running` exists while a run is in progress.
