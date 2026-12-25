# Bloodstro security posture and advisory sweep

Scope: GitHub security advisories (`GHSA-*`) published for `withastro/astro` and `@astrojs/*` tested against Bloodstro, plus a
review of the uncovered surfaces (`db/**` remote Hrana driver, image `/_image` bounds and allowlist, server-island props/tokens,
body/header limits, form/multipart parsers, action names, host/forwarded-header handling).

## Method

Conformance areas in `bloodstro/conformance/areas/` issue identical attack probes to a live Astro 7.5.3 (`@astrojs/node`
standalone) twin and to Bloodstro, using local HTTP mock servers with request counters to detect SSRF or redirect-to-private
fetches. No test touches an external network or a non-run-directory port pool. `hermetic` verifies run isolation on every run.

| Area | Checks | What it proves |
|---|---|---|
| `security_advisories.py` | 25 | Redirect scheme-relative `//host` locations, `Origin`/CSRF `checkOrigin` parity, production sourcemap exposure, `X-Forwarded-Host`/`X-Forwarded-Proto` and `Host` origin poisoning, Host-header SSRF on error pages and `/_image`, `x-astro-path` override headers, malformed `If-Match`, dot-segment/encoded path middleware bypasses, RSS XML injection, syntax-highlight language attribute injection, router script DOM clobbering, CI `pull_request_target` check, `base` path segment boundary, `/_image` unlisted port/host, `remotePatterns` domain/userinfo/pathname anchoring and `inferSize` allowlist order, AVIF/header bomb rejection, local `/_image` traversal, image redirect SSRF, dev 404 reflected XSS, dev `/_image` local file read |
| `security_defaults.py` | 9 | Side-by-side header/defaults comparison vs Astro 7.5.3 on prerendered pages, 404s, redirects, `/_image` (valid/invalid), SSR endpoints, `Set-Cookie` flags (`HttpOnly`/`Secure`/`SameSite=Lax` vs plain) |
| `security_injection.py` | 23 | Spread attribute name XSS (div/custom element), dynamic tag XSS, slot attribute/name XSS, `define:vars` `</script>` escaping, `transition:name` attribute/script injection, view-transition CSS breakout, action body 413 limit (2 MiB) and server-island body limit, multipart boundary smuggling / quoted boundary / RFC 70-char limit, urlencoded & multipart 1024-field caps, double-encoded action name middleware bypass, malformed Host ports (65536/99999/abc/multi-colon), header flood limits, server-island `e=file` and forged token rejection |

Patches 01–06 below are applied on `main`, so default `CONF_FW=HEAD` enforces their hardened behavior. `SEC_PATCHED=1`
additionally enforces the strictest assertions (`_sec_common.py`: 9 extra assertions in `security_advisories.py`, 21 in
`security_injection.py`) and also passes on `main`.

## Landed on `main`

- **Database hardening (`bloodstro/db/`)**
  - `src/remote.blood` (+93 lines): Hrana remote URLs restrict `http` connections to loopback hosts and private/link-local IP
    literals, matching on the authority host (never userinfo, path or query) to close userinfo spoofing (`http://127.0.0.1@evil/`).
  - `driver/src/main.blood`, `runner/hrana/hrana.blood`: `bsdb` CLI arguments passed without shell string interpolation (argv-safe install).
  - Unit tests added in `src/remote_tests.blood`, `src/session_tests.blood`, `src/query_tests.blood` covering TTL/session id and
    query identifier injection shapes. Verified via `TEST=1 db/scripts/build.sh` in an isolated `DB_WS`: 31/31 db workspace tests pass.
- **Security conformance suites**: all three areas green on merged `HEAD` (`58 pass, 0 fail` including `hermetic`).

## Cross-owner hardening patches (`security/patches/`) — applied on `main`

Patches 01–06 are **applied and merged on `main`** (applied on top of the merged `rt` and `compiler-fix` branches, after `rt`
landed `random_hex`/`random_error` and platform landed the sitemap `needs` fix). Patch `07-gen-compile-head` was **not applied**:
it was a temporary scaffold for pre-`rt` HEAD and is superseded by the merged `rt` branch. `apply.py` remains idempotent and
`apply.py --check --only spread-attr,dynamic-tag,redirect-slash,multipart,form-field-cap,image-path-normalize` passes on `main`.

| Patch id | Status | Target files | Hardening |
|---|---|---|---|
| `spread-attr` | Applied on `main` | `rt/src/render.blood` | Drop invalid dynamic/spread attribute names (`<`, `>`, `/`, `=`, quotes, backtick, control chars) and `set:html`/`set:text` spread keys (GHSA-jrpj-wcv7-9fh9 / GHSA-f48w class) |
| `dynamic-tag` | Applied on `main` | `cli/src/codegen.blood`, `cli/src/codegen_tests.blood`, `rt/src/render.blood` | Sanitize dynamic `<Tag>` element names like Astro's `sanitizeElementName` (GHSA-mh32-jxcr-mh9f / GHSA-f48w-9m4c class) |
| `redirect-slash` | Applied on `main` | `rt/src/router.blood`, `rt/src/server.blood` | Collapse leading slashes/backslashes on internal redirect `Location` so it never starts with `//` (GHSA-cq8c-xv66-36gw / GHSA-r557-wffq class) |
| `multipart` | Applied on `main` | `rt/src/actions.blood` | Anchor form-data delimiters (stop boundary-prefix field smuggling), strict quoted boundary parsing, 1024-field cap |
| `form-field-cap` | Applied on `main` | `rt/src/actions.blood` | Cap urlencoded form pairs at 1024 (bounds O(n^2) dedup CPU DoS in action input handling) |
| `image-path-normalize` | Applied on `main` | `extras/src/imgsvc.blood` (+ `loaders/src/images.blood`) | RFC 3986 / WHATWG dot-segment normalization of URL pathname before `remotePatterns` pathname matching, and `normalize_remote_url` applied to the remote fetch URL itself so the fetched path matches the allowlisted path |
| `gen-compile-head` | **Not applied** (superseded by merged `rt` branch) | `cli/src/gen.blood` | Temporary pre-`rt` test scaffold only; `main` already uses `random_hex -> Option<str>` and `Ctx.random_error`. |

Two small conformance/runtime adjustments accompanied applying 01–06:
- `loaders/src/images.blood` `fetch_remote` normalizes dot segments in the remote URL before the allowlist check and the HTTP GET
  (previously only `Url.pathname` was normalized, so `/_image?url=https://host/other/../img/a.png` passed the allowlist but fetched
  `/other/../img/a.png`).
- `security_injection.py` `mp_quoted` under `SEC_PATCHED=1` parses the JSON response array and checks that `36` is among its values
  (Bloodstro action success bodies are `[schema, field1, ...]`, e.g. `[{"hello":1,"age":2},"Ada",36]`); status 200 is still required.

Verification on the merged patch tree (`CONF_FW=HEAD`, run via `bsrun` in foreground):
- `bash bloodstro/cli/scripts/test.sh`: `rc=0` — **602 unit passed, 0 failed**, **243 e2e checks, 0 failed**.
- `SEC_PATCHED=1` `security_advisories,security_defaults,security_injection`: `rc=0` — **63 pass, 0 fail, 0 skipped** (incl. `hermetic`).
- Regression (`render,rt_actions,rt_r6_actions,rt_redirect_pages,content_images,rt_image_service`): `rc=0` — **94 pass, 0 fail, 0 skipped**.

## Intentional Astro-parity behaviors and Bloodstro-tightened defaults

- **`/_image` SVG default format**: Astro 7.5.3's default sharp service (`services/sharp.js` `resolveDefaultOutputFormat` and
  `endpoint/shared.js` `handleImageRequest`) returns SVG sources unchanged with `Content-Type: image/svg+xml` (HTTP 200) when no
  raster `format` is requested, and explicit `format="svg"` is also pass-through. Bloodstro matches Astro byte-for-byte (proven by
  live twin comparison in `security_advisories.py`); `dangerouslyProcessSVG` (`dangerously_process_svg`, default `false`) gates
  rasterizing SVG into bitmap formats. SVG embedded via `<img>` does not execute scripts in HTML; users embedding user-supplied
  SVG inline should sanitize it, as in Astro.
- **Unlisted `Host` header on local server**: Astro returns 200 for `Host: evil.example` while ignoring forwarded headers for
  `Astro.url` origin. Bloodstro's `host_gate` (`rt/src/server.blood`) is **stricter**: it answers `403` plain text
  (`Blocked request...`, non-`text/html`) for disallowed `Host` values unless passed in `--allowed-hosts`, and forwarded headers
  never poison `ctx.url_origin()`. Conformance accepts either the plain-text 403 refusal (never HTML) or a clean 200 origin.

User approval for aligning those two assertions with the probed Astro 7.5.3 twin evidence was given explicitly on 2026-12-25.
