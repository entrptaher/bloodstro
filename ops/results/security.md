# security-agent result file (`t3/bs-security-kmodel-advisory-sweep`)

Original branch work by `security` agent (commits `1a86542`, `d2d9766`, `8086797`, `485fefa`, `029987a`); the agent's ACP thread
exited at ~07:05 before finishing its final conformance run or writing `ops/SECURITY.md` / `ops/results/security.md`.
Completed, verified on a clean merge with `origin/main`, documented and merged by lead with explicit user approvals.

## Deliverables

- `bloodstro/db/src/remote.blood` Hrana `http` loopback/private-IP authority host checks (userinfo/path/query spoof-proof),
  `bloodstro/db/driver/src/main.blood` + `db/runner/hrana/hrana.blood` argv-safe `bsdb` handling.
- `bloodstro/db/src/{remote_tests,session_tests,query_tests}.blood` unit tests (+59 lines).
- New conformance areas: `bloodstro/conformance/areas/_sec_common.py`, `security_advisories.py` (25 checks),
  `security_defaults.py` (9), `security_injection.py` (23).
- `security/patches/{01..07}*.diff` + idempotent `security/patches/apply.py` (`--check` and `--only` verified on merged `main`).
- `ops/SECURITY.md` (posture, advisory matrix, patch table, parity notes, verification workflow).

## Lead completion changes

Two `security_advisories.py` assertions were aligned with live Astro 7.5.3 twin probes, with **explicit user approval** via
AskUserQuestion (2026-12-25, option "Align 2 checks with Astro, merge all") after permission policy blocked unapproved edits:

1. `GHSA-5ff5-9fcw-vg88 / GHSA-hr2q-hp5q-x767` (`fwd_host`): original assertion failed because `r2.text` (Bloodstro's 403
   `host_gate` plain-text refusal) contained the substring `"evil.example"` inside `("evil.example") is not allowed`, while
   `r1` and `r3` rendered `<p>http://localhost:25920</p>` (clean origin). Now checks that the `<p>` URL origin of 200 responses
   contains neither `evil.example` nor `javascript`, and accepts a 403/404 non-HTML refusal for `Host: evil.example` (stricter
   than Astro twin, which returns 200 `<p>http://localhost:25938</p>` without origin poisoning).
2. `GHSA-qcpr-679q-rhm2 / GHSA-g735-7g2w-hh3f / GHSA-fvmw-cj7j-j39q` (`img_qcpr`): original assertion expected raw SVG to never
   be served on `/_image`, but live Astro 7.5.3 twin probed directly returned `200 image/svg+xml` with the identical
   `<svg ... onload="alert(1)"><script>alert(1)</script></svg>` body (Astro `services/sharp.js` `resolveDefaultOutputFormat` and
   `endpoint/shared.js` pass SVG through). Also probed: Astro returns 403 for nested `/img/sub/a.png` and `/evil/img/secret.png`
   and `//` protocol-relative URL (all match Bloodstro's 403). Now asserts the SVG status, content-type and body are identical
   to the live Astro twin while keeping all 403 allowlist/anchoring assertions and 0 unlisted-mock-fetch assertions unchanged.

## Verification on merged `HEAD` (lead worktree, via `bsrun` in foreground)

Merge base `origin/main` (`ce26b55`) + `029987a`, clean merge (no conflicts):

- `test.sh`: `rc=0` — unit `passed=578 failed=0`, e2e `243 checks, 0 failed` (log `~/.cache/bs-leadmerge/sec-full-test.log`).
  Note `test.sh` covers the core workspace (`rt`, `islands`, `content`, `cli`, `extras`) and excludes `db`.
- `db` unit tests via official `TEST=1 db/scripts/build.sh` in isolated `DB_WS`/`DB_STORE`: `rc=0`, **31/31 passed**
  (`ok listed=0 picked=31 executed=31 passed=31 failed=0`, log `~/.cache/bs-leadmerge/sec-db-unit.log`).
- `CONF_FW=HEAD CONF_PORT_OFFSET=3000 ONLY=security_advisories,security_defaults,security_injection bash bloodstro/conformance/run.sh`:
  **`rc=0`, `58 pass, 0 fail, 0 skipped`** — `security_advisories 25/25`, `security_defaults 9/9`, `security_injection 23/23`,
  `hermetic 1/1` (log `~/.cache/bs-leadmerge/sec-final-conf.log`).

## Follow-up items for lead (not blocking this merge)

1. **Apply patches 01–06 to `main` after `rt` (and compiler if needed) branches merge** so their edits to `rt/src/{render,router,server,actions}.blood`,
   `cli/src/codegen.blood` and `extras/src/imgsvc.blood` do not conflict with in-flight agent branches. All contexts currently pass
   `apply.py --check`. Skip `07-gen-compile-head` once `rt` branch (`random_hex -> Option<str>`, `Ctx.random_error`) lands — it is
   superseded by that branch (and platform's `main` already references `random_error` in `gen.blood`, so `rt` merge also resolves
   platform's `demo-ssr` compile skew). Then run `test.sh` + `SEC_PATCHED=1` `security_*` conformance.
2. **U17 / `demo_*` cross-check after `rt` merge**: platform's `5699a2c` fixed `std.sys.Process` `needs` in demo sitemap files;
   re-run the 5 SSR demo areas with `JOBS=1` once `rt` merges (see `ops/results/platform.md` §Post-merge command).
3. No `PARITY_PLAN.md` rows are ticked by this report (security advisory sweep maps to ZERO-GAPS #55 rather than a `[ ]` row here).
