# PARITY_PLAN row 95 (`inferSize`) + row 83 (`ctx` fields) — worker `t3-infersize-ctx`

Base: `e0bb41784a9bfa97e029e77b377786216285f9e2`
Branch: `t3/infersize-ctx-fields`

## Bottom line for `<Image inferSize>`

- **Out of the box in this commit (no lead patch needed):**
  - `bloodstro.loaders.net.infer_remote_size(url, cfg)` / `bloodstro.loaders.images.infer_remote_size(url, cfg)` and
    `remote_source(url, cfg)` fetch real URLs over HTTP (`http.ClientFetch` over TLS/DNS via `net.blood`) and probe real
    width/height/format. They enforce `image.domains` / `image.remotePatterns` on the initial URL and on EVERY redirect
    hop before fetching it (max 10 redirects = 11 requests, missing `Location` refused, non-image body refused).
  - `/_image` (and `/_bs/image` when configured) with `pub fn image()` in `bloodstro.config.blood` fetches allowed remote
    URLs over HTTP through `bloodstro.loaders.net.respond` and follows allowlisted redirects.
  - Frontmatter `infer_remote_size` calls in generated pages already get `std.sys.Net, Dns, Poll, TlsRoots, Clock, Random`
    via existing `gen.blood` `uses_loaders` -> `extend_net` (detected by `text.contains("bloodstro.loaders")`).
- **Needs the lead patch below:** `<Image src="https://..." inferSize={true} />` written directly in a template. Today
  `cli/src/builtins.blood` has no `inferSize` prop and calls `std.sys.Fs.read(props.src)` unconditionally, and a page using
  only `<Image>` without a `bloodstro.loaders` reference does not get `uses_loaders = true` (so no `bloodstro.loaders`
  dependency / `_fw/loaders` workspace member). `builtins.blood` is cross-owner (`compiler`) and `gen.blood` is forbidden
  for this worker, so neither was committed. The exact unified diff is below and was tested locally: `INFERSIZE_TPL=1`
  passed 17/17 in `content_infersize` and 11/11 in `compiler_builtins`.

## Owned changes

- `bloodstro/loaders/src/images.blood`
  - `fetch_remote`: validates normalized initial URL against `is_remote_allowed` before any request; manual redirect
    loop over `301/302/303/307/308`; resolves `Location` (relative or absolute) with `http.parse_url` +
    `http.resolve_location` + `normalize_remote_url`; checks `is_remote_allowed` before every next hop; refuses after
    10 redirects (11 requests total), on missing `Location`, on non-2xx final status, and caps bodies at `max_bytes`.
  - `remote_source` (new): one allowlisted fetch (32 MiB cap) + `bloodstro.content.image_info` probe returning
    `(bytes, width, height, format)`, failing with Astro-style `"Failed to get the dimensions for <url>."` when metadata
    is missing.
  - `infer_remote_size` now delegates to `remote_source` (still returns `(u32, u32, str)`).
  - `respond_with_fetch`: unchanged status contract — 403 on initial disallowed URL, 404 when fetch/redirect validation
    fails (including disallowed redirect target) or upstream is non-2xx. Note on status codes: Astro 7.5.3's active
    endpoint (`endpoint/shared.js`, imported by `endpoint/node.js:7` and `dev.js:6`, not legacy `generic.js`) returns
    **403** on a disallowed redirect (`DisallowedRedirectError` -> `kind: "forbidden"`, `shared.js:26,46-49,85`) and 502
    on fetch errors (`shared.js:88,93`). Blood returns **404** there because cross-owner
    `bloodstro/conformance/areas/security_advisories.py` GHSA-88gm-j2wx-58h6 explicitly asserts
    `r_priv.status == 404 and r_meta.status == 404`. Both return the error **before any request to the redirect target**
    (0 target fetches verified for both Blood and Astro). Flagging for the `security_advisories.py` owner in case they
    want to relax the assertion to `in (403, 404)` later; `security_advisories.py` was not edited.
- `bloodstro/loaders/src/net.blood`
  - Added `pub fn remote_source(url, cfg) -> (Vec<u8>, u32, u32, str)` wrapper providing `http.DnsLookup` and
    `http.ClientFetch(fetch_config())` (`allow_http: true`, `allow_private_ips: true` for build-time wrappers, matching
    the other `net.blood` wrappers; `/_image` keeps the `domains`/`remotePatterns` allowlist in front of every fetch).
- `bloodstro/loaders/src/images_tests.blood`
  - Stub tests (`http.Client.Stub` + `StubRoute`) for relative/absolute multi-hop redirects, unlisted host and unlisted
    port redirect targets refused, loop depth refusal, missing `Location` refusal, and `respond_with_fetch` 404 on
    disallowed redirect / 404 on loop.
- `bloodstro/conformance/areas/content_infersize.py` (new, 15 tests default env; +2 when `INFERSIZE_TPL=1`)
  - Static prerender suite with live local `OriginMock` (allowlisted `127.0.0.1:mport`, pathname `/img/*`) and `EvilMock`
    (unlisted `127.0.0.1:eport`) with hit counters; Astro 7.5.3 static twin built with `getImage({inferSize: true})` and
    `<Image inferSize>`; mocks are **stopped** before Blood preview starts to prove dims were fetched at build time.
  - Negative tests: unlisted port, unlisted redirect target, `169.254.169.254` metadata redirect, and out-of-pattern
    pathname all refused with 0 requests to the unlisted target (and Astro control build fails with 0 evil fetches).
  - Live server suite vs live Astro 7.5.3 `@astrojs/node` twin for `/infer?u=...` (`infer_remote_size` live HTTP) and
    `/_image` (allowlisted direct + redirect chain 200, unlisted port/path 403 with 0 fetches, redirect SSRF 0 target
    fetches, upstream 404 -> 404 on both).
- `bloodstro/conformance/areas/compiler_ctx_fields.py` (new, 8 tests)
  - Live Astro 7.5.3 node server twin with `envField` schema (`PUBLIC_LABEL` client/public, `PUBLIC_REGION`
    server/public, `PUBLIC_OPT` optional, `SECRET_TOKEN` server/secret) vs Blood `env_schema`.
  - Compares `<p id="m">` triple `routePattern | originPathname | url.pathname` against
    `ctx.route_pattern | ctx.origin_pathname() | ctx.path` on dynamic `[slug]`, query string, `[...rest]`, `/about`, and
    rewrite `/rw -> /blog/rewritten` (exact string equality with Astro on every case).
    - Note: Astro 7.5.3's `Astro.originPathname` carries a trailing slash (`/blog/alpha-123/`) while
      `Astro.url.pathname` is `/blog/alpha-123`; Blood's `origin_pathname_of` (`rt/src/server.blood:410`) produces the
      identical value.
  - `generator`: `ctx.generator()` == `"Bloodstro v0.1.0"` and matches regex `^Bloodstro v[0-9]+\.[0-9]+\.[0-9]+$`, vs
    Astro `Astro.generator` == `"Astro v7.5.3"`. Intentional brand difference; source `bloodstro/rt/src/ctx.blood:327`
    (`pub fn Ctx.generator(c: Ctx) -> str { "Bloodstro v0.1.0" }`). Astro's `<meta name="generator">` equivalent in test
    uses `<meta name="gen" content={...}>` and matches `ctx.generator()`. Method-call syntax is intentional in Blood
    (`ctx.generator()`, `ctx.origin_pathname()` are `pub fn Ctx.*` methods in `rt/src/ctx.blood:327,330`, `route_pattern`
    is a field at `rt/src/ctx.blood:102`; `Astro` is not a global in `.bstro`).
  - Public env: `ctx.env_str("PUBLIC_*")` (`rt/src/ctx.blood:407` -> `Env.get_str`, `rt/src/x_env.blood:300`) matches
    `import.meta.env.PUBLIC_*` and `astro:env/client` values from `.env` + process env, optional unset -> `"undefined"`.
  - Secret safety: canary `SECRET_TOKEN` value absent from rendered HTML, fetched `<script>` bodies, `/_bs/env-client.js`
    (and secret name absent there), Astro `dist/client` files, and Blood `dist/client` files; server endpoints using
    `getSecret('SECRET_TOKEN')` and `ctx.get_secret("SECRET_TOKEN")` (`rt/src/ctx.blood:412`) both return its length.
  - **Row 83 cross-owner security note (not edited — `rt`/`codegen` owned elsewhere):** `ctx.env_str(name)` does not
    reject secret field names at compile time. `validate_with(..., secrets = true)` stores secret values in `Env.values`
    (`rt/src/x_env.blood:260-280`), so `Env.get_str` (`x_env.blood:300-305`) will return a secret's value if a template
    calls `ctx.env_str("SECRET_TOKEN")` (rendering it into HTML). Today only the convention that templates use
    `ctx.env_str` for public names and `ctx.get_secret` on server endpoints prevents leaks; our test verifies secrets do
    not leak in normal usage. Recommend the rt/codegen owner reject `env_str`/`get_str` for `access: "secret"` schema
    fields (or make `env_str` return `.None` for non-`public` fields). In our tests we only passed public names to
    `ctx.env_str`.

## Astro 7.5.3 source citations

All under `astro/dist/assets/` (Astro 7.5.3, `/data/workspace/dev/astro-compare/node_modules/astro`):

- `utils/remoteProbe.js:13-38`: `inferRemoteSize` parses URL and throws `RemoteImageNotAllowed` if
  `!isRemoteAllowed(url, allowlistConfig)` before fetching; `:42-56` calls `fetchWithRedirects`; metadata probe throws
  on non-image data.
- `utils/redirectValidation.js:11-13`: `redirectLimit = 10`, throws `onMaxRedirectsExceeded` when `redirectLimit <= 0`
  (so at most 11 HTTP requests: initial + 10 redirect hops). `:18-24` redirect statuses `301, 302, 303, 307, 308` (304
  excluded). `:26-28` missing `Location` throws. `:31-37` resolves `new URL(location, urlString)` and throws
  `onDisallowedRedirect` when `!isRemoteAllowed(redirectUrl, ...)` before the next fetch. `:45` decrements
  `redirectLimit - 1`.
- `internal.js:70-90` (`getImage`): `if (resolvedOptions.inferSize)` checks `isRemoteAllowed` (`:73`), probes remote size
  (`:80`), then `resolvedOptions.width ??= result.width` (`:81`), `resolvedOptions.height ??= result.height` (`:82`)
  and `resolvedOptions.format ??= resolveDefaultOutputFormat(result.format)` (`:86`), and `delete resolvedOptions.inferSize` (`:71`) so
  `inferSize` is never emitted as an `<img>` attribute. Because `??=` runs before aspect-ratio inference, `<Image
  width={40} inferSize>` on a 64x37 image yields `width=40 height=37` (full source height, NOT 40x23) — our lead patch
  reproduces this exactly (`INFERSIZE_TPL` div `c` tests `width={40}` on a 64x37 source).
- `services/service.js:22-52`: `verifyOptions` (`MissingImageDimension` at `:49-50`) requires dimensions for remote
  non-inferSize images.
- `endpoint/shared.js:22-56` (`loadRemoteImage`) and `:58-97` (`handleImageRequest`): initial disallowed URL 403
  (`:79`), disallowed redirect 403 (`:26,46-49,85`), non-SVG->SVG 403 (`:73`), upstream 404 -> 404 / other status -> 502
  (`:88`), fetch error -> 502 (`:93`). Wired into node server via `endpoint/node.js:7` and dev via `endpoint/dev.js:6`.

Blood citations:
- `bloodstro/rt/src/ctx.blood:102` (`route_pattern`), `:327` (`generator`), `:330` (`origin_pathname`), `:407`
  (`env_str`), `:412` (`get_secret`).
- `bloodstro/rt/src/x_env.blood:260-280` (`validate_with` secret values in `Env.values`), `:300-305` (`Env.get_str`),
  `:327-330` (`Env.get_secret`).
- `bloodstro/rt/src/server.blood:410` (`origin_pathname_of`).

## Exact commands and results (clean tree, final commit content)

Env for every heavy command (re-applied per Bash call):

```bash
source ops/wt-setup.sh infersize-ctx && export PATH=/data/workspace/dev/_work/bin:$PATH
export TAILWINDCSS=$HOME/.cache/bs-build/bin/tailwindcss
export LIGHTNINGCSS=$HOME/.cache/bs-build/lcss/node_modules/lightningcss-cli/lightningcss
export BLOOD_CACHE_MAX_GB=10 BS_TIMEOUT=1150
```

1. Loaders unit tests (with stubbed redirects):

```bash
(cd bloodstro/loaders && bsrun bash scripts/standalone.sh test)
# -> ok listed=0 picked=228 executed=66 passed=228 failed=0 skipped=0 refused=0 cached=162
```

2. Clean-tree conformance (default env, `INFERSIZE_TPL` unset, clean rebuilt CLI, `NOBUILD=1 CONF_FW=worktree`):

```bash
ONLY=content_infersize,compiler_ctx_fields,security_advisories,content_imgsvc,content_images,rt_ctx,content_r6_img,compiler_builtins \
  NOBUILD=1 CONF_FW=worktree BLOODSTRO=$PWD/bloodstro/cli/out/bloodstro CONF_PORT_OFFSET=6000 \
  bsrun bash bloodstro/conformance/run.sh
# -> == 105 pass, 0 fail, 0 skipped ==
#    compiler_builtins 11/11, compiler_ctx_fields 8/8, content_images 10/10, content_imgsvc 8/8,
#    content_infersize 15/15, content_r6_img 23/23, hermetic 1/1, rt_ctx 4/4, security_advisories 25/25
```

Archived `RESULTS.md` copies (including intermediate runs): `~/.cache/bs-infersize-ctx/RESULTS-*.md`.

3. CLI test script (run once on the clean tree):

```bash
bsrun bash bloodstro/cli/scripts/test.sh
# -> query-v2 test scope=workspace: picked=605 executed=605 passed=605 failed=0 skipped=0 refused=0
# -> dev quick build checks: 243 checks, 0 failed
```

4. Lead patch verification (applied temporarily, then reverted and clean CLI rebuilt):

```bash
git apply <patch below>
bsrun bash bloodstro/cli/scripts/build.sh   # ok: built bloodstro.cli.main
INFERSIZE_TPL=1 ONLY=content_infersize,compiler_builtins NOBUILD=1 CONF_FW=worktree \
  BLOODSTRO=$PWD/bloodstro/cli/out/bloodstro CONF_PORT_OFFSET=6000 bsrun bash bloodstro/conformance/run.sh
# -> == 29 pass, 0 fail, 0 skipped ==
#    compiler_builtins 11/11, content_infersize 17/17 (15 default + 2 <Image inferSize> template tests), hermetic 1/1
#    Result saved at ~/.cache/bs-infersize-ctx/RESULTS-infertpl.md
```

## Cross-owner patch for lead (`cli/src/builtins.blood` + `cli/src/gen.blood`)

Why two files:
- `builtins.blood`: add `inferSize: bool = false` to `IMAGE_PROPS` (codegen maps `inferSize` -> field `inferSize` via
  `field_name` underscore normalization of hyphens only, so `inferSize` needs no `codegen.blood` change); add `IMG_SIG`
  with `std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots` (SIG's existing Clock/Random/Fs/Process cover the rest of
  `net.remote_source`); in `image_body` read `icfg` first, fetch remote `http://`/`https://`/`//` sources via
  `bloodstro.loaders.net.remote_source` (allowlist + HTTP fetch in one helper, errors -> `ContentError`), probe
  `bloodstro.content.image_info` when `is_remote && props.inferSize`, and fill missing `width`/`height` with source dims
  (`??=` semantics matching `internal.js:81-86`); `.Auto` format already maps SVG -> SVG and others -> WebP
  (`img.blood:220-223 default_fmt`), matching `resolveDefaultOutputFormat`.
- `gen.blood`: one line `if uses_builtins { uses_loaders = true }` immediately before `if uses_loaders { uses_extras = true }`
  (was line 2309 at base `e0bb417`; in case concurrent `gen.blood` edits shift the line number, anchor on that exact
  statement inside `generate`). This adds `_fw/loaders` to the workspace, `bloodstro.loaders` to the site package deps,
  and `extend_net` to `site/builtins_*.blood` modules. `IMG_SIG` lists Net/Dns/Poll/TlsRoots explicitly anyway because
  `extend_net` matches only the `NEEDS` row strings, not `SIG`.

Apply + verify + revert instructions: `git apply` the diff, `bsrun bash bloodstro/cli/scripts/build.sh`, run the
`INFERSIZE_TPL=1` command above, and keep the two files committed from the owning worker.

```diff
diff --git a/bloodstro/cli/src/builtins.blood b/bloodstro/cli/src/builtins.blood
index 7a18ea5..31f56f5 100644
--- a/bloodstro/cli/src/builtins.blood
+++ b/bloodstro/cli/src/builtins.blood
@@ -36,6 +36,7 @@ fn head(ns: str) -> str {
 }
 
 const SIG: str = "(mut out: http.HtmlBuf, mut ctx: bloodstro.rt.Ctx, props: Props, slots: bloodstro.rt.Slots) needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process } fails { std.sys.IoError, bloodstro.content.ContentError, std.NotFound, std.Malformed, std.json.Bad }"
+const IMG_SIG: str = "(mut out: http.HtmlBuf, mut ctx: bloodstro.rt.Ctx, props: Props, slots: bloodstro.rt.Slots) needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process, std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots } fails { std.sys.IoError, bloodstro.content.ContentError, std.NotFound, std.Malformed, std.json.Bad }"
 
 /// `site/builtins_code.blood`: `<Code code={src} lang="rust" line_numbers mark="2,4-6" title="main.rs" wrap inline />`.
 pub fn builtin_code_source() -> str {
@@ -47,22 +48,26 @@ pub fn builtin_code_source() -> str {
     s
 }
 
-const IMAGE_PROPS: str = "pub struct Props { src: str, alt: str = \"\", width: u32 = 0, height: u32 = 0, widths: Vec<u32> = [], densities: Vec<u32> = [], format: str = \"\", quality: u32 = 80, fit: str = \"cover\", sizes: str = \"\", class: str = \"\", loading: str = \"lazy\", decoding: str = \"async\", priority: bool = false, background: u32 = 0xffffff, formats: str = \"webp\", fallbackFormat: str = \"\", fallback: str = \"\", layout: str = \"\", objectFit: str = \"\", object_fit: str = \"\", position: str = \"\" }\n\n"
+const IMAGE_PROPS: str = "pub struct Props { src: str, alt: str = \"\", width: u32 = 0, height: u32 = 0, widths: Vec<u32> = [], densities: Vec<u32> = [], format: str = \"\", quality: u32 = 80, fit: str = \"cover\", sizes: str = \"\", class: str = \"\", loading: str = \"lazy\", decoding: str = \"async\", priority: bool = false, background: u32 = 0xffffff, inferSize: bool = false, formats: str = \"webp\", fallbackFormat: str = \"\", fallback: str = \"\", layout: str = \"\", objectFit: str = \"\", object_fit: str = \"\", position: str = \"\" }\n\n"
 
 /// Shared body of `<Image>` and `<Picture>`: options from props plus the config's `pub fn image()` defaults (Astro's
 /// `image.layout`, `image.objectFit`, `image.objectPosition`, `image.breakpoints`, `image.dangerouslyProcessSVG`,
-/// `image.service`), source file read from the project, files written to `<out>/_bs/img/`.
+/// `image.service`), local source read from the project, remote (`http:`/`https:`/`//`) source fetched over HTTP with
+/// `image.domains`/`remotePatterns` enforced (and probed dims with `inferSize`, like Astro `getImage`), files written to `<out>/_bs/img/`.
 fn image_body(picture: bool, cfg_ns: str, has_img_cfg: bool) -> str {
     let tag: str = if picture { "Picture" } else { "Image" }
-    let b = "    let bytes = std.sys.Fs.read(props.src.clone())?\n"
+    let b = ""
     if has_img_cfg { b.push("    let icfg: bloodstro.extras.imgsvc.ImageConfig = $cfg_ns.image()\n") } else { b.push("    let icfg = bloodstro.extras.imgsvc.ImageConfig {}\n") }
+    b.push("    let is_remote = props.src.starts_with(\"http://\") || props.src.starts_with(\"https://\") || props.src.starts_with(\"//\")\n")
+    b.push("    let bytes: Vec<u8> = if is_remote { try { let r = bloodstro.loaders.net.remote_source(props.src, icfg.clone())?; r.0 } catch { e => fail bloodstro.content.ContentError { path: props.src.clone(), message: e.message.clone() } } } else { std.sys.Fs.read(props.src.clone())? }\n")
+    b.push("    let (src_w, src_h) = if is_remote && props.inferSize { match bloodstro.content.image_info(bytes) { .Some(ii) => (ii.width.to_u32(), ii.height.to_u32()), .None => fail bloodstro.content.ContentError { path: props.src.clone(), message: \"Failed to get the dimensions for $${props.src}.\" } } } else { (0u32, 0u32) }\n")
     b.push("    let stem = bloodstro.rt.file_stem(props.src)\n")
     b.push("    let fit: bloodstro.extras.img.Fit = if props.fit == \"contain\" { .Contain } else if props.fit == \"fill\" { .Fill } else if props.fit == \"inside\" || props.fit == \"scale-down\" { .Inside } else { .Cover }\n")
     b.push("    let fmt = bloodstro.extras.img.parse_format(props.format) ?? .Auto\n")
     b.push("    let layout = if !props.layout.is_empty() { props.layout.clone() } else if !icfg.layout.is_empty() { icfg.layout.clone() } else { \"none\" }\n")
     b.push("    let o_fit = if !props.objectFit.is_empty() { props.objectFit.clone() } else if !props.object_fit.is_empty() { props.object_fit.clone() } else if props.fit == \"fill\" || props.fit == \"contain\" || props.fit == \"scale-down\" { props.fit.clone() } else { icfg.object_fit.clone() }\n")
     b.push("    let o_pos = if !props.position.is_empty() { props.position.clone() } else { icfg.object_position.clone() }\n")
-    b.push("    let o = bloodstro.extras.img.Options { width: if props.width > 0 { .Some(props.width) } else { .None }, height: if props.height > 0 { .Some(props.height) } else { .None }, format: fmt, quality: props.quality, fit, widths: props.widths.clone(), densities: props.densities.clone(), sizes: props.sizes.clone(), alt: props.alt.clone(), class: props.class.clone(), loading: props.loading.clone(), decoding: props.decoding.clone(), priority: props.priority, background: props.background, layout, object_fit: o_fit, position: o_pos, breakpoints: icfg.breakpoints.clone(), service: icfg.service.clone(), dangerously_process_svg: icfg.dangerously_process_svg }\n")
+    b.push("    let o = bloodstro.extras.img.Options { width: if is_remote && props.inferSize { if props.width > 0 { .Some(props.width) } else { .Some(src_w) } } else if props.width > 0 { .Some(props.width) } else { .None }, height: if is_remote && props.inferSize { if props.height > 0 { .Some(props.height) } else { .Some(src_h) } } else if props.height > 0 { .Some(props.height) } else { .None }, format: fmt, quality: props.quality, fit, widths: props.widths.clone(), densities: props.densities.clone(), sizes: props.sizes.clone(), alt: props.alt.clone(), class: props.class.clone(), loading: props.loading.clone(), decoding: props.decoding.clone(), priority: props.priority, background: props.background, layout, object_fit: o_fit, position: o_pos, breakpoints: icfg.breakpoints.clone(), service: icfg.service.clone(), dangerously_process_svg: icfg.dangerously_process_svg }\n")
     b.push("    let avifenc = bloodstro.extras.img.avifenc_from_env()\n")
     b.push("    let avif_path: str = if avifenc is .Some(p) { p.clone() } else { \"\" }\n")
     b.push("    let op = bloodstro.extras.img.Optimizer { out_dir: \"$${ctx.out_dir}/_bs/img\", url_prefix: \"$${ctx.base}/_bs/img/\", cache_dir: \".bloodstro/cache/img\", avifenc: avif_path }\n")
@@ -84,7 +89,7 @@ fn image_body(picture: bool, cfg_ns: str, has_img_cfg: bool) -> str {
 pub fn builtin_image_source(cfg_ns: str, has_img_cfg: bool) -> str {
     let s = head("site.builtins.image")
     s.push(IMAGE_PROPS)
-    s.push("pub fn render$SIG {\n")
+    s.push("pub fn render$IMG_SIG {\n")
     s.push(image_body(false, cfg_ns, has_img_cfg))
     s.push("}\n")
     s
@@ -94,7 +99,7 @@ pub fn builtin_image_source(cfg_ns: str, has_img_cfg: bool) -> str {
 pub fn builtin_picture_source(cfg_ns: str, has_img_cfg: bool) -> str {
     let s = head("site.builtins.picture")
     s.push(IMAGE_PROPS)
-    s.push("pub fn render$SIG {\n")
+    s.push("pub fn render$IMG_SIG {\n")
     s.push(image_body(true, cfg_ns, has_img_cfg))
     s.push("}\n")
     s
diff --git a/bloodstro/cli/src/gen.blood b/bloodstro/cli/src/gen.blood
index f88ac9e..a7534ef 100644
--- a/bloodstro/cli/src/gen.blood
+++ b/bloodstro/cli/src/gen.blood
@@ -2306,6 +2306,7 @@ pub fn generate(root: str, fw: str, dev: bool, island_urls: Vec<(str, str)>, out
     }
     gen_files.push(("site/caps.blood", "namespace site.caps\n\n// the host services every generated function needs, named once\npub bundle site.caps.Sys = { std.sys.SystemFs, std.sys.Clock.Live, std.sys.SystemEnv, std.sys.SystemStdio, std.sys.Random.Live, std.sys.SystemProcess }\n"))
     gen_files.push(("site/bs_attrs.blood", attrs_source_with(all_text.contains("site.bs_attrs.slot_render("), all_text.contains("site.bs_attrs.strs("))))
+    if uses_builtins { uses_loaders = true }
     if uses_loaders { uses_extras = true }
     if uses_builtins {
         uses_extras = true
```
