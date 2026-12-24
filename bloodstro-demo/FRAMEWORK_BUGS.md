# Framework bugs and gaps found while building the demo

Each item: where, repro, expected. Found with `bloodstro` built from `/home/ubuntu/dev/bloodstro/cli/out/bloodstro` (0.1.0).

## 1. MDX expressions must be Blood: JS arrow closures are rejected (blocks an unchanged content file)
- File: `bloodstro/content/src/mdx.blood` + `bloodstro/cli/src/codegen.blood` (`gen_markup_code`).
- Repro: `src/content/blog/mixing-components-and-data.mdx` (copied unchanged from the Astro twin) contains
  `export const checklist = ["a", "b"]` and `{checklist.map((item) => <li>{item}</li>)}`.
  Copy it to `src/pages/blog/` and run `bloodstro build`:
  `markup is only supported as ... list.map { x => <li/> } inside {}; found: checklist.map((item) => <markup>)`.
- Expected: accept the JS-style closure `(x) => <markup>` (and `x => <markup>`) in markup expressions as an alias of `{ x => ... }`,
  so MDX written for Astro builds. Workaround in the demo: `scripts/sync-mdx.sh` rewrites that single line in the generated page copy.

## 2. Raw HTML block tags in MDX are escaped as text
- File: `bloodstro/cli/src/gen.blood` (`mdx_compile(..., MarkdownOptions.default())`, `allow_html` is false) and `content/src/mdx.blood`.
- Repro: same file as above has a lowercase HTML block
  ```
  <ul>
    {checklist.map ...}
  </ul>
  ```
  Output is `<p>&lt;ul&gt;</p><li>..</li><p>&lt;/ul&gt;</p>` instead of `<ul><li>..</li></ul>`.
- Expected: in MDX, lowercase HTML tags are JSX elements and pass through (the Astro twin renders `<ul><li>Write the content</li>...</ul>`).
  MDX should always run with `allow_html: true`.

## 3. `--output server|static` CLI flag does not exist
- File: `bloodstro/cli/src/main.blood`; `bench/README.md` example calls `bloodstro build --output server`.
- Repro: `bloodstro build --output server` ignores the flag; the mode is only read (by text search) from `bloodstro.config.blood`.
- Expected: a flag (or env `BLOODSTRO_OUTPUT`) overriding `output`. The demo works around it with `scripts/build.sh static|server`.

## 4. `output: .Server` still prerenders every page unless each page says `export prerender = false`
- File: `bloodstro/cli/src/gen.blood` (`pre = !cfg.server || true`).
- Repro: build with `output: .Server`; `dist/client` contains all pages and the server answers them from files, never rendering.
- Expected (Astro semantics): `output: 'server'` makes pages on-demand by default, `export prerender = true` opts in. The `|| true` looks like a leftover.
  Demo workaround: `scripts/build.sh server` builds a staged copy with `export prerender = false` inserted in every page.

## 5. Ergonomics: component props that borrow need manual `.clone()`
- Passing `p.data.tags` / `p.id` (fields of a closure parameter) as a component prop fails with `BorrowedWrite` / `moved_read_param`
  (`site.c.pages__index.render ... mutating or dropping a borrowed slot`). The user must write `tags={p.data.tags.clone()}`.
- Expected: codegen clones non-`Copy` prop expressions when building `Props { ... }` (Astro props need no ceremony).

## 6. Static builds emit no page for pattern redirects
- File: `bloodstro/rt/src/prerender.blood` / `cli/src/gen.blood` (`prerender_paths`: only `is_static_pattern(rd.from)` redirects are written).
- Repro: `redirects: [Redirect { from: "/posts/[slug]", to: "/blog/[slug]" }]`, `output: .Static`, `bloodstro build`: `dist/posts/` does not exist, so a static host answers 404 for `/posts/why-static-first`.
  The Astro twin writes 14 meta-refresh pages (`dist-static/posts/<slug>/index.html`). Server output is fine (`301`, `Location: /blog/why-static-first`).
- Expected: expand `from` with the target route's `get_static_paths` and write one meta-refresh page per path.

## 7. Killing `bloodstro preview` / `bloodstro dev` leaves the server child running
- Repro: `bloodstro preview --port 4410 & kill $!` leaves `.bloodstro/bin/site --static ... --port 4410` alive and holding the port.
- Expected: the CLI forwards SIGTERM/SIGINT to its child (or the child exits when the parent dies).

## 8. Endpoints cannot opt out of prerendering; no way to make `/api/posts.json`, `/rss.xml`, `/sitemap.xml` on-demand in server output
- File: `bloodstro/cli/src/gen.blood` (`pre = true` for `PK_ENDPOINT`; `export prerender` is only read from `.bstro` units).
- Expected: `export const prerender = false`-style flag for `.blood` endpoints. Effect on the benchmark: in the SSR build these three are static files, in Astro SSR they run per request.

## 9. No process-lifetime content store: every SSR request re-reads and re-renders the collection
- `bloodstro.content.collection` reads and renders all 14 files per call, and Blood has no mutable global to hold the result between requests.
  An on-demand page therefore pays the markdown cost on each request (Astro SSR bundles the rendered content at build time).
- Expected: a build-time generated content module (entries as constants in the server binary), or a documented `Store`-like cell in `rt.State` that
  pages can read. See the SSR numbers in `bench/RESULTS.md`.

## 12. FIXED (636663b): a static `index` next to `[...rest]` in the same folder stops the server: "route conflict"
- `src/pages/r/index.bstro` + `src/pages/r/[...rest].bstro` builds, then the generated server exits at start with `route conflict`
  (the `_ =>` arm of `http.RouteConflict` in the generated main), so prerender fails for `/` with 500. Astro serves both: `/r` from
  `index`, `/r/a/b` from `[...rest]` (a rest param may be empty, but a static route has priority).
- Repro: a project with only `index.bstro`, `r/index.bstro`, `r/[...rest].bstro` (get_static_paths `rest=x/y`): `bloodstro build`
  prints `prerender failed for / (500)`; `.bloodstro/bin/site --port N` logs `route conflict`. Without `r/index` it builds.
- Still fails with a CLI built from HEAD (re-checked). Demo workaround: `/routes` has no `routes/[...rest]` (only `routes/docs/[...rest]`, which has no `docs/index`). Requested from compiler-agent.

## 13. FIXED in HEAD (stale shared CLI): bare first page of `[...page]` gets `ctx.path` with a trailing slash
- `src/pages/paginate/[...page].bstro` with `paginate_data_paths`: the page written to `paginate/index.html` sees `ctx.path == "/paginate/"`,
  so `<link rel="canonical">` is `https://fieldnotes.example/paginate/` although `trailing_slash: .Never`. Astro: `/paginate`.
- Seen with the shared `cli/out/bloodstro` of 03:51; a CLI built from HEAD gives `/paginate` (`demo_paginate.py` 5/5).

## 14. FIXED (static build now errors like Astro): static output silently drops `export prerender = false` pages
- With `output: .Static`, `src/pages/cookies.bstro` (`export prerender = false`) builds without a message and `dist/` has no
  `/cookies`; `bloodstro preview` still answers it on demand through `.bloodstro/bin/site --static`, with an empty `ctx.site`
  (canonical `/cookies`). A static host would 404. Astro 7.5.3 fails the build ("NoAdapterInstalled") for the same page.
- Demo: `/cookies` is checked against a server build (`demo_cookies.py` builds the demo with `output: .Server`). Requested from build-agent.

## 15. Not a bug, a difference: CSP hashes `is:inline` scripts
- Bloodstro hashes every inline script of the final page, so the layout's `<script is:inline>` theme snippet runs under the policy.
  Astro 7.5.3 `security.csp` leaves `is:inline` scripts out of `script-src` and Chromium blocks the snippet (`demo_cookies.py` checks both).

## 16. FIXED in HEAD (stale shared CLI): i18n on prerendered pages in server output: fallback redirect drops the query, default-prefix 404 has no Location
- Demo in `output: .Server` (pages prerendered), i18n `en` (no prefix) + `fr`, fallback `fr -> en`:
  `/fr/about?x=1` -> `302 Location: /about` (Astro: `/about?x=1`); `/en/hello` -> `404` without `Location` (Astro 7.5.3: `404` with `Location: /hello`).
  `/fr/about` -> `302 /about`, `/fr/nope`, `/fr`, `/hello`, `/fr/hello` are equal. rt's `rt_i18n.py` uses on-demand pages only, where both work.
- Seen with the shared `cli/out/bloodstro` of 03:51; a CLI built from HEAD passes `demo_i18n.py` 4/4.

## 17. FIXED (d02031f): `<Picture>` / `<Image>` write a `sizes` attribute without an image layout
- `<Picture src=... widths={[480, 960]} formats="webp" fallback="png" />` writes `sizes="(max-width: 960px) 100vw, 960px"` on the `<source>` and
  `<img>`. Astro 7.5.3 writes `sizes` only for `layout: "constrained" | "full-width"` (getSizesAttribute); with plain `widths` it has none.
  Everything else of the picture is equal (`demo_gallery.py`: types, srcset widths, fallback, alt, width/height, lazy/async; 12 files served at their widths).
- Requested from content-agent (low priority: the browser result is the same for full-width images).

## 18. CLOSED: the endpoint part was a demo bug (header pile-up fixed in rt e53733b): route cache: HIT responses are stored again, `X-Astro-Cache` headers pile up; endpoints never refresh after STALE
- Rule `/cache/now` (page) and `/api/time.json` (endpoint), `max_age: 5, swr: 30`, server output, CLI built from 1289ce0. Per request (all
  `X-Astro-Cache` headers): page `MISS`, `HIT,MISS`, `HIT,HIT,MISS`, (6 s) `HIT,HIT,STALE`, `HIT,MISS`. Astro: `MISS`, `HIT`, `HIT`, `STALE`, `HIT`.
  The bodies are right for the page (stale copy, then the refreshed one). The endpoint after STALE still serves the first body (Astro: the refreshed one).
- Looks like `State.seal` runs `cache_store` on the response `cache_lookup` returned (it already carries `X-Astro-Cache: HIT`), so each hit is
  re-stored with one more header. `rt_cache.py` reads only the first header (`r.h()`), so it does not see this.
- Proof: `demo_cache.py` (page and endpoint sequences, Chromium button). Requested from rt-agent.
- After e53733b (CLI from 583c1f0): one header, page sequence equals Astro. Still open: the endpoint after STALE keeps serving the first body
  (`MISS new, HIT, HIT, STALE copy#0, HIT copy#0`; Astro's last is the refreshed body). Re-requested.
- That remainder was the demo's endpoint: `http.Response.json(200, "{...}")` JSON-encodes the STRING, so every body was a quoted
  string without a `render` field and `demo_cache` read each response as "copy of #0" (rt-agent's analysis, REQUESTS.md e004347).
  The endpoint now sends the text with `application/json`, and `demo_cache` requires a JSON object: 3/3 (MISS, HIT, HIT, STALE old, HIT new).

## 19. FIXED (5b53753 + b3491a2; demo_styles 3/3): `.html` pages are not served as written: router head injected before `<!doctype>`, markup minified
- `src/pages/styles/plain.html` with `view_transitions: true`: `dist/styles/plain/index.html` starts with
  `<meta name="view-transition" content="same-origin"><script type="module" src="/_bs/bs-router....js"></script><!doctype html>`
  (content before the doctype puts the page in quirks mode) and newlines are removed (804 vs 698 bytes). Astro 7.5.3 writes the file byte for byte.
- Expected: no head injection and no minify for `.html` pages (or at least inject inside `<head>`). Proof: `demo_styles.py` ".html page served as written". Requested from compiler-agent.

## 20. FIXED (c165d11, demo uses `LiveLoad.thrown`): live collection loader error: message lacks Astro's prefix
- `get_live_collection` with `LiveLoad { error: "blood bank offline" }` gives `LiveCollectionError` with message `blood bank offline`.
  Astro 7.5.3, for a `loadCollection` that throws `new Error('blood bank offline')`: `LiveCollectionError` with message
  `Unexpected error loading collection bank: blood bank offline`. (A loader that *returns* `{ error }` gets its own error back unchanged.)
- Proof: `demo_live.py` "/live?t=fail". Requested from content-agent.

## 21. FIXED (5b53753; the gallery uses `op.get_image(...)?`): a page cannot propagate `bloodstro.extras.img.Error` from `get_image()`
- `let r = op.get_image(...)?` in a `.bstro` frontmatter is refused: `bloodstro.extras.img.Error` is not in the generated render function's
  `fails` row (std and content errors are). The gallery wraps it in `try`/`catch` with an empty result. Astro: a failing `getImage` fails the build.
- Requested from compiler-agent (add the extras error kinds to the page `fails` row, like `bloodstro.content.ContentError`).

## 22. FIXED (content 3685ce1 + compiler 0eb9e6e for .md images; data, images and fonts stay `prerender = true` like Astro; demo_cwd 3/3): On-demand pages read project files at request time (data collections, get_image, fonts, Markdown images)
- In server output every page renders on demand, and `data_collection`/`file_collection` (glob_raw/file_raw), `Optimizer.get_image` (`Fs.read` of
  the source image), `fonts.render_family` (font file) and the image step of on-demand `.md` pages read `src/...` relative to the working directory
  at request time. Started from another directory: `/data` and `/gallery` answer 500, `/fonts` loses its `@font-face`, `/gallery/notes` emits
  `src="../../assets/gallery/arterial.png"`. Astro bundles these at build time, so its server runs from anywhere.
- Demo: `/data`, `/gallery`, `/fonts` now `export prerender = true` (built once, also in server output); the home page and BenchCard read their
  JSON with build-time `import_raw`. Left: `.md` pages cannot be prerendered from frontmatter, so `/gallery/notes` still depends on the cwd.
- Proof: `demo_cwd.py` "--client <abs dist/client>" (66/67 paths equal, /gallery/notes differs). Requested from content-agent (snapshot data
  collections and optimized assets into the build like md collections) and compiler-agent (`prerender` for .md pages).

## 23. The server binary looks for `dist/client` relative to the working directory
- `cd elsewhere && /path/to/dist/server --port N`: every static file 404s (`/_bs/<css>`, `/favicon.svg`) and prerendered pages are not served
  (`/data` falls through to an on-demand render, 500). `rt/src/config.blood` says the default is "dist/client next to the binary", but
  `RunOpts.client` is the cwd-relative string `"dist/client"`. Astro's `entry.mjs` resolves its client dir from its own location.
- Proof: `demo_cwd.py` "from another cwd with no flags" (4 pages differ; with `--client` set they do not). Requested from rt-agent.

## 24. FIXED (82b28e6, demo switched to `bloodstro.rt.action_validated`): actions field rules cannot report several fields, and do not run when another field fails decoding
- `/contact` posts `name=&email=x&message=`. Astro 7.5.3 (Zod `z.object` with `.refine` rules) answers 400 with three fields:
  `name` and `message` ("Invalid input: expected string, received null") and `email` ("This is not an email address.").
  Bloodstro answers with the two decode errors only: the handler, where the rules live, never runs when decoding fails, and
  `ActionError.input(field, message)` holds one field, so even a handler could not return all three.
- Ask: a way to give an action per-field rules that run on the decoded fields next to the type errors (Zod's object
  semantics), or at least `ActionError.inputs(Vec<(field, message)>)`. Proof: `demo_actions.py` "every field bad" (10/11). rt-agent.
- Demo now: the contact action decodes every field as `Option<str>` and builds Zod's issues itself (invalid_type for a missing
  field, custom for a failed rule, schema order) into one `ActionError` (its fields are public). Body equal to Astro's, issues
  included: `demo_actions.py` 10/10. A helper in rt would save every site this code.

## 25. Middleware steps passed to `sequenceN` cannot use effects (no clock in a timing step)
- `sequence3(mut ctx, next, a, b, c)` takes plain `fn` values; a step declared `needs { std.sys.Clock }` is refused
  ("cannot pass named fn ... declares needs"), and a closure wrapper is refused too (fn callbacks capture no services).
  Astro's middleware steps are ordinary async functions (`performance.now()` in a timing step works).
- Demo: the timer wraps `sequence2(request_id, auth_gate)` inside `on_request` (which may use the clock); the twin uses
  `sequence(timing, requestId, authGate)` so the order is the same. Requested from rt-agent.

## 26. FIXED (c902ef7; demo_gallery 5/5): Markdown images come out as PNG where Astro writes WebP
- `/gallery/notes` (`![..](../../assets/gallery/arterial.png)`): Bloodstro writes `/_bs/img/arterial-<h>-960x640.png` (14225 B), Astro 7.5.3
  writes `/_astro/arterial.<h>.webp`. `imgmd.Options.format` defaults to `.Auto`, which picks the smallest of JPEG, lossless WebP and PNG
  (lossless WebP is 44862 B here), so a flat drawing stays PNG. Astro's default output format for local images, Markdown ones included, is
  WebP (lossy, quality 80), and the lossy encoder exists since 7264cfe. Seen with af022b3 and HEAD 7078d79; it passed (webp) with the CLI before.
- Proof: `demo_gallery.py` "Markdown images: same attributes (... webp) and text" (4/5). Requested from content-agent.

## 27. FIXED (8fa74e5, lightningcss like Vite; demo_frameworks needs no target normalization): Tailwind output minified for other browser targets than Astro's
- `/tailwind`: the tailwindcss binary's `--minify` output differs from @tailwindcss/vite in an Astro 7.5.3 build in three places:
  `abbr:where([title]){-webkit-text-decoration:underline dotted;...}` (Astro: no `-webkit-` copy), `@media (min-width:40rem)`
  (Astro: `@media (width>=40rem)`), and Astro ends the file with a newline. Rules, selectors and declarations are otherwise equal
  (6932 B vs 6889 B). Lightning CSS targets differ (Vite's build target vs the binary's defaults).
- Proof: `demo_frameworks.py` "the Tailwind CSS equals @tailwindcss/vite's rule for rule" normalizes exactly these two forms (the check
  passes only with that normalization). Requested from build-agent (pass Astro's targets, or note it in GAPS.md).
