# Tuned Astro track (ZERO-GAPS #45)

The strongest honest Astro deployment a skilled user would ship on this 16-core machine, measured against Bloodstro with the same cores
(server on 0-2, wrk on 3-5), the same wrk settings (64 connections, same URL mix) and the same machine. Everything here is a script, the
output is produced by `bench/final.sh --track tuned`, nothing is edited by hand.

Rule: **same site, same bytes.** Every tuned server must answer the 15 bench URLs, `/gallery`, `/fonts`, `/hooks`, every `/_image` URL of the
gallery and every file of `dist-ssr/client` exactly like the Node build (status, media type, md5 of the body after nonces are stripped;
`bench/astro_identity.py`). A change that alters the output is a different site, not a tuning. Static variants must serve the bytes of the
build output, and their br and gzip answers must decode to those bytes.

| file | what it is |
|---|---|
| `cluster.mjs` | one `@astrojs/node` server process per core on one port. Runs on Node and on Bun |
| `cluster-aot.mjs` | the same launcher with a constant import path, so `bun build --compile --aot` can follow it |
| `static-server.js` | prerendered site: files and their `.br`/`.gz` in memory, Bun.serve `reusePort`, `WORKERS` processes |
| `precompress.mjs` | writes `.br` (q11) and `.gz` (level 9) beside every text file of the static build |
| `../astro_tuned.py` | builds, runs the identity gates, starts each variant, hands it to the harness (`final.py`, `TRACK=tuned`) |

## Variants (the referee takes the best per row)

SSR, `ssr-3cores` (3 workers on cores 0-2) and `ssr-1core` (1 worker on core 0):
- `astro-tuned-node`: Node 24 (`npm install node@24`, `~/.cache/bs-perf/node24`) with `node:cluster`.
- `astro-tuned-bun`: Bun 1.5 runtime with the same launcher.
- `astro-tuned-bun-aot`: `bun build --compile --aot --trim --minify` of the launcher and the entry, with `--aot-order` from a recorded run.

Static (prerendered build, 3 workers):
- `astro-tuned-static-bun`: `static-server.js` on the Bun runtime.
- `astro-tuned-static-bun-aot`: the same file compiled with `--aot --trim --minify`.

## Tunings and why

| tuning | reason |
|---|---|
| one worker per core (`WORKERS` = cores of the server set, 3 here; 1 for the 1-core row) | Node and Bun run JavaScript on one thread. Stock Astro uses one process, so 2 of 3 cores idle. More workers than cores only adds context switches (the same limit Bloodstro's workers follow) |
| Node: `node:cluster`, round robin (default) | the primary accepts and hands each connection to a worker, so keep-alive connections spread evenly. `SCHED=none` (workers accept themselves) is available in `cluster.mjs` but can leave workers unevenly loaded |
| Bun: `node:cluster` | Bun listens with `SO_REUSEPORT` in every worker, the kernel spreads connections, no proxy process |
| `NODE_ENV=production` at run time | frameworks and libraries skip development checks and warnings |
| Node 24 for the Node variant | current LTS line; the build still runs on the system Node (build speed is not part of this track) |
| Bun 1.5 AOT, `--trim --minify` | machine code instead of JIT warm-up (cold start 0.03 s against 0.2 s), fewer unused Bun and Node APIs in the binary |
| `--compile-autoload-package-json` on every `bun build --compile` | default off; without it a compiled binary resolves external/native packages from `/$bunfs/root/...` and `/_image` fails with `MissingSharp` (500) instead of loading `sharp` from `node_modules` |
| `--aot-order` from a recorded run | profile-guided layout: the code the request path touches is placed together. Recorded once against `--aot-record-order` with the bench URL mix (`astro_tuned.cluster_order`), one file for the worker and one for the primary |
| no `--aot-allow-code-from-disk` | not needed: the sharp image endpoint, Shiki and the markdown pipeline are compiled in, and the identity gate proves `/_image` answers match |
| prerendered pages as files, precompressed `.br`/`.gz`, served from memory | no render, no compression per request. Brotli q11 is smaller than anything a server computes per request. Applies to the **static** rows: in the SSR rows the pages are rendered per request on purpose (the twin's middleware stamps `X-Request-Id`, `ssr_proof` checks it), so prerendering them would measure a different site |
| `Content-Encoding` by `Accept-Encoding` (br, then gzip, then identity), `Vary: Accept-Encoding` | what browsers send; correct caching behind a CDN |
| `Cache-Control: public, max-age=31536000, immutable` for `/_astro/*`, `max-age=0, must-revalidate` for the rest, `ETag` with `304` on `If-None-Match` | hashed asset names never change; pages revalidate cheaply |
| `Bun.serve({ reusePort: true })` x `WORKERS` | one process per core, no proxy in front |
| compressHTML | already Astro's default (`compressHTML: true`), nothing to set; the twin does not turn it off |
| HTTP keep-alive | Node's and Bun's defaults keep connections open (Node `keepAliveTimeout` 5 s, wrk reuses its 64 connections); nothing to tune that wrk would exercise |

## Left as the twin has it, on purpose

- `build.inlineStylesheets: 'never'` (the twin's config). `auto` would inline small CSS and change the HTML bytes of every page, which
  breaks the same-bytes rule. It is a content choice made by the twin, shared with Bloodstro's page-weight rows, not a deployment tuning.
- No nginx in front of the SSR servers: a proxy on the same 3 cores adds a hop; nginx has no brotli module on this machine. Static assets of
  the SSR deployment are served by the Astro entry (which sends `immutable` for `/_astro/`). The static track measures the tuned static server.
- Page weight, build time and dev rows are not part of this track (nothing about them is a deployment tuning); the stock track has them.

## Reproduce

```
bench/final.sh --track tuned                # idle machine; --quick for the tiny-fixture dry run
TRACK=tuned python3 bench/export.py         # results/final-tuned.json -> bench-tuned.json / .md
```
