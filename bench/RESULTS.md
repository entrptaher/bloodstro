# Benchmark results

Rendered by an earlier version of `render.py` from the committed `results/*.json`, which `run.sh` wrote; the commands behind every number are listed at the bottom. The current `render.py` reads `results/final.json` from `final.sh` and lays the page out differently. Bold = best in row. Lower is better except throughput and Lighthouse score. Single machine, single run set; expect noise of a few percent.

## Machine

```
CPU(s):                                  6
Model name:                              Intel Core Processor (Haswell, no TSX)
Thread(s) per core:                      1
Core(s) per socket:                      1
Virtualization:                          VT-x
Hypervisor vendor:                       KVM
Virtualization type:                     full
L2 cache:                                24 MiB (6 instances)
L3 cache:                                96 MiB (6 instances)
NUMA node0 CPU(s):                       0-5
MemTotal:       11951452 kB
SwapTotal:             0 kB
kernel: Linux 7.0.0-28-generic x86_64
```

| Tool | Version |
|---|---|
| node | v26.13.1 |
| npm | 11.20.0 |
| wrk | wrk debian/4.1.0-4build3 [epoll] Copyright (C) 2012 Will Glozer |
| hyperfine | hyperfine 1.19.0 |
| nginx | nginx version: nginx/1.28.3 (Ubuntu) |
| chromium | Google Chrome for Testing 161.0.8219.4 |
| blood | /bin/sh: 1: blood: not found |

Date (UTC): 2026-12-23T16:10:07Z. Load average at start: 4.77 5.19 3.44 1/494 3287358.

## Build and dev

### Build time (wall clock, hyperfine)

| Metric | astro-7.5.3-ssr-node | astro-7.5.3-static | bloodstro-ssr | bloodstro-static |
|---|---:|---:|---:|---:|
| Cold build (clean outputs and caches), mean | **2.61 s** | 2.89 s | 13.24 s | 13.10 s |
| Cold build, min | **2.35 s** | 2.50 s | 12.20 s | 12.19 s |
| Cold build, stddev | 0.27 s | 0.33 s | 1.86 s | 0.66 s |
| Cold build, runs | 10 | 10 | 10 | 10 |
| Cold build peak RSS | 485.2 MB | **449.9 MB** | 951.5 MB | 938.7 MB |
| Warm rebuild, nothing changed, mean | 1.95 s | 2.03 s | **0.52 s** | 0.88 s |
| Rebuild after editing one post, mean | 2.04 s | 2.28 s | **0.50 s** | 0.87 s |

### Dev server (3 runs each, median shown)

| Metric | astro-7.5.3-ssr-node | astro-7.5.3-static | bloodstro-ssr | bloodstro-static |
|---|---:|---:|---:|---:|
| Start until `/` returns 200 (caches cleaned first) | n/a | **3.29 s** | n/a | 11.81 s |
| First request to a post page | n/a | 0.02 s | n/a | **0.00 s** |
| Second request to the same page | n/a | 0.01 s | n/a | **0.00 s** |
| Edit a post until new content is served (polled every 10 ms) | n/a | 0.53 s | n/a | **0.00 s** |
| Dev server RSS when idle | n/a | 501.9 MB | n/a | **6.2 MB** |

## Static output

### Throughput, latency, memory

wrk -t4 -c64 -d30s --latency, keep-alive, on the same machine as the server (they compete for CPU).

| Metric | astro-7.5.3-static (nginx) | bloodstro-static (nginx) | bloodstro-static (own) |
|---|---:|---:|---:|
| All routes return expected status | yes | yes | yes |
| Server start until ready | 0.02 s | **0.02 s** | 0.02 s |
| RSS after start | 31.0 MB | 30.9 MB | **11.1 MB** |
| `/` TTFB median (curl, new connection) | 0.34 ms | 0.32 ms | **0.31 ms** |
| `/` TTFB p95 | 0.67 ms | 0.64 ms | **0.53 ms** |
| `/` requests/s | 137,434 | **187,717** | 64,841 |
| `/` latency p50 | 0.35 ms | **0.20 ms** | 0.98 ms |
| `/` latency p99 | 4.62 ms | **1.70 ms** | **1.70 ms** |
| `/` latency max | 23.86 ms | **8.73 ms** | 11.25 ms |
| `/` non-2xx responses | 0 | 0 | 0 |
| `/` peak RSS during load | 31.0 MB | 30.9 MB | **11.8 MB** |
| `/blog/why-static-first` TTFB median (curl, new connection) | 0.37 ms | 0.30 ms | **0.29 ms** |
| `/blog/why-static-first` TTFB p95 | 1.96 ms | 0.57 ms | **0.54 ms** |
| `/blog/why-static-first` requests/s | 135,873 | **199,933** | 58,495 |
| `/blog/why-static-first` latency p50 | 0.39 ms | **0.29 ms** | 1.07 ms |
| `/blog/why-static-first` latency p99 | 4.48 ms | **1.59 ms** | 1.65 ms |
| `/blog/why-static-first` latency max | 22.58 ms | **9.16 ms** | 12.88 ms |
| `/blog/why-static-first` non-2xx responses | 0 | 0 | 0 |
| `/blog/why-static-first` peak RSS during load | 31.0 MB | 30.9 MB | **12.2 MB** |

### Size

| Metric | astro-7.5.3-static (nginx) | bloodstro-static (nginx) | bloodstro-static (own) |
|---|---:|---:|---:|
| Dist files | 57 | 115 | 115 |
| Dist size | **171 KB** | 551 KB | 551 KB |
| Deploy size (dist + runtime deps, see config) | **0.2 MB** | 0.5 MB | 0.5 MB |

## SSR / server output

### Throughput, latency, memory

wrk -t4 -c64 -d30s --latency, keep-alive, on the same machine as the server (they compete for CPU).

| Metric | astro-7.5.3-ssr-node (server) | bloodstro-ssr (server) |
|---|---:|---:|
| All routes return expected status | yes | yes |
| Server start until ready | 0.24 s | **0.01 s** |
| RSS after start | 141.6 MB | **6.4 MB** |
| `/` TTFB median (curl, new connection) | 2.28 ms | **1.18 ms** |
| `/` TTFB p95 | 2.80 ms | **1.53 ms** |
| `/` requests/s | 1,231 | **1,721** |
| `/` latency p50 | 48.70 ms | **36.70 ms** |
| `/` latency p99 | 161.31 ms | **45.88 ms** |
| `/` latency max | **801.50 ms** | 875.21 ms |
| `/` non-2xx responses | 0 | 0 |
| `/` peak RSS during load | 343.3 MB | **6.9 MB** |
| `/blog/why-static-first` TTFB median (curl, new connection) | 1.91 ms | **1.19 ms** |
| `/blog/why-static-first` TTFB p95 | 2.54 ms | **1.51 ms** |
| `/blog/why-static-first` requests/s | 1,648 | **1,802** |
| `/blog/why-static-first` latency p50 | 36.66 ms | **35.18 ms** |
| `/blog/why-static-first` latency p99 | 89.64 ms | **40.19 ms** |
| `/blog/why-static-first` latency max | **699.62 ms** | 884.52 ms |
| `/blog/why-static-first` non-2xx responses | 0 | 0 |
| `/blog/why-static-first` peak RSS during load | 306.4 MB | **7.3 MB** |

### Size

| Metric | astro-7.5.3-ssr-node (server) | bloodstro-ssr (server) |
|---|---:|---:|
| Dist files | 50 | 31 |
| Dist size | 687 KB | **261 KB** |
| Deploy size (dist + runtime deps, see config) | 127.2 MB | **2.4 MB** |

## Page weight (headless Chromium, every response body measured)

Raw bytes of the decoded body. gzip = level 9, brotli = quality 11, computed from the body, independent of what the server sent. Inline JS is already part of the HTML bytes. Requests count only same-origin responses.

### `/`

| Metric | astro-7.5.3-ssr-node (server) | astro-7.5.3-static (nginx) | bloodstro-ssr (server) | bloodstro-static (nginx) |
|---|---:|---:|---:|---:|
| html raw | **5.4 KB** | **5.4 KB** | 7.0 KB | 7.0 KB |
| css raw | 2.3 KB | 2.3 KB | **0.0 KB** | **0.0 KB** |
| js raw | **0.0 KB** | **0.0 KB** | 4.1 KB | 4.1 KB |
| wasm raw | **0.0 KB** | **0.0 KB** | 22.4 KB | 22.4 KB |
| other raw | 0.0 KB | 0.0 KB | 0.0 KB | 0.0 KB |
| inline JS in HTML (raw) | 0.4 KB | 0.4 KB | **0.2 KB** | **0.2 KB** |
| **total raw** | **7.7 KB** | **7.7 KB** | 33.6 KB | 33.6 KB |
| total gzip | **2.7 KB** | **2.7 KB** | 14.7 KB | 14.7 KB |
| total brotli | **2.2 KB** | **2.2 KB** | 12.9 KB | 12.9 KB |
| bytes actually transferred (server encoding as sent) | 7.8 KB | **3.1 KB** | 18.1 KB | 26.9 KB |
| requests | 5 | 5 | **3** | **3** |

### `/about`

| Metric | astro-7.5.3-ssr-node (server) | astro-7.5.3-static (nginx) | bloodstro-ssr (server) | bloodstro-static (nginx) |
|---|---:|---:|---:|---:|
| html raw | **3.3 KB** | **3.3 KB** | 4.3 KB | 4.3 KB |
| css raw | 1.8 KB | 1.8 KB | **0.0 KB** | **0.0 KB** |
| js raw | **0.0 KB** | **0.0 KB** | 4.1 KB | 4.1 KB |
| wasm raw | **0.0 KB** | **0.0 KB** | 55.7 KB | 55.7 KB |
| other raw | 0.0 KB | 0.0 KB | 0.0 KB | 0.0 KB |
| inline JS in HTML (raw) | 0.8 KB | 0.8 KB | **0.2 KB** | **0.2 KB** |
| **total raw** | **5.1 KB** | **5.1 KB** | 64.1 KB | 64.1 KB |
| total gzip | **2.2 KB** | **2.2 KB** | 29.7 KB | 29.7 KB |
| total brotli | **1.6 KB** | **1.6 KB** | 25.9 KB | 25.9 KB |
| bytes actually transferred (server encoding as sent) | 5.1 KB | **2.3 KB** | 28.9 KB | 59.6 KB |
| requests | **3** | **3** | 4 | 4 |

### `/blog`

| Metric | astro-7.5.3-ssr-node (server) | astro-7.5.3-static (nginx) | bloodstro-ssr (server) | bloodstro-static (nginx) |
|---|---:|---:|---:|---:|
| html raw | **5.5 KB** | **5.5 KB** | 6.9 KB | 6.9 KB |
| css raw | 2.1 KB | 2.1 KB | **0.0 KB** | **0.0 KB** |
| js raw | **0.0 KB** | **0.0 KB** | 4.1 KB | 4.1 KB |
| wasm raw | **0.0 KB** | **0.0 KB** | 22.4 KB | 22.4 KB |
| other raw | 0.0 KB | 0.0 KB | 0.0 KB | 0.0 KB |
| inline JS in HTML (raw) | 0.4 KB | 0.4 KB | **0.2 KB** | **0.2 KB** |
| **total raw** | **7.6 KB** | **7.6 KB** | 33.5 KB | 33.5 KB |
| total gzip | **2.6 KB** | **2.6 KB** | 14.7 KB | 14.7 KB |
| total brotli | **2.0 KB** | **2.0 KB** | 12.9 KB | 12.9 KB |
| bytes actually transferred (server encoding as sent) | 7.6 KB | **3.0 KB** | 18.0 KB | 27.0 KB |
| requests | 4 | 4 | **3** | **3** |

### `/blog/callouts-in-mdx`

| Metric | astro-7.5.3-ssr-node (server) | astro-7.5.3-static (nginx) | bloodstro-ssr (server) | bloodstro-static (nginx) |
|---|---:|---:|---:|---:|
| html raw | **5.4 KB** | **5.4 KB** | 7.5 KB | 7.5 KB |
| css raw | 2.6 KB | 2.6 KB | **0.0 KB** | **0.0 KB** |
| js raw | **0.0 KB** | **0.0 KB** | 4.1 KB | 4.1 KB |
| wasm raw | **0.0 KB** | **0.0 KB** | 22.4 KB | 22.4 KB |
| other raw | 0.0 KB | 0.0 KB | 0.0 KB | 0.0 KB |
| inline JS in HTML (raw) | 0.4 KB | 0.4 KB | **0.2 KB** | **0.2 KB** |
| **total raw** | **8.0 KB** | **8.0 KB** | 34.0 KB | 34.0 KB |
| total gzip | **3.2 KB** | **3.2 KB** | 15.0 KB | 15.0 KB |
| total brotli | **2.5 KB** | **2.5 KB** | 13.2 KB | 13.2 KB |
| bytes actually transferred (server encoding as sent) | 8.0 KB | **3.5 KB** | 13.2 KB | 27.4 KB |
| requests | 5 | 5 | **3** | **3** |

### `/blog/why-static-first`

| Metric | astro-7.5.3-ssr-node (server) | astro-7.5.3-static (nginx) | bloodstro-ssr (server) | bloodstro-static (nginx) |
|---|---:|---:|---:|---:|
| html raw | **5.5 KB** | **5.5 KB** | 7.0 KB | 7.0 KB |
| css raw | 2.2 KB | 2.2 KB | **0.0 KB** | **0.0 KB** |
| js raw | **0.0 KB** | **0.0 KB** | 4.1 KB | 4.1 KB |
| wasm raw | **0.0 KB** | **0.0 KB** | 22.4 KB | 22.4 KB |
| other raw | 0.0 KB | 0.0 KB | 0.0 KB | 0.0 KB |
| inline JS in HTML (raw) | 0.4 KB | 0.4 KB | **0.2 KB** | **0.2 KB** |
| **total raw** | **7.7 KB** | **7.7 KB** | 33.6 KB | 33.6 KB |
| total gzip | **3.2 KB** | **3.2 KB** | 15.2 KB | 15.2 KB |
| total brotli | **2.4 KB** | **2.4 KB** | 13.2 KB | 13.2 KB |
| bytes actually transferred (server encoding as sent) | 7.7 KB | **3.4 KB** | 18.2 KB | 27.4 KB |
| requests | 4 | 4 | **3** | **3** |

### `/search`

| Metric | astro-7.5.3-ssr-node (server) | astro-7.5.3-static (nginx) | bloodstro-ssr (server) | bloodstro-static (nginx) |
|---|---:|---:|---:|---:|
| html raw | **3.1 KB** | **3.1 KB** | 4.1 KB | 4.1 KB |
| css raw | 1.8 KB | 1.8 KB | **0.0 KB** | **0.0 KB** |
| js raw | **0.0 KB** | **0.0 KB** | 4.1 KB | 4.1 KB |
| wasm raw | **0.0 KB** | **0.0 KB** | 85.4 KB | 85.4 KB |
| other raw | 3.2 KB | 3.2 KB | 3.2 KB | 3.2 KB |
| inline JS in HTML (raw) | 1.0 KB | 1.0 KB | **0.2 KB** | **0.2 KB** |
| **total raw** | **8.1 KB** | **8.1 KB** | 96.8 KB | 96.8 KB |
| total gzip | **3.4 KB** | **3.4 KB** | 38.8 KB | 38.8 KB |
| total brotli | **2.6 KB** | **2.6 KB** | 33.5 KB | 33.5 KB |
| bytes actually transferred (server encoding as sent) | 8.1 KB | **3.6 KB** | 36.3 KB | 90.6 KB |
| requests | **4** | **4** | 5 | 5 |

### Island behavior checks (generic selectors)

search: typing in `input[type=search]` on `/search` shows a link to `/blog/*`. counter: two clicks on `button[aria-label="Increment"]` on `/about` shows 2 in the first `<output>`. theme: `button[aria-label="Toggle theme"]` sets `data-theme=dark`.

| Metric | astro-7.5.3-ssr-node (server) | astro-7.5.3-static (nginx) | bloodstro-ssr (server) | bloodstro-static (nginx) |
|---|---:|---:|---:|---:|
| search | pass | pass | pass | pass |
| counter | pass | pass | pass | pass |
| theme | pass | pass | pass | pass |

### Lighthouse (median of runs)

Lighthouse 13.9.1, mobile (default, simulated throttling), performance category only, localhost. With pages this small, scores saturate at 100 and FCP/LCP are dominated by Lighthouse's simulated throttling, so they do not separate frameworks.

| Metric | astro-7.5.3-ssr-node (server) | astro-7.5.3-static (nginx) | bloodstro-ssr (server) | bloodstro-static (nginx) |
|---|---:|---:|---:|---:|
| `/` performance score | 100 | 100 | 100 | 100 |
| `/` FCP | 905.51 ms | 909.31 ms | 613.06 ms | **609.61 ms** |
| `/` LCP | 905.51 ms | 909.31 ms | 613.06 ms | **609.61 ms** |
| `/` TBT | 0.00 ms | 0.00 ms | 0.00 ms | 0.00 ms |
| `/` CLS | 0.000 | 0.000 | 0.000 | 0.000 |
| `/` Speed Index | 905.51 ms | 909.31 ms | 613.06 ms | **609.61 ms** |
| `/` TTI | 905.51 ms | 909.31 ms | 613.06 ms | **609.61 ms** |
| `/blog/why-static-first` performance score | 100 | 100 | 100 | 100 |
| `/blog/why-static-first` FCP | 904.81 ms | 901.23 ms | 610.47 ms | **607.28 ms** |
| `/blog/why-static-first` LCP | 904.81 ms | 901.23 ms | 610.47 ms | **607.28 ms** |
| `/blog/why-static-first` TBT | 0.00 ms | 0.00 ms | 0.00 ms | 0.00 ms |
| `/blog/why-static-first` CLS | 0.000 | 0.000 | 0.000 | 0.000 |
| `/blog/why-static-first` Speed Index | 904.81 ms | 901.23 ms | 610.47 ms | **607.28 ms** |
| `/blog/why-static-first` TTI | 904.81 ms | 901.23 ms | 610.47 ms | **607.28 ms** |

## Commands

### astro-7.5.3-ssr-node

```
hyperfine --runs 10 --warmup 0 --export-json /tmp/bench-ylxp8nt8/cold.json --shell bash --style=basic --prepare rm -rf dist-ssr .astro node_modules/.astro node_modules/.vite npx astro build
rm -rf dist-ssr .astro node_modules/.astro node_modules/.vite
/usr/bin/time -f "%M %e" npx astro build
npx astro build
hyperfine --runs 10 --warmup 1 --export-json /tmp/bench-ylxp8nt8/warm.json --shell bash --style=basic npx astro build
hyperfine --runs 10 --warmup 1 --export-json /tmp/bench-ylxp8nt8/edit.json --shell bash --style=basic --prepare printf "\nedit-%s\n" $RANDOM >> src/content/blog/why-static-first.md npx astro build
npx astro build
rm -rf dist-ssr .astro node_modules/.astro node_modules/.vite
npx astro build
HOST=127.0.0.1 PORT=4401 node dist-ssr/server/entry.mjs
wrk -t4 -c64 -d30s --latency http://127.0.0.1:4401/
wrk -t4 -c64 -d30s --latency http://127.0.0.1:4401/blog/why-static-first
node weight.mjs http://127.0.0.1:4401 /,/blog,/blog/why-static-first,/blog/callouts-in-mdx,/about,/search
node lh.mjs http://127.0.0.1:4401 /,/blog/why-static-first 3
```

### astro-7.5.3-static

```
hyperfine --runs 10 --warmup 0 --export-json /tmp/bench-8teutbsc/cold.json --shell bash --style=basic --prepare rm -rf dist-static .astro node_modules/.astro node_modules/.vite npx astro build
rm -rf dist-static .astro node_modules/.astro node_modules/.vite
/usr/bin/time -f "%M %e" npx astro build
npx astro build
hyperfine --runs 10 --warmup 1 --export-json /tmp/bench-8teutbsc/warm.json --shell bash --style=basic npx astro build
hyperfine --runs 10 --warmup 1 --export-json /tmp/bench-8teutbsc/edit.json --shell bash --style=basic --prepare printf "\nedit-%s\n" $RANDOM >> src/content/blog/why-static-first.md npx astro build
npx astro build
rm -rf dist-static .astro node_modules/.astro node_modules/.vite
npx astro dev --host 127.0.0.1 --port 4402
rm -rf dist-static .astro node_modules/.astro node_modules/.vite
npx astro dev --host 127.0.0.1 --port 4402
rm -rf dist-static .astro node_modules/.astro node_modules/.vite
npx astro dev --host 127.0.0.1 --port 4402
rm -rf dist-static .astro node_modules/.astro node_modules/.vite
npx astro build
nginx -c /tmp/bench-8teutbsc/nginx.conf
wrk -t4 -c64 -d30s --latency http://127.0.0.1:8081/
wrk -t4 -c64 -d30s --latency http://127.0.0.1:8081/blog/why-static-first
node weight.mjs http://127.0.0.1:8081 /,/blog,/blog/why-static-first,/blog/callouts-in-mdx,/about,/search
node lh.mjs http://127.0.0.1:8081 /,/blog/why-static-first 3
```

### bloodstro-ssr

```
hyperfine --runs 10 --warmup 0 --export-json /tmp/bench-a8szwzbr/cold.json --shell bash --style=basic --prepare rm -rf dist .bloodstro .ssr /tmp/bs-bench-store scripts/build.sh server
rm -rf dist .bloodstro .ssr /tmp/bs-bench-store
/usr/bin/time -f "%M %e" scripts/build.sh server
scripts/build.sh server
hyperfine --runs 10 --warmup 1 --export-json /tmp/bench-a8szwzbr/warm.json --shell bash --style=basic scripts/build.sh server
hyperfine --runs 10 --warmup 1 --export-json /tmp/bench-a8szwzbr/edit.json --shell bash --style=basic --prepare printf "\nedit-%s\n" $RANDOM >> src/content/blog/why-static-first.md scripts/build.sh server
scripts/build.sh server
rm -rf dist .bloodstro .ssr /tmp/bs-bench-store
scripts/build.sh server
./dist/server --port 4404
wrk -t4 -c64 -d30s --latency http://127.0.0.1:4404/
wrk -t4 -c64 -d30s --latency http://127.0.0.1:4404/blog/why-static-first
node weight.mjs http://127.0.0.1:4404 /,/blog,/blog/why-static-first,/blog/callouts-in-mdx,/about,/search
node lh.mjs http://127.0.0.1:4404 /,/blog/why-static-first 3
```

### bloodstro-static

```
hyperfine --runs 10 --warmup 0 --export-json /tmp/bench-2k2sdfue/cold.json --shell bash --style=basic --prepare rm -rf dist .bloodstro .ssr /tmp/bs-bench-store scripts/build.sh static
rm -rf dist .bloodstro .ssr /tmp/bs-bench-store
/usr/bin/time -f "%M %e" scripts/build.sh static
scripts/build.sh static
hyperfine --runs 10 --warmup 1 --export-json /tmp/bench-2k2sdfue/warm.json --shell bash --style=basic scripts/build.sh static
hyperfine --runs 10 --warmup 1 --export-json /tmp/bench-2k2sdfue/edit.json --shell bash --style=basic --prepare printf "\nedit-%s\n" $RANDOM >> src/content/blog/why-static-first.md scripts/build.sh static
scripts/build.sh static
rm -rf dist .bloodstro .ssr /tmp/bs-bench-store
/tmp/bs-bench-bin dev --port 4403
rm -rf dist .bloodstro .ssr /tmp/bs-bench-store
/tmp/bs-bench-bin dev --port 4403
rm -rf dist .bloodstro .ssr /tmp/bs-bench-store
/tmp/bs-bench-bin dev --port 4403
rm -rf dist .bloodstro .ssr /tmp/bs-bench-store
scripts/build.sh static
nginx -c /tmp/bench-2k2sdfue/nginx.conf
wrk -t4 -c64 -d30s --latency http://127.0.0.1:8082/
wrk -t4 -c64 -d30s --latency http://127.0.0.1:8082/blog/why-static-first
node weight.mjs http://127.0.0.1:8082 /,/blog,/blog/why-static-first,/blog/callouts-in-mdx,/about,/search
node lh.mjs http://127.0.0.1:8082 /,/blog/why-static-first 3
/tmp/bs-bench-bin preview --port 8082
wrk -t4 -c64 -d30s --latency http://127.0.0.1:8082/
wrk -t4 -c64 -d30s --latency http://127.0.0.1:8082/blog/why-static-first
node weight.mjs http://127.0.0.1:8082 /,/blog,/blog/why-static-first,/blog/callouts-in-mdx,/about,/search
node lh.mjs http://127.0.0.1:8082 /,/blog/why-static-first 3
```
