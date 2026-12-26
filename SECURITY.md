# Security

## Reporting a vulnerability

Please report security vulnerabilities through [GitHub private security advisories](https://github.com/entrptaher/bloodstro/security/advisories/new)
on this repository rather than public issues, so a fix can be prepared before disclosure.

Include the affected version or commit, reproduction steps, and impact. This project is pre-alpha: Blood
itself has unaudited TLS and cryptography and no backward compatibility before 1.0, so do not run Bloodstro
with sensitive data in production. There is currently no long-term support or backport branch; fixes land
on `main`.

## Scope and method

The security conformance suite covers two things:

1. GitHub security advisories (`GHSA-*`) published for `withastro/astro` and `@astrojs/*`, tested against Bloodstro.
2. Security-sensitive surfaces reviewed beyond Astro's advisories: the remote Hrana database driver in
   `bloodstro/db`, `/_image` bounds and remote allowlisting, server-island props and tokens, request body and
   header limits, form and multipart parsers, action names, and `Host` / forwarded-header handling.

Areas in [`bloodstro/conformance/areas/`](bloodstro/conformance/areas/) send identical attack probes to a live
Astro 7.5.3 (`@astrojs/node` standalone) twin and to Bloodstro, using local HTTP mock servers with request
counters to detect SSRF or redirects to private addresses. Tests do not contact external networks. The
`hermetic` area checks run isolation on every full run.

| Area | What it covers |
| --- | --- |
| `rt_security.py` | `security.allowedDomains` forwarded headers (spoofed and trusted `X-Forwarded-Host`/`-Proto`/`-Port`, wildcard hosts, several values) compared with a live Astro 7.5.3 node server for `Astro.url.origin` and for `checkOrigin` through a trusted proxy, and `Astro.csp` directive, script/style resource and script hash inserts reaching the page's policy |
| `security.py` | Hostile and malformed input: path traversal through literal, percent-encoded, double-encoded, backslash and overlong UTF-8 paths, malformed percent-encoding, CRLF response splitting, open redirects, double slashes, NUL and control bytes, malformed request lines and headers, `Content-Length`/`Transfer-Encoding` smuggling, oversized request lines, headers and bodies, slowloris half-open connections, and exposure of dev endpoints, directory listings, server versions or file paths in error pages |
| `security_advisories.py` | Redirect scheme-relative `//host` locations, `Origin`/CSRF `checkOrigin` parity, production sourcemap exposure, `X-Forwarded-Host`/`X-Forwarded-Proto` and `Host` origin poisoning, host-header SSRF on error pages and `/_image`, `x-astro-path` overrides, malformed `If-Match`, dot-segment and encoded path middleware bypasses, RSS XML injection, syntax-highlight language attribute injection, router script DOM clobbering, `base` path segment boundaries, `/_image` host/port allowlists, `remotePatterns` domain/userinfo/path anchoring and `inferSize` order, AVIF/header limits, local `/_image` traversal, image redirect SSRF, and dev-mode reflected XSS or local file reads |
| `security_defaults.py` | Header and default behavior compared side by side with Astro 7.5.3 on prerendered pages, 404s, redirects, `/_image`, SSR endpoints, and `Set-Cookie` flags (`HttpOnly`, `Secure`, `SameSite`) |
| `security_injection.py` | Spread attribute name XSS, dynamic tag XSS, slot attribute/name XSS, `define:vars` `</script>` escaping, `transition:name` injection, view-transition CSS breakout, 2 MiB action body limit, server-island body limits and token checks, multipart boundary parsing and field caps, urlencoded field caps, double-encoded action names, malformed `Host` ports, and header limits |

## Hardening defaults

Bloodstro ships these protections by default (or as stricter alternatives to Astro's defaults):

| Surface | Where | Behavior |
| --- | --- | --- |
| Dynamic and spread attributes | [`bloodstro/rt/src/render.blood`](bloodstro/rt/src/render.blood) | Drops invalid dynamic/spread attribute names and `set:html`/`set:text` spread keys (GHSA-jrpj-wcv7-9fh9 / GHSA-f48w class) |
| Dynamic element names | [`bloodstro/cli/src/codegen.blood`](bloodstro/cli/src/codegen.blood), [`bloodstro/rt/src/render.blood`](bloodstro/rt/src/render.blood) | Sanitizes dynamic `<Tag>` names in the same spirit as Astro's `sanitizeElementName` (GHSA-mh32-jxcr-mh9f / GHSA-f48w-9m4c class) |
| Internal redirect slashes | [`bloodstro/rt/src/router.blood`](bloodstro/rt/src/router.blood), [`bloodstro/rt/src/server.blood`](bloodstro/rt/src/server.blood) | Collapses leading slashes and backslashes on internal redirect `Location` values so they never start with `//` (GHSA-cq8c-xv66-36gw / GHSA-r557-wffq class) |
| Multipart and form limits | [`bloodstro/rt/src/actions.blood`](bloodstro/rt/src/actions.blood) | Anchored form-data delimiters (stops boundary-prefix field smuggling), strict quoted boundary parsing, and a 1024-field cap for both multipart and urlencoded bodies (bounds deduplication CPU cost) |
| Remote image paths | [`bloodstro/extras/src/imgsvc.blood`](bloodstro/extras/src/imgsvc.blood), [`bloodstro/loaders/src/images.blood`](bloodstro/loaders/src/images.blood) | RFC 3986 / WHATWG dot-segment normalization of URL pathnames before `remotePatterns` matching, and normalization of the fetched URL itself so the fetched path matches the allowlisted path |
| Remote database URLs | [`bloodstro/db/src/remote.blood`](bloodstro/db/src/remote.blood) | Plain `http` Hrana URLs are restricted to loopback hosts and private/link-local IP literals, matched on the authority host (never userinfo, path, or query) to prevent userinfo spoofing such as `http://127.0.0.1@evil/` |
| Database CLI invocation | [`bloodstro/db/driver/src/main.blood`](bloodstro/db/driver/src/main.blood), [`bloodstro/db/runner/hrana/hrana.blood`](bloodstro/db/runner/hrana/hrana.blood) | Passes `bsdb` CLI arguments as an argv vector without shell string interpolation |
| Host header gate | [`bloodstro/rt/src/server.blood`](bloodstro/rt/src/server.blood) | Rejects disallowed `Host` values with a plain-text `403` (`Blocked request...`, never `text/html`) unless allowed via `--allowed-hosts`; forwarded headers do not override `ctx.url_origin()` |

## Intentional Astro-parity behavior

- **`/_image` SVG default format.** Like Astro 7.5.3's default image service, Bloodstro returns SVG sources
  unchanged with `Content-Type: image/svg+xml` (HTTP 200) when no raster `format` is requested, and
  `format="svg"` also passes SVG through. Rasterizing SVG into bitmap formats is gated by
  `dangerouslyProcessSVG` (`dangerously_process_svg`, default `false`). Browsers do not execute scripts in
  SVGs embedded via `<img>`, but if you embed user-supplied SVG inline in HTML you should sanitize it first,
  just as you would in Astro.
- **Unlisted `Host` header.** Astro answers `200` to an arbitrary `Host` while ignoring forwarded headers for
  origin calculation. Bloodstro's host gate is intentionally stricter: it answers `403` plain text for
  disallowed `Host` values unless you pass them with `--allowed-hosts`. Conformance accepts either refusal.

## Running the security checks

From the repository root, after `(cd astro-compare && npm ci)`:

```bash
bash bloodstro/cli/scripts/test.sh
ONLY=security_advisories,security_defaults,security_injection bash bloodstro/conformance/run.sh
```
