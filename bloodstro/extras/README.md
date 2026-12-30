# bloodstro.extras

Astro-parity extras that sit beside the core runtime. Everything here is library code that core (rt/cli) calls;
nothing in this package starts a server.

Namespaces: `bloodstro.extras.{i18n,env,security,cookies,minify,compress,img,code,util}`.
The package depends on `image`, `brotli` and `bloodstro.content` (read-only, for the highlighter).

## Testing

```text
bash bloodstro/extras/scripts/standalone.sh test extras   # blood test in a private workspace copy of extras + content
bash bloodstro/extras/scripts/build-assets.sh             # re-minify the router and prefetch scripts after editing them (needs esbuild)
bash bloodstro/extras/test/browser/run.sh                 # router and prefetch in headless Chromium
```

`standalone.sh` leaves the shared `package.lock` untouched. The browser tests use Python Playwright with the
virtualenv in `../islands/.venv`.

## How core should call each piece

### Build pipeline order (static or server-build)
1. render page HTML,
2. `html = bloodstro.extras.minify.minify(html)` (config `compressHTML`),
3. CSP: `let c = Csp.strict(); c.hash_inline(html)`; then either `c.meta_tag()` into `<head>` (static) or keep `c` for the
   header (do this on the final HTML, since hashes cover exact script/style bytes; minify first),
4. write files, then `bloodstro.extras.compress.precompress_dir("dist/client", 256)` as the last build step
   (writes `.gz` and `.br` beside each text file only when at least 5% smaller; skips `.gz`/`.br`/images).

### Per request (server output)
```
let tag = security.etag(body)                       // strong ETag "<20 hex blake3>"
if security.if_none_match(req.header("if-none-match"), tag) { return 304 }   // handles W/, lists, *
resp.header("ETag", tag)
resp.header("Cache-Control", security.cache_control(path))   // /_bs/* immutable 1y, rest must-revalidate
for kv in security.security_headers(HeaderOptions { csp: .Some(c) }) { resp.header(kv.0, kv.1) }
// for static files prefer the precompressed sibling: pick .br if Accept-Encoding has br, else .gz, send Content-Encoding.
```
`security_headers` returns `(name, value)` pairs: X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy,
COOP, CORP, HSTS (set `hsts_max_age: 0` on plain-http dev servers) and `Content-Security-Policy` when `csp` is set.

### Cookies (`Astro.cookies`)
```
let ck = cookies.Cookies.from_header(req.header("cookie"))   // ctx.cookies
ck.get("sid") / ck.has("sid")
ck.set("sid", v, CookieOptions { http_only: true, secure: true, same_site: .Some("lax"), max_age: .Some(3600) })  // false = rejected (bad name/attr)
ck.delete("sid", "/", .None)
for h in ck.headers() { resp.add_header("Set-Cookie", h) }   // one header per cookie, do not join with commas
```

### Images (`<Image>` / `<Picture>`)
```
let op = img.Optimizer { out_dir: "dist/client/_bs/img", cache_dir: ".bloodstro/cache/img" }   // url_prefix defaults to /_bs/img/
let (html, variants) = op.img(src_bytes, "hero", img.Options { widths: [400, 800, 1600], alt: "...", format: .Auto, quality: 80 })
let (html, variants) = op.picture(src_bytes, "hero", opts, [.Webp], .Jpeg)
```
Needs `std.sys.Fs`. Files are `<stem>-<10 hex blake3 of output>-<w>x<h>.<ext>` under `/_bs/img/` (immutable-cacheable);
re-encodes are skipped through the disk cache keyed by source hash + size + format + quality + fit + matte.
`render(...)` is the pure (no files) variant. Formats: output jpeg (lossy 4:2:0), png, webp (lossy VP8 from
`imgwebp.blood`, lossless VP8L at quality 100), qoi, and `Auto` (smallest of jpeg/webp/png); input png, jpeg, gif
(first frame), webp, bmp, qoi, ppm. AVIF needs the optional `avifenc` binary (`BLOODSTRO_AVIFENC`, else `PATH`);
without it an `.Avif` request writes lossy WebP and a warning. EXIF orientation of a JPEG is applied before resizing.
Never upscales; `fit`: Cover, Contain, Fill, Inside; `width`/`height` attrs always emitted (no layout shift);
`loading="lazy" decoding="async"` by default, `priority: true` gives `eager` + `fetchpriority="high"`.

### Client router and prefetch (`<ClientRouter />`, `data-astro-prefetch`)
The sources are `assets/bs-router.js` and `assets/bs-prefetch.js`; `scripts/build-assets.sh` minifies them into
`assets/dist/bs-router.min.js` (7.2 KB raw, 3.0 KB gzip) and `assets/dist/bs-prefetch.min.js` (2.7 KB raw, 1.3 KB gzip).
Both minified files are committed, so a build that uses the router or prefetch needs no extra step; run the script
again after editing either source.
Core copies the minified files to fingerprinted `/_bs/bs-router.<hash>.js` (wrapped in a once-only guard) and
`/_bs/bs-prefetch.<hash>.js`, and emits
`<script src="..."></script>` in `<head>` of pages whose layout uses `<ClientRouter />` / enables prefetch.
- Router: intercepts same-origin `<a>` clicks, GET/POST forms, back/forward; opt out with `data-bs-reload`; keep an element
  across pages with `data-bs-persist="id"`; keep a head element with `data-bs-keep`; scripts run once per page load unless
  `data-bs-rerun`. Events on `document`: `bs:before-preparation` (cancelable), `bs:before-swap`, `bs:after-swap`, `bs:page-load`.
  `window.bsNavigate(url, {replace})`. Uses `document.startViewTransition` when present. Add `<meta name="view-transition" content="same-origin">`
  for cross-document transitions, and name elements with CSS `view-transition-name` (core maps `transition:name` to it).
- Prefetch: `data-bs-prefetch="tap|hover|viewport|load|false"` on links; `<meta name="bs-prefetch" content="hover">` plus
  `<meta name="bs-prefetch-all">` sets the default for links without the attribute. Honors Save-Data and 2g.
  With the router, prefetch warms the browser HTTP cache. Use `Cache-Control: private, no-store` on account pages. Alone it uses `<link rel=prefetch>`.
- Server contract: fetches carry `x-bs-router: 1` (and `x-bs-prefetch: 1` when prefetching); nothing needs to change in the
  response. A response that is not `text/html` makes the router do a normal navigation.

### Code component (`<Code code lang wrap inline />`)
```
code.render(src, code.Options { lang: "rust", line_numbers: true, mark: "2,4-6", title: "main.rs", wrap: false, inline: false })
```
Same `pre.bs-code` markup as markdown fences. Stylesheet: `bloodstro.content.highlight_css() + code.extra_css()` once in the global CSS.

### i18n and env
- `i18n.I18n` (`new`, `add_locale`, `url`, `absolute_url`, `relative_url_list`, `locale_for_host`, `preferred_locale(accept_language)`,
  `route_check(path, is_asset)` returning the middleware decision, `fallback_for`): Astro's `astro:i18n` helpers.
- `env.validate / env.load(fields, dir, mode)`: `astro:env` schema (`Field.str/num/int/flag/choice`, client vs server, secret vs public,
  `.env` layering). `Env.client_module()` emits the public client module source; `Env.secret_names()` for log redaction.
