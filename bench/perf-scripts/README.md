# perf-agent scripts (private workspace: ~/.cache/bs-perf)

Kept here so the work survives a stop. All load runs go through `_work/bin/bsrun`, wrk -t2 -c32, max 10 s, label "profiling, shared machine".

- `rebuild.sh`: `bloodstro build` of the SSR demo copy in ~/.cache/bs-perf/site/.ssr (BLOODSTRO_HOME=~/.cache/bs-perf/fw = rt/content/extras/islands copy with the patches applied).
- `prof.sh PATH [shards]`, `prof2.sh PATH`: wrk run / `sudo -n perf record` of one worker (needs a `--symbols` build: `blood build site.main --symbols` in .bloodstro/gen).
- `variants.sh`, `pgo.sh`, `variants2.sh`, `varperf.sh`: --opt/--lto/--pgo comparison. PGO recipe: build `--pgo generate`, run `pgo.sh` (wrk on /, /blog, /about, css, woff2; kill -9 the supervisor so workers exit and write .profraw), `llvm-profdata merge`, build `--pgo use=merged.profdata`.
- `cmp2.sh`: byte-compare dist/server+client against a lone `app` (compiled) for pages, assets, accept-encodings, 304.
- `cold.py`, `rss.sh`: cold start to first 200 and RSS.
- `compile-e2e.sh`: `bloodstro build --compile` with a private CLI built from ws2 (HEAD + rt/patches/perf-0*.py).
- `embedtool/`: tiny package that appends the archive without the CLI (superseded by cli/src/compile.blood).
Harness: `bench/perf.py`. Patches: `bloodstro/rt/patches/perf-0*.py`. Progress: `_work/progress-perf.md`.
