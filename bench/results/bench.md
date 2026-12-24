# Benchmark results (2026-12-24)

Machine: Intel Core Processor (Haswell, no TSX), 6 vCPU, Ubuntu 26.04 LTS; Bloodstro 043f968 (dirty), Astro 7.5.3; load at start 2.74

**Correctness failures:** astro-bun-adapter:ssr-3cores: server never became ready; see /home/ubuntu/dev/bench/work/astro-bun-adapter-ssr-3cores.log; astro-bun-adapter:ssr-1core: server never became ready; see /home/ubuntu/dev/bench/work/astro-bun-adapter-ssr-1core.log

Missing (not measured in this run): cold build, cold build, CPU, rebuild, nothing changed, rebuild after one post edit, rebuild after one post edit, CPU, requests per second, / (3 cores), requests per second, / (1 core), time to ready, first byte, median, first byte, p95, latency under load, median, latency under load, p99, requests per second, static page, static latency under load, p99, server idle, server under load, cold build peak, static site folder, static site folder, no precompressed copies, server deploy folder, files to ship, static
