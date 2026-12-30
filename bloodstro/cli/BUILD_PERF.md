# Build time and memory

Profile with `bash bloodstro/cli/scripts/perf.sh cold|warm|edit` (a scratch copy of the demo site, its own store and
`XDG_CACHE_HOME`, only downloaded `pkgs` kept). It prints user+sys CPU and peak RSS from `/usr/bin/time -v`, which
are robust to load; `BLOODSTRO_TIMING=1` adds per-phase timers (`[phase] ...`). These are profiling numbers, not the
final benchmark.

## Generated code size and per-file check time

Run these commands from the repository root with a built CLI and the Blood package cache populated.
The first command measures the committed demo and runs the size regression tests. The second command
also checks the selected files. Omit `UNIT_FILES` to check every source file, one invocation per file.

```sh
W="$PWD/_work/parity-runtime/units/perf"
BUDGET=0 bash bloodstro/cli/scripts/perf.sh sizes "$W"
BLOOD_JOBS=1 BUDGET=0 UNIT_FILES=site/routes.blood,site/c/pages__index.blood,site/caps.blood \
  bash bloodstro/cli/scripts/perf.sh units "$W"
cat "$W/units.tsv"
```

Both modes archive `bloodstro-demo` from HEAD into a temporary directory, run `bloodstro sync` and
write a tab-separated report. The native Blood helper under `scripts/units` counts all regular
`*.blood` files below `.bloodstro/gen/site`, including copied site modules and `package.blood`.
The manifest counts toward the size budget and is excluded from timing. Framework dependencies,
source maps and external strings live outside this tree. Some generated files contain absolute
paths, so use the same work directory to compare byte counts. `SITE=/path/to/project` selects
a different source tree and skips the demo-specific regression tests.

For each selected file, `units` runs `blood --self-profile-json check site/path.blood` in the
generated workspace with a fresh private compiler database. The report takes `check_ns` from
the profiler's `check` stage and `wall_ns` from the whole command. Each check includes the
file's transitive dependencies. Adding the times would count shared dependencies repeatedly.
A skipped file has no timing. A failed check or missing profiler stage fails the report.

### Demo measurement

On 2026-12-30, demo revision `93f38b3`, Blood 0.0.19 and one job produced **97 files, 5,026 lines
and 270,395 bytes**. The three selected checks below are single runs on a shared machine.

| File | Bytes | Lines | Check including dependencies | Command wall time |
|---|---:|---:|---:|---:|
| `site/routes.blood` | 57,788 | 723 | 6,832 ms | 7,801 ms |
| `site/c/pages__index.blood` | 5,416 | 122 | 3,348 ms | 4,388 ms |
| `site/caps.blood` | 237 | 4 | 3.36 ms | 956 ms |

The demo regression test limits growth to 105 files, 5,300 lines, 285,000 bytes total and 62,000 bytes
per file. These ceilings allow modest changes to the measured demo. The optimization targets of
**120 KiB total and 16 KiB per file remain unmet**. Both modes return 1 for an overrun of the
optimization targets unless `BUDGET=0` is set. The regression test still runs with that setting.

### Sharing generated route code

With the same 53-route demo (revision `572cfc0`) and work directory, `perf.sh sizes`
measured the following before and after sharing repeated page heads, static-path
expansion, route guards and the loader network bundle.

| Generated source | Before | After |
|---|---:|---:|
| All 97 files | 270,379 bytes | 244,337 bytes |
| Total lines | 5,026 | 4,856 |
| `site/routes.blood` | 57,788 bytes | 36,731 bytes |
| 70 files in `site/c/` | 153,451 bytes | 148,481 bytes |

Both versions built the same 269 output files and generated the same 86 source maps,
compared byte for byte. The largest file is still `site/routes.blood`. A single
`perf.sh units` check of that file, including its dependencies, took 7.20 s before and
7.10 s after on a shared machine. These samples establish source savings only.
The 120 KiB total and 16 KiB per-file targets remain open.

## What a cold build spends

Without a seed, a cold `bloodstro build` of the demo derives blood's std state (`k2-std`, about 9 s and 1.1 GB RSS),
then checks and compiles the framework packages (rt, http, content, islands, extras) before the site itself, and
compiles island wasm after the site binary.

## Changes

- Seed (`bloodstro/cli/scripts/seed.sh`, output `bloodstro/cli/out/seed`, ~290 MB, ~40 s, keyed by the `blood --version` line):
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

Targets: cold < 5 s (met with a seed), peak RSS < 450 MB (not met), warm one-page rebuild < 0.5 s (not met).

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
  unit (e.g. loaded from a data file the binary reads at start in dev), which is codegen.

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
does not help and why the cold peak stays around 555 MB (../GAPS.md). Islands: 5 demo islands cost 3.4 s CPU in
blood (the first 1.3 s with a full re-stage, then about 0.7 s each) plus 0.17 s each in wasm-opt; BLOOD_THREADS=1 and
BLOOD_JOBS=1 do not change it. A cold seeded demo build is therefore about 4 s CPU for the site, 4.2 s for the
islands and 1 s for the rest (9.2 s total, 3.4-4.4 s wall).

### What incremental staging would win (measured ceiling)

A staging benchmark (blood 0.0.19, BLOOD_JOBS=1, the demo's generated workspace, one database, each case
after the previous one, `blood --self-profile-json build site.main` under `/usr/bin/time`; 2026-12-24):

| case | `fallback` | stage | emit | process peak RSS | CPU |
|---|---|---|---|---|---|
| same project again | none | - | - | 226 MB | 1.3 s |
| one string literal edited in a page | none | +32 MB | +525 MB | 700 MB | 3.9 s |
| one `pub fn` appended to an existing page file | `pending_decl` | +315 MB (full) | +85 MB | 438 MB | 3.3 s |
| one new file with one plain `pub fn` | `layout_changed` | +316 MB (full) | +79 MB | 437 MB | 3.3 s |

The seeded cold compile peaks at 704 MB (stage +315 MB kept until `release_for_emit`, dispatch +242 MB, close
+113 MB). A compile with no fallback at all still peaks at 700 MB once it has page code to emit, in `emit`. So
staging added declarations incrementally would save the 1.6 s `fallback_full_stage` CPU but at most about 20 MB of
the cold peak, which cannot reach the 450 MB target. The memory floor is emit: for a one-literal edit it grows
by 525 MB, far more than the changed shard, and `emit_build_fn_shards` (`compiler/emit/shard/plan.blood:406`)
receives the whole closed program (`ClosedBundle`). That is the ask in ../GAPS.md.

## Dev text edits: static markup in a strings file

In `bloodstro dev` the compiler writes each unit's static markup to `<cacheDir>/strings/<unit>.txt` (outside the Blood
package; `<len>:<bytes>` chunks) and the page code reads it at render (`site.bs_strs.load(id, n)`), so a text-only
edit produces identical generated Blood and the dev loop skips `blood build`. Production builds keep the
markup as literals (the server binary must not depend on the project's cache directory).

Measured with `bloodstro/cli/scripts/devedit.sh` (a scratch copy of the demo site, `bloodstro dev`, edit the
`<h1>` of about.bstro, time until the new text is served; 4 edits, load ~2, nice 10, BLOOD_JOBS=2, 2026-12-24):

| CLI | edit -> served | dev log |
|---|---|---|
| before | 9.0 s, then 3.7 s, 3.7 s, 3.7 s | `rebuilt in 3614-8985 ms` (blood build each time) |
| after | 0.16 s, 0.30 s, 0.32 s, 0.17 s | `blood build skipped`, `rebuilt in 266-457 ms` |

`perf.sh edit` measures `bloodstro build` (production), which still compiles literals, so its number does not move
with this change.

## Content store as data

`site/content_store.blood` no longer holds the entries as Blood literals: the CLI writes them to
`<cacheDir>/content-store.json` and the generated `collection<T>` reads that file (first `<binary>.content.json`
next to the running binary, then the cache path). The generated unit is now 2.6 KB for the demo (was ~70 KB) and
depends only on the collection names, so a markdown edit leaves the generated Blood identical.
Measured on the demo (perf workdir after `perf.sh cold`, load ~7, 2026-12-24): after a one-line edit of a blog post,
`blood build` takes 75-82 ms (whole `bloodstro build` 3.6-3.9 s wall, the rest is outside blood). The before value
was not re-measured (CPU limits); the table above has 1.06 s for a one-literal change, and the old content store
regenerated on every content edit.
Deploy: `dist/server` needs `dist/server.content.json` (copy of the cache file) when it runs on another machine or
path.

## Blood 0.0.22 evaluated against 0.0.19 (2026-12-24)

A separate toolchain install (its own prefix, `HOME` and `.cache/blood`), the same tree, a fresh seed per toolchain,
alternating `perf.sh cold` runs on the demo (load about 4), plus `--self-profile` of the seeded site compile:

| | 0.0.19 | 0.0.22 |
|---|---|---|
| cold build, run 1 (noisy) | 30.71 s CPU, 27.49 s wall, 742 MB | 39.93 s CPU, 35.36 s wall, 730 MB |
| cold build, run 2 | 19.16 s CPU, 15.68 s wall, 728 MB | 19.20 s CPU, 15.66 s wall, 719 MB |
| site compile alone | 12.66 s wall, 13.46 s CPU, 747 MB | 13.76 s wall, 13.70 s CPU, 718 MB |
| check / stage / `fallback_full_stage` | 8.64 s / +315 MB / 1.40 s | 9.00 s / +339 MB / 1.61 s |

0.0.22 still re-stages every package on a new declaration (`fallback_full_stage` present, stage +339 MB), so the
memory floor is unchanged; peak RSS is 1-4% lower, CPU and wall equal within noise. Three breaking changes have to
be handled: both committed `package.lock` files pin official packages to `refs/tags/v0.0.19` (`blood pkg update`
moves them to v0.0.22); pkg/http adds the body variant `SizedEmpty`, which makes the exhaustive match in
rt/src/middleware.blood `response_text` fail (a catch-all arm compiles on both toolchains); and a project's
generated `package.lock` from the old toolchain used to be reused after an upgrade (it is only redone when a
manifest is newer), which fails the build, so the lock is now stamped with the toolchain and its cache key
includes it (build.blood `ensure_lock`, integrations runner lock). With those three changes the CLI builds, the
unit tests pass (503/503) and the end-to-end suite passes (216/216), including a project still holding a 0.0.19
lock.

## Build peak RAM, 2026-12-24 17:30, 16 cores

Cold demo build, fresh seed: `BUDGET=0 bash bloodstro/cli/scripts/perf.sh cold` -> 14.26 s wall, 17.85 s CPU,
peak 934 MB (704 MB at the 11:18 measurement; the demo and framework grew since). Per stage
(seeded site compile alone with `--self-profile-json`): stage +447 MB (fallback_full_stage:
`layout_changed`), close +154 MB (peak 940 MB), release_for_emit -508 MB, emit peak 1075 MB without an object cache.
The site's own generated code is 288 KB of 7.6 MB staged Blood source (http 2.6 MB, image 1.4 MB, extras 0.7 MB,
tls 0.6 MB, md 0.4 MB, rt 0.4 MB, brotli 0.3 MB, content 0.3 MB, syntax 0.3 MB, yaml 0.2 MB), so the peak is set by
re-staging and closing the framework and packages, not by the site.

Measured, no gain:
- A staging experiment built into a separate 0.0.19 compiler (`~/.cache/bs-build/blood-dev`; it needs
  its own std-store: `blood-dev build --std-store DIR` in the source copy, 116 s / 1.3 GB, then `BLOOD_STD_STORE=DIR`):
  "pub fn appended" and "new file" still end in `pending_decl` + fallback_full_stage. The seeded build takes the
  frozen-index branch (`edit.blood:471-484`, `checkout_bind_admit_added_indexed`), which the experiment does not change.
  Even when fixed, a site's first build adds files with structs/impls, which `checkout_plain_item` refuses, so the cold
  peak would stay.
- `blood check` before `blood build` on the seeded db: check 838 MB (`cold_store`), the build still `layout_changed`,
  996 MB.
Remaining levers are upstream (../GAPS.md): admit added files with nominal items into a frozen checkout
under `blood build`, and bound emit by shard instead of the closed program.

## Can a site build reuse a prebuilt framework library? (2026-12-24 19:30, blood 0.0.19)

Blood has no prebuilt Blood-library artifact. `blood build --emit` knows exe, dylib (a hot-reload image for an
`--export-rt` host), cdylib/staticlib (C ABI) and ir; dependencies are always source (`.Blood`, `.Path`, `.Git`;
docs/guide/packages.md). What a built dependency saves was measured with staged builds
with and without an unused dependency (a separate database and blood cache per case, BLOOD_JOBS=2, `/usr/bin/time` peak, `--self-profile-json` stages):

| case | wall | CPU | peak | stage |
|---|---|---|---|---|
| hello, no deps, cold | 0.56 s | 0.64 s | 158 MB | +44 MB |
| hello + `http` declared, never called, cold | 1.12 s | 1.58 s | 283 MB | +124 MB |
| app + rt path dep (rt, http, tls...), calls one rt fn, cold | 1.32 s | 1.70 s | 293 MB | +126 MB |
| same, string literal edited in app | 0.23 s | 0.20 s | 134 MB | +26 MB |
| same, new file with a struct added to app | 1.42 s | 1.56 s | 317 MB | +260 MB (full re-stage) |

So a dependency that is already built costs nothing extra only for body edits. Any added declaration in the app
re-stages every package it declares, whether its code is reached or not (http declared but unused: +125 MB), and
the re-stage costs more than the cold stage. A new site always adds declarations relative to the seed, so "stage only
the 288 KB of generated code" is out of reach without the upstream staging fix (../GAPS.md). The demo
now (seeded, `--dev`, stage breakdown from `--self-profile`): stage +415..431 MB, close +150, emit +87, peak 915-938 MB; with the seed the
framework objects are reused (5,749 of 8,030 emit shards hit), only staging is redone.
A seed project built with server output gives release builds of the demo
7,219 of 8,040 shard hits (a `--dev` seed gives 0), but its peak was 1,138 MB and the release timings mixed
shared and private blood caches, so no release number is claimed here; the demo builds with `--dev` (static).

Measurement trap: `valid_seed()` treats any value of `BLOODSTRO_NO_SEED` as "no seed", so
`BLOODSTRO_NO_SEED=0` also disables the seed; an earlier set of "seed vs no seed: no difference" runs was therefore
unseeded (25-27 s, 1.22-1.27 GB; seeded: 8.9-9.8 s, 942-1,000 MB). Also: blood auto-prunes `~/.cache/blood` (pkgs included) over
`BLOOD_CACHE_MAX_GB` (10 GB default); perf.sh now takes `PKGS=<complete pkgs dir>`.

## Dev cold start: the remaining seconds (2026-12-24 19:50)

Profile of the quick build (measured with a timing shim around `blood`, phases from BLOODSTRO_TIMING):
generate 558 ms (parse 234, copy_framework 188), islands planning 213-281 ms (of it the island seed database copy,
130 ms), site seed database copy 130 ms, blood 3.0 s (stage 1.0 s = fallback_full_stage, check 1.0 s, emit 0.7 s,
close 0.4 s, link 0.3 s). Cut on the bloodstro side:
- `write_if_changed`/`write_bytes_if_changed` used `std.sys.Fs.write`, which fsyncs the file and its directory
  (about 2 ms per file); generated files now use `std.sys.Fs.write_atomic` (temp file + rename, no fsync):
  copy_framework 188 -> 3 ms, generate 558 -> 242 ms.
- `prefetch_seed_dbs` (build.blood) starts both seed database copies in the background at the top of `prepare`;
  the site build claims its copy (`<db>.seed-site[-extras]`), island jobs wait for theirs inside the job script
  (`blood_args_job`): islands planning 213 -> 18-24 ms, no copy left on the critical path.
Result, `PKGS=... RUNS=3 BUDGET=0 bash bloodstro/cli/scripts/perf.sh devstart` at load 4.9: first 200 on / 2.78 / 2.82 / 2.80 s,
median 2.80 s (3.83 s at load 2.6 before these changes, same harness), all routes 8.9-10.9 s (11.5-15.0 s), restart
0.16 s. Astro dev: 3.29 s. What is left is blood itself (stage fallback and check of the quick subset: upstream).
Cold build (`perf.sh cold`, seeded): 8.9-9.8 s wall, 16.1-17.1 s CPU, 942-1,000 MB peak; RAM unchanged (staging floor).

## Static markup and warm edits (2026-12-30)

The production static generator writes its markup chunks under `<cacheDir>/gen/strings` in the
existing dev string format. The prerender process reads each component's chunks when rendering,
so a literal edit with the same chunk structure usually leaves the entire generated program
unchanged. Missing files and wrong chunk counts fail the render. Function-slot helpers still
compile their own literals. Templates containing `__S` keep their literals to avoid a name
collision. Server output continues to embed its markup. Deployments need only the static output
or the regular server artifacts.

The CLI still invokes Blood for static builds, so changes to expressions and dependencies go
through the compiler. Asset copies, CSS rewrites and compressed output use the same atomic
replacement as generated pages without syncing each reproducible file and its directory.
The demo comparison route now gets each snapshot filename from `get_static_paths`. It decodes
the selected JSON file once, avoiding two full collection decodes per rendered page.

### Controlled profile

Blood 0.0.19 (#5e13f0cd), `BLOOD_JOBS=1`, private demo and store on a busy shared machine.
The baseline used the existing CLI with the demo at c461811. The candidate used a private
release CLI built from that revision with ea2fe3d and 684b353, then the template from 0d79422.
After each switch I built once, then timed three visible About heading changes using
`/usr/bin/time` and `BLOODSTRO_TIMING=1`. Each edit appeared in the output.

| Warm build | Wall seconds, three runs | Median wall | Median peak RSS (KiB) |
|---|---|---|---|
| Baseline | 2.92, 2.58, 3.03 | 2.92 | 365620 |
| Static markup and atomic writes | 0.87, 0.94, 0.83 | 0.87 | 55788 |
| Plus single-snapshot lookup | 0.48, 0.46, 0.49 | 0.48 | 57508 |

All 189 output files matched byte for byte with the heading restored. A live render and a
static request both returned identical status and bytes before and after the snapshot change
for two valid comparison slugs and a missing slug. Generated Blood fell from 270570 to 235627
bytes in this workspace, with 48717 bytes in `routes.blood`. The 120 KiB total and 16 KiB unit
budgets remain open. The markup files are build inputs outside that source count.

### Budget check

`perf.sh edit` still appends a comment. `perf.sh textedit` changes the visible heading and
fails on stale demo output. To reproduce using a built CLI from the repository root, set
`BLOOD_JOBS=1` and run the following. `BUDGET=0` reports all misses while allowing the next
sample to run.

```sh
export BLOOD_JOBS=1 BUDGET=0
bash bloodstro/cli/scripts/perf.sh cold
for run in 1 2 3; do
  bash bloodstro/cli/scripts/perf.sh textedit
  bash bloodstro/cli/scripts/perf.sh edit
done
```

With a fresh private store and XDG cache, a cold build used 35.69 s CPU, 1100 MiB peak RSS,
76.38 s wall and 269 MiB of build caches. One-minute load averages ranged from 32 to 42.
The first three heading edits took 1.61, 0.63 and 1.67 s. In a subsequent alternating run
with load near 40, heading edits took 0.58, 0.65 and 0.60 s, and comment appends took 2.96,
0.68 and 0.51 s. The first comment adds a trailing markup chunk and changes the program.
The cold CPU and memory targets remain unmet. The 0.5 s warm target was reached in the
controlled run and missed under heavier load. These measurements do not establish an idle
benchmark result.
