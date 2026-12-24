# Build time and memory

Profile with `bash cli/scripts/perf.sh cold|warm|edit` (private copy of bloodstro-demo, private store and
`XDG_CACHE_HOME`, only downloaded `pkgs` kept). It prints user+sys CPU and peak RSS from `/usr/bin/time -v`, which
are robust to load; `BLOODSTRO_TIMING=1` adds per-phase timers (`[phase] ...`). These are profiling numbers, not the
final benchmark.

## What a cold build spends

Without a seed, a cold `bloodstro build` of the demo derives blood's std state (`k2-std`, about 9 s and 1.1 GB RSS),
then checks and compiles the framework packages (rt, http, content, islands, extras) before the site itself, and
compiles island wasm after the site binary.

## Changes

- Seed (`cli/scripts/seed.sh`, output `cli/out/seed`, ~290 MB, ~40 s, keyed by the `blood --version` line):
  databases of three minimal projects (plain site, site with extras, one island) after a build, plus `k2-std` and the
  lock cache. A new project database starts as a copy of the matching seed database (`project_db` in
  src/build.blood), so the framework is already checked and compiled. A seed from another toolchain is ignored;
  `BLOODSTRO_NO_SEED=1` disables it. Without a seed the old shared store with one branch per project is used.
- `blood pkg lock --offline` first (0.6 s, no network), online only if that fails; the seed lock cache is consulted.
- Island wasm builds run in the background while the site binary compiles (`blood_with_islands`), as a child of the
  same shell, so CPU and RSS stay attributed to the build and nothing outlives it.
- `bloodstro check` keeps its own small store (`.bloodstro/check-store`): `blood check` refuses a store owned by
  another branch.

## Measurements (6 cores, load average ~2, `nice -n 10`, BLOOD_JOBS=2, 2026-12-24)

| demo build | wall | user+sys CPU | peak RSS |
|---|---|---|---|
| cold, no seed | 25.4 s | 47.3 s | 941 MB |
| cold, seed | 6.9 s | 15.2 s | 549 MB |
| cold, seed (first run after seed.sh, seed files not yet in page cache) | 6.9 s | 15.2 s | 549 MB |
| cold, seed (next runs) | 3.4 to 4.3 s | 8.5 to 9.0 s | 555 to 558 MB |
| cold, seed, BLOOD_JOBS=1 | 3.9 s | 8.5 s | 518 MB |
| one-page edit after a cold seeded build | 1.4 to 2.0 s | 1.9 to 2.1 s | 290 MB |

Targets (PARITY_PLAN.md): cold < 5 s (met with a seed), peak RSS < 450 MB (not met), warm one-page rebuild < 0.5 s
(not met).

## Where the rest goes (`blood --self-profile`, seeded cold site compile alone)

- Peak RSS is the site compile itself: 534 MiB, of which `stage` adds 288 MB and `close` 118 MB. Island wasm builds
  peak at 255 MB each and run beside it. `BLOOD_JOBS`, `BLOOD_THREADS=1`, `BLOOD_QUERY_CACHE_MB=64` and
  `BLOOD_WORKERS=1` move it between 507 and 563 MB, so the remaining memory is the size of the program blood holds
  (generated site + rt + content + islands + the http package, about 200k lines with its tests), not parallelism.
  `fallback_full_stage` (740 ms) shows the seeded database re-stages in full because the demo's file set differs
  from the seed project's.
- A warm rebuild where nothing changed costs blood 0.46 s, a comment-only change 0.19 s, and a change in one
  page's static markup 1.06 s (check 244 ms, emit 226 ms, LLVM 130 ms, close 117 ms), because the markup is a string
  literal in compiled code. Getting under 0.5 s for text edits needs the page's static HTML out of the compiled
  unit (e.g. loaded from a data file the binary reads at start in dev), which is codegen (compiler-agent's files).

## Seed and staging (blood 0.0.19, `blood --self-profile`)

Starting from a copy of the seed database:

| change against the seed project | stage | full re-stage | peak RSS |
|---|---|---|---|
| none (same project, another path: the database is path-independent) | 106 ms | no | - |
| one page body edited | 67 ms | no | - |
| 64 stub files `namespace site.slot_NN` added | - | no | 213 MB |
| one stub gets `pub fn f() -> u64 { 3 }` | - | yes, 940 ms | 356 MB |
| one stub changes its namespace | - | yes, 853 ms | 372 MB |
| one new page file | 1710 ms | yes, 1426 ms | 315 MB at stage |
| the demo's 37 files moved into those 64 slots | 1046 ms | yes, 809 ms | 554 MB |

So any new declaration re-stages every package, which is why mapping generated files onto fixed slot names
does not help and why the cold peak stays around 555 MB (GAPS.md). Islands: 5 demo islands cost 3.4 s CPU in
blood (the first 1.3 s with a full re-stage, then about 0.7 s each) plus 0.17 s each in wasm-opt; BLOOD_THREADS=1 and
BLOOD_JOBS=1 do not change it. A cold seeded demo build is therefore about 4 s CPU for the site, 4.2 s for the
islands and 1 s for the rest (9.2 s total, 3.4-4.4 s wall).

### What incremental staging would win (ceiling, measured without patching blood)

`bloodstro/cli/scripts/agent/ceil.sh` (blood 0.0.19, BLOOD_JOBS=1, the perf demo's generated workspace, one database, each case
after the previous one, `blood --self-profile-json build site.main` under `/usr/bin/time`; 2026-12-24):

| case | `fallback` | stage | emit | process peak RSS | CPU |
|---|---|---|---|---|---|
| same project again | none | - | - | 226 MB | 1.3 s |
| one string literal edited in a page | none | +32 MB | +525 MB | 700 MB | 3.9 s |
| one `pub fn` appended to an existing page file | `pending_decl` | +315 MB (full) | +85 MB | 438 MB | 3.3 s |
| one new file with one plain `pub fn` | `layout_changed` | +316 MB (full) | +79 MB | 437 MB | 3.3 s |

The seeded cold compile peaks at 704 MB (stage +315 MB kept until `release_for_emit`, dispatch +242 MB, close
+113 MB). A compile with no fallback at all still peaks at 700 MB once it has page code to emit, in `emit`. So a
blood patch that staged added declarations incrementally would save the 1.6 s `fallback_full_stage` CPU but at
most about 20 MB of the cold peak. I did not build a patched blood: the compiler is 1.49M lines and this ceiling
already shows the patch cannot reach the 450 MB target. The memory floor is emit: for a one-literal edit it grows
by 525 MB, far more than the changed shard, and `emit_build_fn_shards` (`compiler/emit/shard/plan.blood:406`)
receives the whole closed program (`ClosedBundle`). That is the ask in GAPS.md.

## Dev text edits: static markup in a strings file (compiler-agent)

In `bloodstro dev` the compiler writes each unit's static markup to `<cacheDir>/strings/<unit>.txt` (outside the Blood
package; `<len>:<bytes>` chunks) and the page code reads it at render (`site.bs_strs.load(id, n)`), so a text-only
edit produces identical generated Blood and the dev loop skips `blood build` (62f6988). Production builds keep the
markup as literals (the server binary must not depend on the project's cache directory).

Measured with `bloodstro/cli/scripts/devedit.sh` (private copy of bloodstro-demo at 1baf66d, `bloodstro dev`, edit the
`<h1>` of about.bstro, time until the new text is served; 4 edits, load ~2, nice 10, BLOOD_JOBS=2, 2026-12-24):

| CLI | edit -> served | dev log |
|---|---|---|
| before (HEAD 9b8e0f3) | 9.0 s, then 3.7 s, 3.7 s, 3.7 s | `rebuilt in 3614-8985 ms` (blood build each time) |
| after | 0.16 s, 0.30 s, 0.32 s, 0.17 s | `blood build skipped`, `rebuilt in 266-457 ms` |

`perf.sh edit` measures `bloodstro build` (production), which still compiles literals, so its number does not move
with this change.

## Content store as data (compiler-agent)

`site/content_store.blood` no longer holds the entries as Blood literals: the CLI writes them to
`<cacheDir>/content-store.json` and the generated `collection<T>` reads that file (first `<binary>.content.json`
next to the running binary, then the cache path). The generated unit is now 2.6 KB for the demo (was ~70 KB) and
depends only on the collection names, so a markdown edit leaves the generated Blood identical.
Measured on the demo (perf workdir after `perf.sh cold`, load ~7, 2026-12-24): after a one-line edit of a blog post,
`blood build` takes 75-82 ms (whole `bloodstro build` 3.6-3.9 s wall, the rest is outside blood). The before value
was not re-measured (CPU limits); BUILD_PERF above has 1.06 s for a one-literal change, and the old content store
regenerated on every content edit.
Deploy: `dist/server` needs `dist/server.content.json` (copy of the cache file) when it runs on another machine or
path; requested from build-agent.

## Blood 0.0.22 evaluated against 0.0.19 (2026-12-24)

Private toolchain (`cli/scripts/agent/blood-0.0.22/install-private.sh`: own HOME, own `.cache/blood`; `~/.blood` and
the shared cache untouched), same tree, a fresh seed per toolchain, alternating `perf.sh cold` runs on the demo
(shared machine, load about 4), plus `--self-profile` of the seeded site compile (`agent/next-eval.sh`):

| | 0.0.19 | 0.0.22 |
|---|---|---|
| cold build, run 1 (noisy) | 30.71 s CPU, 27.49 s wall, 742 MB | 39.93 s CPU, 35.36 s wall, 730 MB |
| cold build, run 2 | 19.16 s CPU, 15.68 s wall, 728 MB | 19.20 s CPU, 15.66 s wall, 719 MB |
| site compile alone | 12.66 s wall, 13.46 s CPU, 747 MB | 13.76 s wall, 13.70 s CPU, 718 MB |
| check / stage / `fallback_full_stage` | 8.64 s / +315 MB / 1.40 s | 9.00 s / +339 MB / 1.61 s |

0.0.22 still re-stages every package on a new declaration (`fallback_full_stage` present, stage +339 MB), so the
#13 memory floor is unchanged; peak RSS is 1-4% lower, CPU and wall equal within noise. Breaking changes that hit
bloodstro: both committed `package.lock` files pin official packages to `refs/tags/v0.0.19` (`blood pkg update`
moves them to v0.0.22; kit has the updated locks), and pkg/http adds the body variant `SizedEmpty`, which makes the
exhaustive match in rt/src/middleware.blood `response_text` fail (`blood-0.0.22/rt-sizedempty.py`, a catch-all arm
that also compiles on 0.0.19). A project's generated `package.lock` from the old toolchain used to be reused after
an upgrade (it is only redone when a manifest is newer), which fails the build; the lock is now stamped with the
toolchain and its cache key includes it (build.blood `ensure_lock`, integrations runner lock). With those three
changes: CLI builds, unit 503/503, e2e 216/216 (including a project still holding a 0.0.19 lock).

## Build peak RAM (SCOREBOARD #13), 2026-12-24 17:30, 16-core machine

Cold demo build, HEAD 97c99cf, fresh seed: `BUDGET=0 bash cli/scripts/perf.sh cold` -> 14.26 s wall, 17.85 s CPU,
peak 934 MB (704 MB at the 11:18 measurement; the demo and framework grew since). Per stage
(`cli/scripts/agent/stageprof.sh`, seeded site compile alone, `--self-profile-json`): stage +447 MB (fallback_full_stage:
`layout_changed`), close +154 MB (peak 940 MB), release_for_emit -508 MB, emit peak 1075 MB without an object cache.
The site's own generated code is 288 KB of 7.6 MB staged Blood source (http 2.6 MB, image 1.4 MB, extras 0.7 MB,
tls 0.6 MB, md 0.4 MB, rt 0.4 MB, brotli 0.3 MB, content 0.3 MB, syntax 0.3 MB, yaml 0.2 MB), so the peak is set by
re-staging and closing the framework and packages, not by the site.

Tried, no gain:
- `blood-staging-experiment.py` (ask (a)) built into a private 0.0.19 compiler (`~/.cache/bs-build/blood-dev`; it needs
  its own std-store: `blood-dev build --std-store DIR` in the source copy, 116 s / 1.3 GB, then `BLOOD_STD_STORE=DIR`):
  "pub fn appended" and "new file" still end in `pending_decl` + fallback_full_stage. The seeded build takes the
  frozen-index branch (`edit.blood:471-484`, `checkout_bind_admit_added_indexed`), which the experiment does not change.
  Even when fixed, a site's first build adds files with structs/impls, which `checkout_plain_item` refuses, so the cold
  peak would stay.
- `blood check` before `blood build` on the seeded db: check 838 MB (`cold_store`), the build still `layout_changed`,
  996 MB.
Remaining levers are upstream (GAPS.md [build/blood]): admit added files with nominal items into a frozen checkout
under `blood build`, and bound emit by shard instead of the closed program.
