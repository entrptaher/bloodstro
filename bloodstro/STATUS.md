# Bloodstro core status (rt, cli)

Build the CLI: `bash cli/scripts/build.sh` (private workspace copy `$BS_WS`, default ~/.cache/bs-build/core-ws, excludes extras). Binary: cli/out/bloodstro.
Unit + e2e: `bash cli/scripts/test.sh` (blood test 143 pass in private ws; then e2e.sh, 70 checks).
Proof for every row below: `bash cli/fixtures/e2e.sh` (exit non-zero on any failure) unless another command is given.

| feature | state | proof |
|---|---|---|
| static routes, [slug], [...rest], getStaticPaths | works | e2e "slug route", "rest route" |
| paginate (rt.paginate, paginate_paths_from) | works | e2e "paginate *"; rt unit test |
| redirects (pattern 301, 302), 404 page, endpoints GET/POST, middleware (early + after) | works | e2e |
| route priority (static > dynamic > rest) | works (router unit tests) | `blood test` |
| .bstro: named slots+fallback, class:list, set:html, scoped CSS, is:global, hoisted script, is:inline | works | e2e |
| define:vars (style: custom props on :root; script: const) | works | e2e "define:vars style" |
| md / mdx pages, content collections | works | e2e "md", "mdx", "collection" |
| islands: wasm build, manifest, loader only on island pages, /_bs/ fingerprints, application/wasm, hydration | works (hydration check flaky once under load) | e2e |
| static dist with .gz/.br; server mode ETag/304/HEAD/immutable/br+gz | works | e2e |
| dev: watch, rebuild, restart, SSE reload | works, edit to served ~1.0 s | manual loop, see timings |
| incremental build: one-page edit rebuilds one page | works (blood store); about.bstro edit: 2.1 s total (1.9 s blood build) | `bloodstro build` twice |
| no-change rebuild | 181 ms | same |
| island wasm cached by content digest, stale wasm pruned | works | `ls .bloodstro/assets/_bs` after repeated builds |
| new + static output build | works (`bloodstro new x && cd x && bloodstro build`, 4.2 s cold) | manual |
| scope class skipped on html/head/meta/title/link/script/style | works | e2e |
| [x] #4 output .Server renders on demand; `export prerender = true` opts in | works | e2e "server default:*" |
| [x] #8 endpoints opt out with `pub const prerender: bool = false` | works | e2e "endpoint prerender=*" |
| [x] #9 build-time content store (`site.content_store`, calls to `bloodstro.content.collection<T>` redirected) | works | e2e "content store:*" (src/content hidden while serving) |
| [x] #1/#2 MDX JS closures `(x) => <li/>`, `x => <li/>`, lowercase HTML passes through | works | e2e "mdx js closure*", unit test |
| [x] #3 `--output server|static`, `BLOODSTRO_OUTPUT` | works | e2e "--output*" |
| [x] #5 place expressions in props auto-cloned | works | e2e "borrowed prop*", unit test |
| [x] #6 static redirect pages from get_static_paths of the target route | works | e2e "static redirect*" |
| [x] #7 CLI forwards SIGTERM/SIGINT/SIGHUP (preview, dev) | works | e2e "SIG*" |
| [x] server shards: N processes on one port (SO_REUSEPORT), `--shards N`, default CPUs (max 8), 1 under --dev | works | e2e "server runs several processes"; wrk numbers in reply |

Known missing / partial: route priority beyond static>dynamic>rest not separately tested for mixed [slug] vs [...rest] collisions; `base` path option not covered by e2e; no `bloodstro dev` automated test (timings measured by hand); CSP/prefetch/i18n etc. live in extras (not core).

## Update (resume)
| feature | state | proof |
|---|---|---|
| [x] extras wired: html minifier (`compress_html`, default on, static output), brotli fallback via extras encoder when no `brotli` binary, `view_transitions`, `prefetch: "hover"` (fingerprinted `/_bs/bs-router.<hash>.js`, `/_bs/bs-prefetch.<hash>.js`, only when enabled), `security_headers` + `hsts_max_age`, `<Code>`, `<Image>`, `<Picture>` in .bstro | works | e2e "minify:*", "router/prefetch", "<Code>", "<Image>", "security headers on *", "extras brotli fallback" |
| [x] root `blood test` covers extras (package.lock relocked) | 198 pass | `cd bloodstro && blood test` |
| [x] second project builds/checks in one store (check uses a per-project store) | works | e2e "second project *" |
| [x] output files world-readable (`chmod -R u+rwX,go+rX`) | works | e2e "dist files not mode 0600" |
| [x] shards are restarted when they die (superseded by the supervisor row below) | works | e2e "dead shard replaced" |
| [x] `:global()` after descendant combinator, `define:vars` on script, Accept-Encoding `*` | works | css unit test, e2e "define:vars script value", util unit test |
| [x] ABI 2 island exports (weight request) | works | e2e island checks |

Known / not done: `<Image>` only works in prerendered pages (variants are written at render time and the running server does not reload its asset store); store seeding from a prebuilt store was tried and gave no measured gain (removed).

## Update (runtime + build backlog)
| feature | state | proof |
|---|---|---|
| [x] supervisor: the process the user starts owns the listening socket and runs no page code; workers (`--worker PID --listen-fd FD`) accept on the inherited socket and are restarted by a shell loop. A trap (out-of-bounds index in a page) ends one worker only | works. Limit: the request that traps gets a reset connection, not a 500 (Blood cannot catch traps) | e2e "trap: supervisor still alive", "trap --shards 1: no refused connection" (6 real traps in a page, 90 polls, supervisor pid alive) |
| [x] worker restart after `bloodstro build` replaced `dist/server` | works (restart uses the supervisor's `/proc/PID/exe`) | e2e "worker restarted although the binary file was replaced" |
| [x] redirects: 308 answers 308, `/old/` redirects, POST/PUT/DELETE/PATCH to a redirect answer 308 | works | e2e "redirect 308 *", "redirect slash form", "redirect POST is 308"; router unit test |
| [x] `ctx.rewrite(path)` from middleware (`return .Some(ctx.rewrite("/x"))`) and pages; URL unchanged, target route and its params re-run, up to 8 hops | works | e2e "middleware rewrite *", "page rewrite *" |
| [x] `build_format: .Directory | .File | .Preserve` | works (files are renamed after prerender) | e2e "build_format *" |
| [x] static params with spaces / non-ASCII | works | e2e "param with space prerendered", "param non-ASCII prerendered" |
| [x] `src/pages/500.bstro` (always written to `500.html`) answers failed renders with status 500 | works for render errors that are returned as errors | e2e "failed render *" |
| [x] OPTIONS on static files/pages answers 204 with `Allow`; Accept-Encoding weights (q-values, `*`, identity) | works | e2e "OPTIONS *", "q-values prefer gzip"; unit tests |
| [x] on-demand HTML minified (`compress_html`, comments kept like Astro; off under `--dev`); build minifier keeps comments | works. `rt/src/minify.blood` is a copy of `extras/src/minify.blood` (rt cannot depend on extras) | e2e "ssr html minified", "minify: comment kept" |
| [x] getStaticPaths props (`StaticPath.with_prop`, `Ctx.prop`), one-line `Config { inline_limit: 4096 }` | works (unit tests; conformance not re-run) | rt + project unit tests |
| [x] `bloodstro dev`: the CLI owns the socket, each successful build starts a new worker generation, the old one is retired after the new one is ready; a failed build keeps the old generation and every page answers 500 with an overlay (Blood look: design tokens, stamp, panel, fonts inlined) naming `file:line` | works. Limit: if the very first build fails there is no server yet (errors go to the terminal) | e2e "dev: *" (poller: 0 failed requests across two swaps and two failed builds) |
| [x] `bloodstro new` starter uses design tokens, components and fonts (copied into `public/design/`, source `cli/assets/design`, refresh with `cli/scripts/sync-design.sh`) | works | e2e "starter *" |

Not done / known: the HTML overlay is served for extension-less and `.html` paths only; the "hydrates in chromium" e2e check is flaky when the machine is loaded (passes alone).
