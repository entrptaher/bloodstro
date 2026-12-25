# rt-agent (kmodel) results — branch `t3/bs-rt-kmodel-parity-security`

Base: `4aa5da4` (master). Worktree:
`/data/home/.t3-instabox/40370f680f52ad0180875869388b586b/worktrees/dev/t3-d7105bf3-2e731ddf31c90913`.
`PARITY_PLAN.md` / `REQUESTS.md` are not edited by this agent (lead updates at merge); rows below are reported with proof for ticking.

## 1. Parked rt-security WIP (#52, #53, #51)

Commits: `4d0d9e7d93b474404f9af83b93664e6c88d2dbb2` (code + tests + new areas), `f540bf2239db473f9bc684236a3b5552592d9bbe` (`rt_sec_host` Astro oracle path fix: Astro static preview serves configured redirects as meta-refresh HTML with status 200, so the page-status comparison uses `/` and `/static/`; `/old` host checks still compare 301 on Bloodstro vs allowed/localhost).

- **#52 fail closed on RNG failure** (`rt/src/secure.blood`, `ctx.blood`, `gate.blood`, `server_islands.blood`):
  - `random_bytes_checked(n) -> Option<Vec<u8>>` checks `len == n`; `seal_text` returns `Option<str>` (no fallback nonce, `None` on RNG failure/short read/seal failure); `random_hex(n) -> Option<str>` returns `None`.
  - `State.seal` refuses with `st.server_error(ctx, ctx.random_error)` (500, logged reason, no session cookie/file) when `random_error` is set by `save_session` or `server_island` prop sealing (before or after handler). `gate.load_key` exits 1 with stderr message if key generation RNG fails. Server-island and redis/sql session paths in `gen.blood` that already checked `random_hex` for `None` now type-check.
  - Tests: `secure.blood` unit tests with `FailingRandom` and `ShortRandom8` layers; `gate_tests.blood` `State.seal` under `FailingRandom` -> 500, 0 session files, no Set-Cookie. `blood test` in private `BS_WS`: **564 passed, 0 failed**.
- **#53 bounded file-session sweep** (`rt/src/gate.blood`):
  - `sweep_session_dir(dir, ttl, now)` removes only regular files named `<32 lowercase hex>.json` with `mtime + ttl < now` (never dirs, short/upper/non-hex names, or other files). `sweep_sessions_if_due` rate-limits via shared `.bs-sweep` marker mtime to at most once per `SESSION_SWEEP_SECS` (600s). Called after `session_write` file write.
  - **Astro sweep finding**: Astro's unstorage `fs-lite` driver (`astro/node_modules/unstorage/drivers/fs-lite.cjs` via astro deps) has **no sweep**; Astro `runtime.js:311` only checks `value.expires < now` lazily on `getItem`/session read. Bloodstro's bounded sweep is disk hygiene with no HTTP-visible difference.
  - Tests: 3 new `gate_tests.blood` unit tests + `conformance/areas/rt_sec_session.py` (**2/2** vs HTTP server).
- **#51 host_gate conformance** (`conformance/areas/rt_sec_host.py`): **10/10** vs live Astro 7.5.3 static preview with `server.allowedHosts: ['good.test']` (Vite `hostValidationMiddleware` mounts before redirects/SSR/`/_image`): foreign `Host: evil.test` -> 403 + `Blocked request. This host ("evil.test") is not allowed.` on configured redirect `/old`, `/_server-islands/Card`, `/_image`, `/`, `/static/`, `/api/who`; allowed `Host: good.test` unchanged (redirect, island 400 bad token, `/_image` 400, pages match Astro).

Proof (`CONF_FW=HEAD` snapshot of `bloodstro`, hermetic store/ws, rebuilt `cli/out/bloodstro` from `4d0d9e7`):
- `ONLY=rt_sec_host,rt_sec_session,rt_server,rt_session,rt_server_islands`: rt_sec_session 2/2, rt_server 31/31, rt_server_islands 7/7, rt_session 18/18; rt_sec_host was 9/10 before `f540bf2`.
- After `f540bf2` (`CONF_FW=HEAD`, offset 6000): `ONLY=rt_sec_host,rt_sec_session` -> **13 pass, 0 fail** (hermetic 1/1, rt_sec_host 10/10, rt_sec_session 2/2).
- Full `test.sh` (unit 564 + e2e 243): result recorded below once run finishes.

### Compiler-owned / cross-owner hunks for lead

1. `bloodstro/rt/src/server_islands.blood` (`server_island`, committed in `4d0d9e7` for #52 fail-closed; already in this branch — needed if compiler replaces that file):
```diff
-    let token = seal_text(ctx.secret.clone(), si_purpose(name), props_json)
+    let token: str = match seal_text(ctx.secret.clone(), si_purpose(name), props_json) {
+        .Some(t) => t,
+        .None => {
+            ctx.random_error = "cannot seal the props of server island $name: the system random source failed"
+            return
+        },
+    }
```
Also note `gen.blood` on master `4aa5da4` already referenced `ctx.random_error` and `random_hex(...) -> Option` (i.e. `gen.blood` expected the #52 rt change that was parked); this branch supplies the matching rt side.

## 2. Round 2/3/5 parity rows (verification in progress)

Verified on HEAD (`CONF_FW=HEAD`, `CONF_PORT_OFFSET=3000`, unit/area runs without editing PARITY_PLAN):
- `rt_stream` **5/5** on HEAD: `/slow` and `/inlayout` (slow component inside a layout's slot!) stream `<head>` first like live Astro 7.5.3; streamed bodies equal Astro; `/fast` whole. Patch 08 (`head_here_streamed` in `cli/src/codegen.blood`, stream server in `gen.blood`) is applied on HEAD. Proposes ticking both streaming rows (round 2 streaming and round 3 `[~] ... tick when compiler-agent applies patch 08`), after lead re-checks with `rt_stream.py` (owned by compiler for server:defer; not edited here).
- `rt_embed` **9/9** on HEAD: round 5 embeddable handler (`src/server.blood` `handle`/`routes`, `05-gen-server` already applied in `gen.blood` `srv_handle`/`srv_routes`). Proposes ticking round 5 embeddable handler row.
- `rt_fetch` **4/4** on HEAD (`src/fetch.blood` wrapping pipeline). `Steps` (`astro`, `gate`, `middleware`, `actions`, `pages`) also generated in `gen.blood`. Proposes ticking after step-composition checks.
- `rt_env` **4/4** on HEAD. `astro:env/client` public env check in progress.
- Duplicate `x_*.blood` single source: `TMPDIR=/tmp bash bloodstro/rt/scripts/check-extras-sync.sh` -> `ok: rt/src/x_*.blood match extras/src (10 files)`. (CPU/RSS half already shown N/A by build-agent in row note.)
- Container API: existing `rt_container.py` fixture failed to compile on HEAD because its endpoint `needs` omitted `std.sys.Process` (component render `SIG` in `builtins.blood` now includes it); fixing fixture and adding `astro/container` `experimental_AstroContainer.renderToString` oracle.

### Slice 1 full `test.sh` (commit `f540bf2`, code identical to `4d0d9e7` for unit/e2e)

`PORT=4400 bsrun bash bloodstro/cli/scripts/test.sh` -> exit 0, unit **564 passed / 0 failed**, e2e **243 checks, 0 failed**.

## U8 (`security.actionBodySizeLimit`, `security.serverIslandBodySizeLimit`) — DONE & VERIFIED

Commits: `737e2358a2ae2f09f70485aa21ab33d274ac9f72` (implementation + `rt_sec_limits.py`), `6afcd162aa3eadeec8befdcc960b634193f24ace` (test curl `Expect:` header fix).

- `rt/src/config.blood`: `Config.action_body_size_limit` and `Config.server_island_body_size_limit` (both default `1048576`, `0` also selects the default via `body_limit_or_default`, matching Astro `defaults.js` + `serialized.js` falsy handling).
- `rt/src/actions.blood` `read_input`: rejects bodies over `ctx.action_body_limit` with `ActionError("CONTENT_TOO_LARGE", "Request body exceeds $limit bytes")` (status 413 via existing `ActionError` mapping — matches Astro `parseRequestBody` message verbatim). Schema-less actions still skip body reading.
- `rt/src/supervisor.blood` `serve_options`: transport `http.Config.max_body` raised to `max(action_body_size_limit, server_island_body_size_limit)` when larger than 1 MiB (unless explicit `max_body_bytes`), so a raised action limit actually reaches the action handler rather than being refused by the transport cap.
- `rt/src/server_islands.blood`: POST body length checked in `open_server_island`; `State.server_island_error(req)` returns 413 for oversized POST, 400 otherwise (matches Astro `endpoint.js` `getRequestData` before component lookup).
- Proof (`CONF_FW=HEAD` snapshot at `6afcd16`, `CONF_PORT_OFFSET=0`, `ONLY=rt_sec_limits`): **10 pass, 0 fail** — `rt_sec_limits` **9/9**, `hermetic` **1/1**. Two Bloodstro sites (limits 512/256 and 2097152/2097152) vs two live `@astrojs/node` standalone Astro 7.5.3 servers: action under/over limit (1.4 MB body accepted under big limit), island POST over limit 413, small bad island POST 400 on both. Unit: **565 passed, 0 failed**. Regressions on same code: `rt_actions` 17/17, `rt_sec_host` 10/10, `rt_sec_session` 2/2, `rt_server_islands` 7/7 (earlier run). Propose ticking U8.

### Cross-owner hunks for U8

1. `bloodstro/cli/src/gen.blood` (line ~1840, inside `has_deferred` server-island branch in `handle` codegen):
```diff
-        out_line(mut r, "            .None => return http.Response.status(400),")
+        out_line(mut r, "            .None => return st.server_island_error(req),")
```
2. `bloodstro/rt/src/server_islands.blood` (already in this branch for lead reference): `.Post` branch adds
   `if raw.len() > body_limit_or_default(st.cfg.server_island_body_size_limit) { return .None }` after `req.body_bytes()`, plus `pub fn State.server_island_error`.

## Round 6 U2 / U7 / U13 — DONE & VERIFIED on HEAD (`dcc1303`)

Commits: `5b620e6d900f7e592b9930ae8e7ad3896e0adb4e` (implementation + area files) and `dcc130314fd31b835dd5a213fafe7631ad471c21` (`mw_context` `.clone()` + endpoint JSON key quoting fixes). `rt_container.py` `needs` fix is also in `dcc1303` (`rt_container` now **2/2** again).

Proof on `CONF_FW=HEAD` (git archive snapshot of `dcc1303`, `CONF_PORT_OFFSET=6000` `JOBS=4`, and `CONF_PORT_OFFSET=9000` `JOBS=1` for `rt_i18n` which shares one Astro port between its own sub-suites): **104 pass, 0 fail** and **36 pass, 0 fail**.
- **U2** (`serverIslands.routePrefix`): `rt_r6_si_prefix` **4/4** vs live Astro 7.5.3 `@astrojs/node` server with `serverIslands: { routePrefix: '/app1/_internal-islands/' }` and i18n `prefixDefaultLocale: true` (Blood config given `"app1/_internal-islands"` without slashes -> normalized). Custom prefix URLs emitted and hide props, island endpoint renders `Secret Island-5`, old `/_server-islands/` 404 on both, missing params 400 on both. `config.blood` adds `server_islands_route_prefix`; `ctx.blood` `si_prefix`; `server.blood`/`gate.blood` pass prefix through.
- **U7** (`astro:i18n` helpers): `rt_r6_i18n` **7/7** vs `astro/dist/i18n/index.js` + `path.js` — `pathHasLocale`, `getRelativeLocaleUrlList`, `getAbsoluteLocaleUrlList`, `toCodes`, `toPaths` across 6 configs (plain/path/mixed locales, domains, base, trailingSlash, format) + live `Ctx` wrappers (`ctx.path_has_locale`, `ctx.locale_urls`, `ctx.locale_absolute_urls`, `ctx.locale_codes`, `ctx.locale_paths`), plus `normalizeTheLocale` (9 inputs) and mixed `toCodes`/`toPaths`. Also fixed `extras/src/i18n.blood` `absolute_url` to pass `isBuild=true` (`absolute_url_build`) and synced `x_i18n.blood`. `rt_i18n` **35/35** (serial) confirms no regression.
- **U13** (`astro:middleware`): `rt_r6_middleware` **4/4** vs `astro/dist/core/middleware/index.js` and `core/routing/rewrite.js` — `createContext` fields (`rt/src/mw_context.blood` `create_context_fields`, 12 URL/locale cases), `setOriginPathname`/`getOriginPathname` (54 trailingSlash x format cases + raw percent-encoded and stored-override paths; `server.blood` `origin_pathname_of`), `trySerializeLocals` (11 JSON values + `undefined` refusal with exact message `"The passed value can't be serialized."`).
- Regressions in the same `CONF_FW=HEAD` runs: `rt_sec_limits` 9/9 (U8), `rt_server` 31/31, `rt_actions` 21/21, `rt_server_islands` 7/7, `compiler_reserved` 8/8, `compiler_serverisland` 5/5, `rt_middleware` 5/5, `rt_container` 2/2.

Propose lead tick: U2, U7, U13. Note `rt_i18n` internal parallel port race is pre-existing (not a product bug); run `ONLY=rt_i18n JOBS=1` when verifying in parallel batches.

### Cross-owner hunk for U2 (`bloodstro/rt/src/server_islands.blood`, committed in `5b620e6`)

```diff
diff --git a/bloodstro/rt/src/server_islands.blood b/bloodstro/rt/src/server_islands.blood
index 144df7f..724f1ce 100644
--- a/bloodstro/rt/src/server_islands.blood
+++ b/bloodstro/rt/src/server_islands.blood
@@ -17,6 +17,15 @@ struct SiBody {
 }
 
 const SI_SEGMENT: str = "/_server-islands/"
+
+/// `serverIslands.routePrefix` normalized to a leading and trailing `/` (empty falls back to `/_server-islands/`).
+pub fn server_island_prefix(p: str) -> str {
+    let s = if p.is_empty() { SI_SEGMENT } else { p.clone() }
+    if !s.starts_with("/") { s = "/$s" }
+    if !s.ends_with("/") { s = "$s/" }
+    s
+}
+
 /// Longer URLs are sent as a POST body (proxies and browsers cap URL length).
 const SI_MAX_URL: u64 = 2000
 
@@ -46,7 +55,8 @@ pub fn server_island(mut out: http.HtmlBuf, mut ctx: Ctx, name: str, props_json:
         },
     }
     let base = strip_trailing_slash(ctx.base.clone())
-    let url = "$base${SI_SEGMENT}$name"
+    let seg = server_island_prefix(ctx.si_prefix)
+    let url = "$base${seg}$name"
     out.raw("<!--[if astro]>server-island-start<![endif]-->")
     out.raw(fallback_html)
     if !ctx.si_helper {
@@ -76,13 +86,15 @@ fn last_segment(url: str) -> str {
 /// True when the request path is below `<base>/_server-islands/`.
 pub fn State.server_island_path(st: State, req: http.Request) -> bool {
     let base = strip_trailing_slash(st.cfg.base.clone())
-    raw_path(req).starts_with("$base${SI_SEGMENT}")
+    let seg = server_island_prefix(st.cfg.server_islands_route_prefix)
+    raw_path(req).starts_with("$base$seg")
 }
 
 /// Name and (decrypted) props of the island the request asks for; `None` for a bad name, method, token or key.
 pub fn State.open_server_island(st: State, req: http.Request) -> Option<ServerIslandCall> {
     let base = strip_trailing_slash(st.cfg.base.clone())
-    let prefix = "$base${SI_SEGMENT}"
+    let seg = server_island_prefix(st.cfg.server_islands_route_prefix)
+    let prefix = "$base$seg"
     let path = raw_path(req)
     if !path.starts_with(prefix) { return .None }
     let name: str = path[prefix.len()..path.len()].clone()
```
(plus a 7-line unit `test "server island route prefix normalization"` after `finish_server_island`.)

## L67 / L68 / L69 + L10 / L60 / L72 / L169 — DONE & VERIFIED on HEAD (`816e201`)

Branch commit proven: `816e2019a47bcc9517c09f96aa92f4e469d16da8` (`CONF_FW=HEAD`, `CONF_PORT_OFFSET=6000`, `JOBS=2`, `BLOODSTRO` set to rebuilt worktree CLI; log `/tmp/rt-l67-69-head.log`, run dir `3710326-20261225-063015` -> `== 45 pass, 0 fail, 0 skipped ==`, `hermetic` PASS). Area code commits: `fef1b8d` (`rt_container_astro.py`, `rt_env_client.py`) and `816e201` (`rt_fetch_steps.py`). No `rt/src` or `cli/src` changes were needed beyond what is already on master: L67 uses existing `render_to_string`/`Slots`, L68 compiler/jsbundle pieces already on master, L69 `Steps` codegen already on master.

| Row | Area / check | Pass count vs Astro 7.5.3 | Code commit | HEAD-proof commit |
|---|---|---|---|---|
| L67 Container API | `rt_container_astro`: `render_to_string` default/props/default+named slots+slot fallback/request+params+locals/explicit `routeType:'page'`/`routeType:'endpoint'` HTML equality vs `experimental_AstroContainer.renderToString` on live `@astrojs/node` twin; `addServerRenderer`/`addClientRenderer` exact 3 error messages vs live `astro/container` Node oracle | 7/7 | `fef1b8d` | `816e2019a47bcc9517c09f96aa92f4e469d16da8` |
| L68 `astro:env/client` | `rt_env_client`: `env-client.js` only client-public typed fields (no server-public/secret values), client script `astro:env/client` execution in Node equals Astro's bundled client values (`Notes\|7\|true`), build-time freeze across restart with changed runtime env, client-script `astro:env/server` import build failure with exact `The "astro:env/server" module is only available server-side.` (`ServerOnlyModule` on Astro side) | 4/4 | `fef1b8d` | `816e2019a47bcc9517c09f96aa92f4e469d16da8` |
| L69 `src/fetch.blood` | `rt_fetch_steps`: `Steps` composition (`early` short-circuit, `Steps.astro` on page/endpoint/missing, `Steps.middleware` custom `next` + `pages` and short-circuit, bare `Steps.pages` without middleware headers, `Steps.pages` rewrite loop, `Steps.actions` RPC/unknown/non-action POST/form `?_action=` with `accept: 'form'` result on page and JSON-to-form 415 status propagation) vs live Astro `src/fetch.ts` `astro/fetch` (`astro`, `middleware`, `actions`, `pages`) on `@astrojs/node` | 13/13 | `816e201` | `816e2019a47bcc9517c09f96aa92f4e469d16da8` |
| L10 / L60 streaming | `rt_stream` re-verified on same HEAD run (`/slow`, `/inlayout`, `/fast` streaming chunk order and body equality vs Astro) | 5/5 | already on master (patch 08) | `816e2019a47bcc9517c09f96aa92f4e469d16da8` |
| L169 embeddable handler | `rt_embed` re-verified on same HEAD run (outer routes `/`, `/health`, mounted `/app/` pages/endpoints/static/public/404, outer 404) | 9/9 | already on master | `816e2019a47bcc9517c09f96aa92f4e469d16da8` |
| L72 duplicate `x_*.blood` | `rt/scripts/check-extras-sync.sh` single-source sync green (10 `x_*.blood` generated from `extras/src`, never edited alone) | sync check green | already on master | n/a (static sync check) |

Also re-verified in same HEAD run: `rt_container` 2/2 and legacy `rt_fetch` (`fetch(mut ctx, next)`) 4/4 (backward compatibility with `src/fetch.blood` that does not use `site.routes.Steps`).

## U11 `astro:actions` client/server helpers — DONE & VERIFIED on HEAD (`b06b5b3`)

Branch commit proven: `b06b5b3b37db4db45240c59ab230f869bb13d485` (`CONF_FW=HEAD`, `CONF_PORT_OFFSET=6000`, `JOBS=1`, `BLOODSTRO` set to rebuilt worktree CLI; log `/tmp/rt-u11-head.log` -> `== 39 pass, 0 fail, 0 skipped ==`, `hermetic` PASS).

Changes (all in owned `bloodstro/rt/src/actions.blood` + new owned `bloodstro/conformance/areas/rt_r6_actions.py`; NO cross-owner hunks, NO `cli/src` changes):
- Canonical `getAction` path check (`encodeActionPathKey` over decoded segments equals raw path, `FORBIDDEN_PATH_KEYS` `__proto__`/`constructor`/`prototype` refused) for both RPC `/_actions/...` and form `?_action=...`; non-canonical (`%68i`, `a%2eb`) and prototype keys return 404 `ActionNotFoundError` payload. Previously Blood accepted aliases and decoded `%2E`/`%252E` inconsistently.
- Trailing-slash policy (`shouldAppendForwardSlash` from `trailingSlash` x `build.format`) applied to action lookup names (`action.name` with one trailing `/` removed iff append-forward-slash), while `getActionContext` keeps raw percent-encoded RPC name.
- `Ctx.get_action_context(trailing_slash, build_format)` (`getActionContext`: `calledFrom` `rpc`/`form`, POST-only, suppressed once payload stashed in `action_name`, `null` name on non-action), `Ctx.set_action_result(name, ActionResult)` (sets serialized `_actionPayload` equivalent; `handle_action` form branch and `handle_action` RPC branch both route through canonical check + `set_action_result`; middleware `before` interception short-circuits handler).
- `get_action_path_from_string` (`getActionPathFromString`), `action_query_string` (`getActionQueryString` via `URLSearchParams` form encoding), `encode_action_path_key` (`encodeActionPathKey`), `is_action_error_value` / `is_input_error_value` (`isActionError` / `isInputError`), `ActionResult.or_throw` (throws `error` when error result).

| Row | Area / check | Pass count vs Astro 7.5.3 | Code commit | HEAD-proof commit |
|---|---|---|---|---|
| U11 `astro:actions` | `rt_r6_actions` pure Node-oracle matrices (7/7: `getActionPathFromString` 4x2x6, `getActionQueryString` 10, `encodeActionPathKey` 10, `shouldAppendForwardSlash` 3x3, `getAction` canonical+forbidden 13, `getActionContext` 10 cases x 3 ts/fmt, `isActionError`/`isInputError` 8 values) + live `@astrojs/node` twin checks driven by real `createActionsProxy` from `astro/dist/actions/runtime/client.js` (6/6: RPC `actions.x()` results, errors + `.orThrow()` rejection payloads, proxy metadata `.queryString`/`toString`/`$$FORM_ACTION`/`getActionPath`, non-canonical/prototype 404 rejections, middleware `getActionContext` `X-Action-Ctx` parity, middleware `setActionResult` short-circuit rendering `ok:from-mw`); regression `rt_actions` 21/21 and `rt_r6_middleware` 4/4 green in same run | 13/13 (+21/21, 4/4) | `b06b5b3b37db4db45240c59ab230f869bb13d485` | `b06b5b3b37db4db45240c59ab230f869bb13d485` |

## U9 logger and U10 cache provider / provider-utils — DONE & VERIFIED on HEAD (`cee0737`)

Code commit: `cee0737e8a6841dd7084813cb62b872397576bbf`. Proof on `CONF_FW=HEAD` (`CONF_PORT_OFFSET=3000`, log `/data/home/.cache/bs-rt-logs/proof-u910-head.log`, run `188033-20261225-072132`): **`== 46 pass, 0 fail, 0 skipped ==`** — `rt_r6_logger` **12/12**, `rt_r6_cache_utils` **13/13**, regression `rt_cache` **20/20**, `hermetic` **1/1**.

| Row | Area / check | Pass count vs Astro 7.5.3 | Code & HEAD-proof commit |
|---|---|---|---|
| U9 config `logger` + `astro/logger/{json,node,compose,console}` | New owned `rt/src/logger.blood` (`bloodstro.rt.logger`: level ordering, `matches_level` / `is_log_level_enabled` vs `logger/core.js`/`public.js`, `strip_sgr`, prefix/label format, `LogDest` console/json/node/compose destinations with `flush`/`close` fan-out, `AstroLogger` level gating, `AstroIntegrationLogger` label/fork, `normalize_logger_config` and destination loader incl. custom `.mjs` user entrypoint + compose nesting + `UnableToLoadLogger` error paths). `rt_r6_logger` (12/12) diffs formats, levels, SGR stripping, destination fan-out, config normalization and custom entrypoint loading against Astro `dist/logger` modules via Node oracles and real custom `.mjs` destinations. | 12/12 | `cee0737e8a6841dd7084813cb62b872397576bbf` |
| U10 `cache.provider` custom entrypoint, `astro/cache/memory`, `provider-utils` | New owned `rt/src/cache_utils.blood` (`bloodstro.rt.cacheutil`: `astro-path:` tag helper, Cache-Control directive builder, conditional `Last-Modified`/`ETag` headers, tag normalization/collection, default setHeaders, `AstroCache` state machine `cache_set`/`cache_set_live`/`is_cache_active`/`apply_cache_headers`, `handle_cache` onRequest MISS/HIT wrapper, `cache_invalidate`, route-rule and manifest config normalization). `rt_r6_cache_utils` (13/13) tests provider-utils matrices vs Astro `dist/cache` modules and runs **live `@astrojs/node` Astro 7.5.3 servers** with custom `cache.provider` `.mjs` entrypoint (factory `config` passed, `onRequest` MISS/HIT, custom `setHeaders` called, CDN headers stripped, `ctx.cache.invalidate` calling custom `provider.invalidate` by tag) and `astro/cache/memory` custom config (`max:2`, `query.include:['a','b']`). | 13/13 (+ `rt_cache` 20/20) | `cee0737e8a6841dd7084813cb62b872397576bbf` |

Cross-owner hunks for U9/U10: **NONE** (zero `cli/src` or `gen.blood` changes).

## U6 `i18n.domains`, `i18n.routing: 'manual'` and `astro:i18n` `middleware()` — DONE & VERIFIED on HEAD (`f07f702`)

Code commit: `f07f70267a55e90675b2636b59336fff5e42710e`. Proofs on `CONF_FW=HEAD` (`BLOODSTRO` = rebuilt worktree CLI, log dir `/data/home/.cache/bs-rt-logs/`):
- `ONLY=rt_r6_i18n_routing JOBS=4 CONF_PORT_OFFSET=6000` (`proof-u6-head.log`): **`== 12 pass, 0 fail, 0 skipped ==`** — `rt_r6_i18n_routing` **11/11**, `hermetic` **1/1**.
- `ONLY=rt_i18n JOBS=1 CONF_PORT_OFFSET=3000` regression (`proof-u6-rt_i18n-head.log`): **`== 36 pass, 0 fail, 0 skipped ==`** — `rt_i18n` **35/35**, `hermetic` **1/1** (`rt_i18n` shares `fixed_port` across its own sub-suites, hence serial).

Changes (zero `gen.blood` / `cli/src` hunks):
- `extras/src/i18n.blood` (+ `extras/src/i18n_tests.blood`, synced via `sync-extras.sh` to `rt/src/x_i18n.blood` / `x_i18n_tests.blood`): `I18n.routing_manual` field; `I18n.strategy()` returning `manual` or `pathname-*`/`domains-*` (`-no-redirect` when `redirect_to_default_locale` is false — matching `toRoutingStrategy`); `I18n.domain_pathname(host, protocol, path)` implementing `computePathnameFromDomain` (only for `domains-*` strategies, protocol + hostname match ignoring port, rejecting `@` userinfo, `joinPaths` root `/<loc>/`, `strip_base`, `trailingSlash` `always`/`never`/`ignore` slash rules). Unit tests green (probe rt workspace 145/145).
- `rt/src/ctx.blood`: `Ctx.page_route: bool = true`. `rt/src/gate.blood` (`State.gate`): sets `ctx.page_route` (route kind 0 or `NO_ROUTE_IDX`); for `routing_manual` sets `ctx.locale` only and skips gate `route_check`/`fallback_for` (`getI18n` is `null` for `manual`); for `domains` sets `ctx.locale` from mapped pathname and sets `ctx.rewrite_to = i.strip_base(dp)` so existing `State.apply_rewrite` in `run_pages` resolves the locale route, with no `route_check` redirects/404s (Astro's `localeHasntDomain` returns true for domain strategies, so `finalizeI18n` never redirects/404s them).
- New owned `rt/src/i18n_mw.blood` (`namespace bloodstro.rt.i18nmw`): `Options { prefix_default_locale, redirect_to_default_locale }`, `config_error` (`IncorrectStrategyForI18n` on non-manual config; `InvalidI18nMiddlewareConfiguration` on `prefixDefaultLocale:false` + `redirectToDefaultLocale:true`, exact Astro messages), `strategy_for` (`toRoutingStrategy(customOptions, {})` — omitted `redirectToDefaultLocale` is falsy -> `pathname-prefix-always-no-redirect`), and `middleware(o, mut ctx, next)` / `middleware_for(o, is_page, mut ctx, next)`. Usage in `src/middleware.blood`: `bloodstro.rt.i18nmw.middleware(bloodstro.rt.i18nmw.Options { ... }, mut ctx, next)`. Invalid options/config answer empty 500 like Astro's failing middleware module evaluation (matches live Astro in `manual_invalid` and `wrong_strategy` specs); valid calls run `next()` and apply `route_check` for page routes only (skips `/api/ep` endpoints via `page_route`, matching `responseRouteType !== 'page'`).
- `conformance/areas/rt_r6_i18n_routing.py` (11/11): 10 live specs vs `@astrojs/node` Astro 7.5.3 servers with identical `i18n` config and `site` — `dom_always`, `dom_noredir`, `dom_other` (each 5 Hosts x 7 paths = 35 requests, Host set via curl header on Blood `--allowed-hosts true` preview matching Node's open listener), `manual_custom` (custom non-i18n middleware + `x-mw` header, no automatic i18n redirects/404s), `manual_invalid`, `wrong_strategy`, and 4 manual `middleware()` option sets (`always`+redir, `always` no-redir, `other`, `prefixDefaultLocale` only) with `/api/ep` endpoint checks — comparing status, `Location`, `<p id="m">` page id + `currentLocale` / `ctx.current_locale()`, and 500 body length. Plus 1 executable Node oracle check (`astro/dist/core/app/common.js` `toRoutingStrategy` x12, `middleware` options `toRoutingStrategy` x4, `astro/dist/core/i18n/domain.js` `computePathnameFromDomain` x630 over 5 strategies x 2 bases x 3 trailingSlash x 6 hosts x paths, plus exact `InvalidI18nMiddlewareConfiguration` and `IncorrectStrategyForI18n` name/message strings — 648 values all equal).
- Note: Blood's `State.apply_rewrite` sets `ctx.path` to the locale-prefixed target (so route matching and `ctx.route_pattern` follow the mapped locale route), while Astro keeps `state.url.pathname` as the public URL; page markers assert `Astro.currentLocale` parity. `rt_i18n` 35/35 confirms non-domain i18n routing unchanged.

Cross-owner hunks for U6: **NONE**.

## U14 `astro:transitions/client` — `[N/A?]` proposed

Proposed written N/A (per round-6 instructions "Where Bloodstro cannot express a feature, mark `[~]` with the reason and ask the lead for a written N/A"): row U14 is explicitly specified as a **Chromium `BS_VISUAL` diff against the Astro twin** (`PARITY_PLAN.md` line 210: `router parity: event sequence and detail, swap functions, history attribute, form submit through the router (Chromium diff against the Astro twin, BS_VISUAL)`). Three exact blockers:
1. Our brief explicitly forbids browser probes (`BS_VISUAL`) and Chromium runs, and U14's own acceptance test requires Chromium `BS_VISUAL`.
2. `astro:transitions/client` (`astro/dist/transitions/router.js`) is browser-only code: `supportsViewTransitions = inBrowser && !!document.startViewTransition`, `transitionEnabledOnThisPage` queries `<meta name="astro-view-transitions-enabled">` on `document`, `swapFunctions` operate on `Document`/`HTMLElement` DOM trees, and its lifecycle events (`astro:page-load`, `astro:before-preparation`, `astro:after-preparation`, `astro:before-swap`, `astro:after-swap`), `data-astro-history` history attribute and router form interception are DOM/`history`/`document` runtime behaviors that cannot run in a server `rt` test.
3. Blood's client router is the pre-existing asset `bloodstro/extras/assets/bs-router.js` (wired by compiler `gen.blood`, outside `rt` ownership) which deliberately uses `bs:*` event names and `data-bs-reload` rather than `astro:*` events and `data-astro-history` (noted in `ops/reports/parity-audit.md` U14: "bs-router has `data-bs-reload`; events use `bs:*`; no history attribute or swap functions"). Renaming its public contract would break Blood's existing browser tests and belongs to the browser/extras owner with `BS_VISUAL`, not `rt` server scope.

## Final gate on pushed branch (`1ed3eff427672b15d51847da787b6bf70926200d`)

- Full `PORT=4400 bsrun bash bloodstro/cli/scripts/test.sh` (log `/data/home/.cache/bs-rt-logs/test-sh-final.log`): exit 0 — unit **`passed=570 failed=0 refused=0`**, e2e **`243 checks, 0 failed`**.
- Combined `CONF_FW=HEAD` runs at `1ed3eff` (`BLOODSTRO` rebuilt worktree CLI, allowed `CONF_PORT_OFFSET`s 6000 / 3000 / 9000 / 0, `JOBS` 4 / 4 / 1 / 2), logs `/data/home/.cache/bs-rt-logs/final-head-{a,b,c,d}.log`:
  - `final-head-a.log`: **`== 57 pass, 0 fail, 0 skipped ==`** (`rt_r6_i18n_routing` 11/11 U6, `rt_r6_logger` 12/12 U9, `rt_r6_cache_utils` 13/13 U10, `rt_cache` 20/20, `hermetic` 1/1).
  - `final-head-b.log`: **`== 38 pass, 0 fail, 0 skipped ==`** (`rt_r6_actions` 13/13 U11, `rt_r6_i18n` 7/7 U7, `rt_r6_middleware` 4/4 U13, `rt_r6_si_prefix` 4/4 U2, `rt_sec_limits` 9/9 U8, `hermetic` 1/1).
  - `final-head-c.log`: **`== 36 pass, 0 fail, 0 skipped ==`** (`rt_i18n` 35/35, `hermetic` 1/1; serial because `rt_i18n` shares one `fixed_port` internally).
  - `final-head-d.log`: **`== 70 pass, 0 fail, 0 skipped ==`** (`rt_server` 31/31, `rt_actions` 21/21, `rt_sec_host` 10/10, `rt_server_islands` 7/7, `hermetic` 1/1 — regressions around `gate.blood`/`ctx.blood`/`server_islands`).
- Every round-6 rt row except U14 is implemented and proven vs real Astro 7.5.3 (`@astrojs/node` live servers and/or executable Node oracles of Astro's own modules) on `CONF_FW=HEAD`. U14 has an exact `[N/A?]` proposal above. All failed smoke run dirs of ours were cleaned; no test servers of ours left running.
