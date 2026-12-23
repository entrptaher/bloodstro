# Benchmark harness

Measures a site (Astro now, Bloodstro demo later) with identical commands and writes JSON, then renders `RESULTS.md`.

```
bench/
  run.sh / run.py     orchestrator: one invocation = one site + one output kind -> results/<name>.json
  weight.mjs          Playwright: page weight per type (raw/gzip/brotli/transferred) + island behavior checks
  lh.mjs              Lighthouse (programmatic, headless Chromium from Playwright), median of N runs
  render.py           results/*.json -> RESULTS.md (bold = best per row, compares every JSON in results/)
  all-astro.sh        reproduces the Astro baseline (static, then SSR) and renders RESULTS.md
  ASTRO_FEATURES.md   feature matrix for parity
```

Tools used (all installed here): `hyperfine` (builds), `wrk` (throughput/latency), `curl` (TTFB), `nginx` (static file server for
static output), Playwright Chromium + Lighthouse (page weight, Lighthouse), `/usr/bin/time` (build peak RSS), `/proc` (server RSS).

## Interface a site must provide

| Item | Flag | Notes |
|---|---|---|
| Project directory | `--dir DIR` | cwd for every command below |
| Build command | `--build CMD` | produces the static dist dir or the server binary. Must be deterministic and exit 0. |
| Clean command | `--clean CMD` | removes build output and every cache, so the "cold build" is cold. For Blood: remove `dist`, `.bloodstro`, and the blood store (`blood`'s build cache dir). |
| Output kind | `--kind static\|ssr` | |
| Static: dist dir | `--dist DIR` | relative to `--dir`. Served by nginx with `try_files $uri $uri.html $uri/index.html =404` and `error_page 404 /404.html`, so both `about.html` and `about/index.html` layouts work. |
| Static: own server (optional) | `--start CMD` | a second variant "own" is measured too, using the framework's own static server on `--port`. |
| SSR: start command + port | `--start CMD --port N` | the server must listen on `127.0.0.1:N` and be ready to answer `/`. The harness starts it in its own process group and kills the group. |
| Dev command + port | `--dev CMD --dev-port N` | optional; must serve pages on `127.0.0.1:N`. Skipped when omitted. |
| Edit target | `--edit-file F --edit-url /blog/x` | a markdown post (relative to `--dir`) edited during rebuild and dev tests, and the URL it is served at. The file is restored afterward (and on exit). |
| Deploy paths | `--deploy-paths a,b` | summed for "deploy size" (e.g. `dist-ssr,node_modules` for Astro SSR, `dist` for a single binary plus client). |
| Extra env | `--env K=V,K=V` | applied to every command. `PATH` already includes `~/.blood/bin`. |

Other flags: `--name`, `--pages` (`path:status,...`, `any` accepts 200 or 404; default list is the whole demo route table),
`--load-pages` (default `/,/blog/why-static-first`), `--weight-pages`, `--lh-pages`, `--duration` (30), `--conns` (64),
`--threads` (4), `--build-runs` (5), `--lh-runs` (3), `--skip build,dev,serve,weight,lighthouse,size`, `--out`.

### What the harness measures

1. **Cold build**: `--clean`, then `--build`, N runs under `hyperfine` (mean/min/stddev), plus one run under `/usr/bin/time` for peak RSS.
2. **Warm rebuild**: `--build` again, nothing changed, 1 warmup + N runs.
3. **Per-post rebuild**: a newline-marker is appended to `--edit-file` before each run (hyperfine `--prepare`), then `--build`.
4. **Dev server** (3 runs, caches cleaned each time): time from spawn until `/` returns 200; first and second request to `--edit-url`;
   time from appending a unique marker to the post until that marker appears in the served page (polled every 10 ms); idle RSS of the process tree.
5. **Serve**: route table check (expected status per page), server start time, TTFB (200 `curl` samples with new connections, median and p95),
   `wrk -t4 -c64 -d30s --latency` per load page (after a 3 s warmup), RSS after start and peak during load (process tree, sampled every 0.5 s).
6. **Page weight**: Chromium loads each page, scrolls to the bottom (fires `visible`/`idle` islands), waits for network idle; every response body is
   measured by type: raw, gzip -9, brotli q11, and transferred bytes. Inline `<script>` bytes in HTML reported separately.
7. **Island checks** (generic selectors, so the Blood demo must expose them): `input[type=search]` on `/search` produces `a[href^="/blog/"]` results;
   `button[aria-label="Increment"]` + `output` on `/about`; `button[aria-label="Toggle theme"]` sets `document.documentElement.dataset.theme`.
8. **Lighthouse**: performance category, default mobile preset with simulated throttling, median of `--lh-runs`.
9. **Sizes**: bytes and file counts of `--dist` and `--deploy-paths`.

Machine info (`lscpu`, memory, kernel, tool versions) and the exact command list are stored in each JSON and printed at the bottom of `RESULTS.md`.

### Example: the Blood demo later

```bash
cd /home/ubuntu/dev/bench
./run.sh --name bloodstro-static --kind static --dir ../bloodstro-demo \
  --build "bloodstro build" --clean "rm -rf dist .bloodstro" \
  --dev "bloodstro dev --port 4403" --dev-port 4403 \
  --dist dist --deploy-paths dist --port 8082 \
  --edit-file src/content/blog/why-static-first.md --edit-url /blog/why-static-first --out results/bloodstro-static.json

./run.sh --name bloodstro-ssr --kind ssr --dir ../bloodstro-demo \
  --build "bloodstro build --output server" --clean "rm -rf dist .bloodstro" \
  --dist dist/client --deploy-paths dist/server,dist/client \
  --start "PORT=4404 ./dist/server" --port 4404 \
  --edit-file src/content/blog/why-static-first.md --edit-url /blog/why-static-first --skip dev --out results/bloodstro-ssr.json

python3 render.py        # RESULTS.md now has Astro and Bloodstro side by side per kind
```

Adjust the commands to whatever the CLI actually accepts. Content must be the same files (copy `astro-compare/src/content/blog`), the
route table must match (`/blog/page/2` etc., see CONTRACT.md), and `/404` plus unknown paths must return 404 (or `/404` may return 200 on a static host).

## Running order and noise

Run the harness alone: the load tests compete with the server for the same 6 cores, and anything else running (including a second harness run)
corrupts the numbers. `all-astro.sh` runs static then SSR sequentially. Static serving is nginx, a neutral server, so it measures the
output files; use the `--start` "own" variant to measure a framework's built-in static server.

## Astro twin specifics (`../astro-compare`)

* Static: `npx astro build` -> `dist-static/` (`build.format: 'directory'`, `trailingSlash: 'never'`, `inlineStylesheets: 'never'`).
* SSR: `ASTRO_OUTPUT=server npx astro build` -> `dist-ssr/` (`@astrojs/node` standalone), run with `HOST=127.0.0.1 PORT=4401 node dist-ssr/server/entry.mjs`.
* Islands are framework-free custom elements in component `<script>` tags (hydration timing implemented inside: load, idle via `requestIdleCallback`, visible via `IntersectionObserver`).
* `/sitemap.xml` is a hand-written endpoint (`@astrojs/sitemap` would emit `sitemap-index.xml`). `@astrojs/mdx` and `@astrojs/rss` are used.
