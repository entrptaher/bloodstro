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
| one-page edit after a cold seeded build | 1.4 s | 1.9 s | 291 MB |

Targets (PARITY_PLAN.md): cold < 5 s, peak RSS < 450 MB, warm one-page rebuild < 0.5 s. Not met yet.
