# perf agent result (`t3/bs-perf-kmodel-bun-aot-tuned-astro`)

Model: Qoder `kmodel` (original perf agent + one continuation pass). Base: `4aa5da4`. Scope respected: only `bench/**` and this report file. Neither `SCOREBOARD.md` nor `PARITY_PLAN.md` was edited by the agent.

**Important honesty note:** all measurements below were taken on a **shared, non-idle machine** (load1 ~10–14, foreign CPU cores 3–7 active, other agents building concurrently). They are **smoke / `--quick` verification runs proving the harness and tracks work end-to-end**, NOT final SCOREBOARD numbers. Lead still owes the idle-machine `bench/final.sh` run (`stock` + `tuned` tracks + Bun 1.5.0 AOT) in the final phase.

## Deliverables (harness)
- `bench/astro_variants.py`, `bench/astro_tuned.py`, `bench/astro-tuned/` — tuned Astro tracks and AOT variants:
  - Node adapter variants: Node runtime A1, Bun runtime A3, `bun build --compile` A4 (+ `--minify`, `--bytecode`), Node AOT A6a/A6b/A6c variants using **Bun 1.5.0** (`BUN=$HOME/.bun/bin/bun` — `/usr/local/bin/bun` is 1.4.4 without `--aot`) with `--trim --minify`, restructure, and recorded `--aot-order` (A6c).
  - Tuned Astro track: `astro-tuned-node`, `astro-tuned-bun`, `astro-tuned-bun-aot`, `astro-tuned-static-bun`, `astro-tuned-static-bun-aot` (cluster + precompress servers in `bench/astro-tuned/`).
  - Community adapter track: `@nurodev/astro-bun` variants (`bunad-*` runtime, compile, bytecode, AOT trim/minify/restruct/order).
  - Bloodstro variants: `bloodstro-ssr-default`, `bloodstro-ssr-shards3` (rounds 1 and 2 around Astro variants to expose cold/warm-cache bias).
- `bench/smoke_variants.py` — full variant matrix smoke runner with byte/URL reference comparison against Node build A1 (67 URLs captured as reference) and per-variant status logging.
- `bench/final.sh` / `bench/final.py` — stock + tuned track selection and `--quick` support; explicit idle-machine guard (refuses full run when load1 > 0.5 or other heavy processes / build locks are present; `--quick` overrides and labels the run). Results written to `bench/results/final.json` (left **uncommitted** per lead rule — not an official final).

## Verification results

### 1. Full 33-variant smoke run (`smoke_variants.py`, exit rc=0, log `~/.cache/bs-perfkmodel/smoke-full.log`)
Node reference: 67 URLs captured. Every variant `status=measured` (no crashes/timeouts). Selected numbers (non-idle smoke, round-2 Bloodstro shown alongside round-1 for cache warm-up context):

| Variant | Cold (ms) | Idle RSS (MB) | SSR RPS | CSS RPS | woff RPS |
|---|---|---|---|---|---|
| Bloodstro SSR default (round 1) | 21.0 | 5.8 | 26,762 | 60,762 | 68,070 |
| Bloodstro SSR default (round 2) | **16.4** | **6.0** | **80,957** | **242,375** | **288,851** |
| Bloodstro SSR shards3 (round 2) | **14.3** | **5.7** | **57,624** | **230,283** | **247,370** |
| Best Node-adapter Astro AOT (`a6b-node-aot-trim-minify` / `a6b-node-restruct`) | 61.8 / 103.8 | 50.4 / 50.9 | 866 / 912 | 3,444 / 3,871 | 3,481 / 9,237 |
| Node-adapter A6c with `--aot-order` (`a6c-node-aot-order`) | **43.6** | **46.7** | **1,719** | **6,797** | **9,707** |
| Tuned Astro Node (`astro-tuned-node`) | 282.7 | 302.4 | 3,083 | 25,759 | 25,025 |
| Tuned Astro Bun (`astro-tuned-bun`) | 115.4 | 168.0 | 5,050 | 30,706 | 30,561 |
| Tuned Astro Bun AOT (`astro-tuned-bun-aot`) | **39.1** | **154.5** | **7,237** | **49,375** | **53,041** |
| Tuned Astro static Bun (`astro-tuned-static-bun`, pre-rendered static) | 40.7 | 133.1 | 302,959 | 301,602 | 348,738 |
| `@nurodev/astro-bun` runtime (`bunad-bun-runtime`) | 89.1 | 49.0 | 2,493 | 30,161 | 18,516 |
| `@nurodev/astro-bun` AOT order (`a6c-bunad-aot-order`) | **22.8** | **41.1** | **3,819** | **49,489** | **48,829** |
| `@nurodev/astro-bun` restruct (`a6b-bunad-restruct`) | 22.2 | 41.8 | 4,221 | 61,748 | 45,064 |

Raw smoke JSONs committed in `bench/results/kmodel-smoke-20261225-054713.json` and `bench/results/kmodel-smoke-20261225-061510.json`.

### 2. `final.sh --quick` stock track (`~/.cache/bs-perfkmodel/final-quick.log` and uncommitted `bench/results/final.json`)
- Full-run guard correctly **refused** an idle final (load1 = 11.78 > 0.5, concurrent agent builds listed, all 3 build locks held). `--quick` continued as designed.
- Finished with **`failures: 0` / `failures: []`** and `notes: []`, writing `results/final.json` (`track: "stock"`, Bun `1.5.0`). Build medians from `final.json` (non-idle quick runs, 2 cold samples after rejecting noisy attempts):
  - astro cold build: n=2, median wall 0.79s, median peak RSS 350 MB (runs: 0.82, 0.76)
  - astro warm build: n=2, median wall 0.75s, median peak RSS 314 MB (runs: 0.75, 0.76)
  - bloodstro cold build: n=2, median wall 4.39s, median peak RSS 532 MB (runs: 5.93, 2.86)
  - bloodstro warm build: n=2, median wall 0.09s, median peak RSS 32 MB (runs: 0.10, 0.09)
