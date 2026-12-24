# perf-agent progress
- [done, patch pending rt-agent] per-request HTML minify replaced by byte scanner: SSR `/` 1277 -> 3262 req/s, p50 22.1 -> 7.6 ms (profiling, shared machine, wrk -t2 -c32 10 s, 1 worker on 3 pinned cores). Proof: bloodstro/rt/src/fastpath_tests.blood (blood test, 109 pass); 9 demo pages md5-equal before/after.
- [finding] only 1 worker runs (cache.enabled forces single worker); perf needs symbols: `blood build --symbols` + `sudo -n perf record`.
- [todo] static_serve/embed, compile.blood, worker count, release/lto/pgo, harness rows.
SCORE #1: 1277 req/s (my build, 1 worker, shared machine) -> 3262 (minify_fast, shared machine; needs rt-agent patch perf-01)
SCORE #2: p50 22.1 ms -> 7.6 ms (p99 noisy on shared machine: 236 -> 66 ms)
SCORE #4: worker RSS 12.4 MB -> 9.7 MB under wrk c32 (+3 MB supervisor); still < 15 MB
SCORE #3: static asset on stock http.serve_on, ONE worker, shared machine: css 52,887 req/s p99 2.72 ms; woff2 77,869 req/s p99 2.50 ms (load generator bound). Stock server is already io_uring; SSR cost is app code (minify 36%, per-request JSON decode in site/lib/posts, escaped_into).
SCORE #1: SSR `/` with cache off (all workers possible) + minify_fast, taskset 0-2, wrk -t2 -c32 10 s, shared machine: 1 worker 5,021 req/s; 3 workers 14,478 req/s (p50 2.11 ms, p99 8.60 ms); 6 workers 12,339 (p99 11.0 ms) => workers must be <= cores. Remaining per-request cost: minify_fast ~35%, site/lib/posts JSON decode per request, escaped_into. Target 30k needs zero-runtime-minify (request to compiler-agent) + demo data decoded once.
SCORE #2: p99 45.9 ms (round 1) -> 8.6 ms (3 workers, shared machine); target < 5 ms.
SCORE #4: RSS 12 MB per worker under load (3 workers ~36 MB total + 1 MB sup) -> NOTE: <15 MB per process holds; total across workers does not. Consider threads-in-one-process is not available; reduce per-worker RSS (store copies, response clones).
