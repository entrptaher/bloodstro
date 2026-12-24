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

## Final run (lead, idle machine)

`bench/final.sh` refuses to start unless the 1-minute load average is <= 0.5 and no other agent is compiling, testing,
serving or holding a build lock. It snapshots `git archive HEAD` into `work/head` (uncommitted changes are not measured),
builds the bloodstro CLI and its seed from that snapshot, runs `final.py`, renders `RESULTS.md` and writes
`results/bench.json` (the demo's home bench / the lead's card: build cold, warm and one-edit wall, CPU and peak RSS; SSR
time to ready, first byte p50/p95, latency under load p50/p99, server RSS idle and under load; deploy size with and
without the precompressed `.gz`/`.br` copies; per-page HTML/CSS/JS/wasm weight) plus `results/bench.md`.
`--write-demo` also copies `bench.json` into both sites' `src/data/bench.json`.

Browser measurements (page weight in Chromium, Lighthouse, the Playwright dev reload probe) run only with `BS_VISUAL=1`
(visual phase). `bench/final.sh --quick` is a dry run on `fixture/tiny` (short runs, gates do not wait): it proves the
pipeline end to end and reports what the idle check would refuse; its numbers mean nothing.
