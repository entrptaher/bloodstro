# Benchmark harness

One command, from the repository root: `bash bench/final.sh` (about 1 to 1.5 h; `bash bench/final.sh --quick` is a
short smoke run). It snapshots both sites into `work/` (so `astro-compare` and `bloodstro-demo` can keep changing while a
run is in progress), rebuilds them, measures, writes `results/final.json`, renders `RESULTS.md`, and exits non-zero if any
correctness check fails.

Files, relative to `bench/`: `final.sh` (entry), `final.py` (harness), `render.py` (JSON to markdown), `lua/load.lua` (wrk script: single and mixed routes),
`proof/` (harness-only SSR token endpoints, copied in for SSR builds only), `weight.mjs`, `lh.mjs`, `devreload.mjs` (Playwright dev reload probe),
`tools/oha` (downloaded by final.sh), `work/` (snapshots, stores, nginx dirs; gitignored).

Method: see the top of `RESULTS.md`. Key rules: one nginx config for both static outputs; server pinned to cores 0-2, load generator to 3-5;
interleaved A/B runs; 5 s warmup; N=5 load runs, N=10 builds; cold = all build caches removed; every phase waits for 1-min load < 1.0 for 30 s;
runs disturbed by other processes are repeated and the rejected attempts are kept in the JSON. A winner is marked only when ranges do not overlap.
Env knobs are listed at the top of `final.py`. `.running` exists while a run is in progress.

## Final run

`bench/final.sh` refuses to start unless the 1-minute load average is <= 0.5 and nothing else on the machine is compiling,
testing, serving or holding a build lock. It snapshots `git archive HEAD` into `work/head` (uncommitted changes are not measured),
builds the bloodstro CLI and its seed from that snapshot, runs `final.py`, renders `RESULTS.md` and writes
`results/bench.json` (the demo's home bench / the home benchmark card: build cold, warm and one-edit wall, CPU and peak RSS; SSR
time to ready, first byte p50/p95, latency under load p50/p99, server RSS idle and under load; deploy size with and
without the precompressed `.gz`/`.br` copies; per-page HTML/CSS/JS/wasm weight) plus `results/bench.md`.
`--write-demo` also copies `bench.json` into both sites' `src/data/bench.json`.

Browser measurements (page weight in Chromium, Lighthouse, the Playwright dev reload probe) run only with `BS_VISUAL=1`
(visual phase). `bench/final.sh --quick` is a dry run on `fixture/tiny` (short runs, gates do not wait): it proves the
pipeline end to end and reports what the idle check would refuse; its numbers mean nothing.

## Astro at its best (competitor variants)

Bloodstro must beat the BEST Astro on every row, not only Astro on Node. `astro_variants.py` (called at the end of `final.py`, skip with
`SKIP=variants`, run alone with `ONLY_VARIANTS=1`) adds, each under its own site key in `results/final.json` with the same paths as `astro`:

| key | variant | measured rows |
|---|---|---|
| `astro` | A1 Astro 7.5.3 on Node | everything (baseline) |
| `astro-bun-build` | A2 `bun --bun astro build` | build.static / build.ssr: cold, warm, edit, CPU, peak RSS |
| `astro-bun-runtime` | A3 @astrojs/node standalone run by `bun dist-ssr/server/entry.mjs` | ssr.variants.ssr-3cores / ssr-1core |
| `astro-bun-adapter` | A3c community adapter @nurodev/astro-bun (MIT, 2.1.2) | same; `status` says `incompatible: ...` when it builds but never answers (peer range astro ^5.1.1: true on Astro 7.5.3 today) |
| `astro-bun-compile`, `astro-bun-compile-aot` | A4 `bun build --compile` without / with `--minify --bytecode` | ssr rows; `size.bytes` = binary + client folder (client stays beside it: @astrojs/node reads it from disk, import.meta.url is pinned with `--define`) |
| `astro-bun-static` | A5 static build on Bun.serve (`bun-static.js`: nginx routing rules, gzip level 5 cached in memory) | static.variants.bun-static |

Bun 1.5.0 is installed per user by `final.sh` into `~/.cache/bs-perf/bun` (override with `BUN_HOME`); nothing else on the machine changes.

`export.py` scores Bloodstro against the best Astro per row: every `results/bench.json` row has `astro` (the best value), `astro_variant`
(the site key that produced it, absent = `astro`), `blood`, `verdict`, `win`; `bench.md` has a "best Astro (variant)" column.
`results/final.json` keeps all variants: field names for the compare page are `sites["astro-bun-*"]` (labels in `sites[k].label`).
Dry run, from the repository root: `NO_LOAD=1 BENCH_DRY=1 QUICK=1 BENCH_FIXTURE=bench/fixture/tiny ONLY=astro ONLY_VARIANTS=1 python3 bench/final.py` starts and route-checks every variant without load.
