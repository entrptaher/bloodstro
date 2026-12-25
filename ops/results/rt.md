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
