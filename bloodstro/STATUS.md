# Bloodstro core status (rt, cli)

Build the CLI: `bash cli/scripts/build.sh` (private workspace copy /tmp/bs-core-ws, excludes extras). Binary: cli/out/bloodstro.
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

Known missing / partial: route priority beyond static>dynamic>rest not separately tested for mixed [slug] vs [...rest] collisions; `base` path option not covered by e2e; no `bloodstro dev` automated test (timings measured by hand); CSP/prefetch/i18n etc. live in extras (not core).
