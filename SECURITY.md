# Security

## Reporting a vulnerability

Please report security vulnerabilities through **GitHub private security advisories** on this repository's
**Security → Advisories** tab, rather than public issues, so a fix can be prepared before disclosure.

Include the affected version or commit, reproduction steps and impact. This project is pre-alpha: Blood
itself has unaudited TLS and cryptography and no backward compatibility before 1.0, so do not run Bloodstro
with sensitive data in production.

## Security posture and advisory sweep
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

## Additional security hardening (applied on `main`)

| Area | Files | Hardening |
|---|---|---|
| Dynamic/spread attributes | `rt/src/render.blood` | Drop invalid dynamic/spread attribute names (`<`, `>`, `/`, `=`, quotes, backtick, control chars) and `set:html`/`set:text` spread keys (GHSA-jrpj-wcv7-9fh9 / GHSA-f48w class) |
| Dynamic tags | `cli/src/codegen.blood`, `rt/src/render.blood` | Sanitize dynamic `<Tag>` element names like Astro's `sanitizeElementName` (GHSA-mh32-jxcr-mh9f / GHSA-f48w-9m4c class) |
| Redirect slashes | `rt/src/router.blood`, `rt/src/server.blood` | Collapse leading slashes/backslashes on internal redirect `Location` so it never starts with `//` (GHSA-cq8c-xv66-36gw / GHSA-r557-wffq class) |
| Multipart parsing | `rt/src/actions.blood` | Anchor form-data delimiters (stop boundary-prefix field smuggling), strict quoted boundary parsing, 1024-field cap |
| Form field limits | `rt/src/actions.blood` | Cap urlencoded form pairs at 1024 (bounds O(n^2) dedup CPU DoS in action input handling) |
| Remote image paths | `extras/src/imgsvc.blood`, `loaders/src/images.blood` | RFC 3986 / WHATWG dot-segment normalization of URL pathname before `remotePatterns` pathname matching, and `normalize_remote_url` applied to the remote fetch URL itself so the fetched path matches the allowlisted path |

Verification:
- `bash bloodstro/cli/scripts/test.sh` (unit + end-to-end suites).
- `ONLY=security_advisories,security_defaults,security_injection bash bloodstro/conformance/run.sh` (`SEC_PATCHED=1` runs the strictest assertions).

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
