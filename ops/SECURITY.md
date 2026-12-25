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

Default run (`CONF_FW=HEAD`) passes on committed unpatched `main`. `SEC_PATCHED=1` additionally enforces the stricter behavior
locked by the candidate patches below (`_sec_common.py`: 9 extra assertions in `security_advisories.py`, 21 in `security_injection.py`).

## Landed on `main`

- **Database hardening (`bloodstro/db/`)**
  - `src/remote.blood` (+93 lines): Hrana remote URLs restrict `http` connections to loopback hosts and private/link-local IP
    literals, matching on the authority host (never userinfo, path or query) to close userinfo spoofing (`http://127.0.0.1@evil/`).
  - `driver/src/main.blood`, `runner/hrana/hrana.blood`: `bsdb` CLI arguments passed without shell string interpolation (argv-safe install).
  - Unit tests added in `src/remote_tests.blood`, `src/session_tests.blood`, `src/query_tests.blood` covering TTL/session id and
    query identifier injection shapes. Verified via `TEST=1 db/scripts/build.sh` in an isolated `DB_WS`: 31/31 db workspace tests pass.
- **Security conformance suites**: all three areas green on merged `HEAD` (`58 pass, 0 fail` including `hermetic`).

## Candidate cross-owner hardening patches (`security/patches/`)

These six patches touch `rt/`, `cli/` and `extras/` files owned by other active agents and are **intentionally not applied to
`main` source in the initial security merge** to avoid conflicting with in-flight branch work. All seven patch contexts pass
`python3 security/patches/apply.py --check --root .` on `main`. Each is idempotent and independently selectable with `--only`.

| Patch id | Target files | Hardening |
|---|---|---|
| `spread-attr` | `rt/src/render.blood` | Drop invalid dynamic/spread attribute names (`<`, `>`, `/`, `=`, quotes, backtick, control chars) and `set:html`/`set:text` spread keys (GHSA-jrpj-wcv7-9fh9 / GHSA-f48w class) |
| `dynamic-tag` | `cli/src/codegen.blood`, `cli/src/codegen_tests.blood`, `rt/src/render.blood` | Sanitize dynamic `<Tag>` element names like Astro's `sanitizeElementName` (GHSA-mh32-jxcr-mh9f / GHSA-f48w-9m4c class) |
| `redirect-slash` | `rt/src/router.blood`, `rt/src/server.blood` | Collapse leading slashes/backslashes on internal redirect `Location` so it never starts with `//` (GHSA-cq8c-xv66-36gw / GHSA-r557-wffq class) |
| `multipart` | `rt/src/actions.blood` | Anchor form-data delimiters (stop boundary-prefix field smuggling), strict quoted boundary parsing, 1024-field cap |
| `form-field-cap` | `rt/src/actions.blood` | Cap urlencoded form pairs at 1024 (bounds O(n^2) dedup CPU DoS in action input handling) |
| `image-path-normalize` | `extras/src/imgsvc.blood` | RFC 3986 / WHATWG dot-segment normalization of URL pathname before `remotePatterns` pathname matching |
| `gen-compile-head` | `cli/src/gen.blood` | **Temporary test scaffold only** — lets `gen.blood` compile on pre-`rt`-branch HEAD (`random_hex -> str`, `Ctx.random_error`). **Do not apply once the `rt` branch (`4d0d9e7` or later) is merged**, which supersedes it. |

Verified patch workflow (run in a private worktree, never on `/data/workspace/dev`):

```sh
python3 security/patches/apply.py --check --root .                 # dry-run context check
python3 security/patches/apply.py --only spread-attr,dynamic-tag,redirect-slash,multipart,form-field-cap,image-path-normalize --root .
# then bash bloodstro/cli/scripts/test.sh and SEC_PATCHED=1 CONF_FW=worktree ONLY=security_advisories,security_injection bash bloodstro/conformance/run.sh
```

Security's earlier isolated run with the patches applied to a test tree recorded `243 checks, 0 failed` in `e2e.sh`.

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
