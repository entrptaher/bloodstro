# Bloodstro handoff · 2026-12-30 UTC

Work stopped at the owner's request. Start from GitHub `main` in a fresh clone. The last code
checkpoint before this handoff is `b674bf8`. All agents finished and the remaining local jobs
were stopped. No prior chat, sibling checkout, local database or private build cache is required
to read this handoff. No new release was cut. The [v0.1.1 release](https://github.com/entrptaher/bloodstro/releases/tag/v0.1.1)
is still at `af025b1`. Build from source for the changes below.

## Goals and working agreements

- Keep application logic, authentication, commerce, loaders and workers in Blood. The reference
  Astro suite and optional JS framework and Sätteri compatibility modes use separate JS tooling.
- Prefer existing permissively licensed Blood projects, check licenses and give credit. Avoid GPL.
- Aim for Astro 7.5.3 parity and beat the best eligible Astro variant on each benchmark row.
  Include Node, Bun build and runtime, compiled Bun with and without bytecode, and Bun static.
  Budget and performance goals remain open. See the [parity plan](docs/PARITY_PLAN.md),
  [feature matrix](docs/guides/parity.md) and [benchmark protocol](bench/README.md).
- Keep builds bounded, commit small reviewed changes, and push checkpoints to GitHub. Use
  private build workspaces for concurrent work. Run the final benchmark alone on an idle host.

## What shipped to main

- [Integration verification](docs/INTEGRATION_STATUS.md) tracks the offline catalog, CMS and
  account demos, payment tests and remaining provider checks. The catalog has 38 entries,
  13 of which install a recipe, setting or deployment option. Try `bloodstro integrations list`.
- [Stillroom](examples/storefront/README.md) includes native SQLite accounts, password sign-in,
  verification, resets, session revocation, TOTP and recovery codes. [GitHub OAuth](examples/storefront/GITHUB.md)
  landed in `50158dd` with explicit password-confirmed linking and MFA. The optional
  [Resend worker](examples/mail-delivery/README.md) landed in `a288507` and defaults to off.
  Use disposable accounts on loopback. Blood 0.0.19 cryptography is unaudited.
- [Orders](examples/storefront/ORDERS.md) covers Blood Shop, baskets, test checkout, payment
  status and member-only receipts. [Reading room](examples/cms-sync/README.md) refreshes typed
  CMS content and retains the last valid snapshot. [Field Notes](bloodstro-demo/README.md)
  has an `/examples` index, Dispatch, gallery, bilingual atlas, handbook with search,
  SQLite dashboard and a limited component playground.
- Framework work includes Markdoc components, Markdown hooks, external loader watches, text
  streaming, environment diagnostics, build profiling and isolated compiler databases.
  `e00f39f` reduced generated demo source to 244,337 bytes and the route unit to 36,731 bytes.
  All 269 output files and 86 source maps matched the earlier version. Both size targets remain
  open. See [build measurements](bloodstro/cli/BUILD_PERF.md).

## Verification at stop

These checks span several commits. There is no complete green run of the final checkpoint.

- 530 core tests passed on the combined CLI/runtime/content build. 82 executable docs examples
  passed on the earlier pass. Three catalog guide examples passed after mail delivery was added.
  The final CLI rebuild after OAuth catalog edits succeeded. Its test and docs rerun was interrupted.
- Both demo output modes passed route checks (35 static and 40 server). Browser checks passed for
  the new demos. Eight live-edit checks passed with both baseline and static fallback.
- GitHub exchange, replay, account isolation and MFA checks passed against a local Blood provider.
  Four mail tests passed offline. Earlier local Blood Shop and PostgreSQL test orders passed.
  The combined storefront rebuilt with OAuth, but the final combined order retest was stopped.
- The full visual run was pinned to `93f38b3` and stopped after **652 passes and four failures**.
  It never reached every suite. The failures and follow-up are listed below.

| Failure in the interrupted run | Follow-up |
| --- | --- |
| Hermetic audit | Island workspace moved into the run directory. Audit passed afterward. |
| Integration installation | Isolated config and hook databases. All 14 integration checks passed, including concurrent cold builds and dev middleware. |
| Fontsource output | `56c8f02` handles missing subset comments. All 21 loader tests passed. The live comparison was interrupted and still needs verification. |
| Astro DB fixture | A stale dependency symlink was repaired locally. All 11 DB CLI checks passed with an isolated project. `b674bf8` also changes other DB suites, which still need a full rerun. |

The focused Markdown rerun passed 8/8 and config passed 18/18. A quick benchmark on the release
revision was interrupted. Do not publish those timings or treat them as a completed comparison.

## Resume on a new Linux machine

Use the [source build instructions](README.md#build-from-source) for Blood 0.0.19 and
[contributor setup](CONTRIBUTING.md) for browser tooling and optional dependencies.
Start in a new directory and use the checkout's own CLI.

```bash
git clone https://github.com/entrptaher/bloodstro.git
cd bloodstro
export PATH="$HOME/.blood/bin:$PATH" BLOOD_JOBS=1
export BLOODSTRO_HOME="$PWD/bloodstro" BS_WS="$HOME/.cache/bs-build/resume-ws"
blood --version
bash bloodstro/cli/scripts/build.sh
export PATH="$PWD/bloodstro/cli/out:$PATH"
bloodstro version
bloodstro integrations search oauth
(cd "$BS_WS" && BLOOD_NO_VERDICT_CACHE=1 blood test --all-reaching bloodstro.cli bloodstro.rt bloodstro.content)
bash bloodstro/loaders/scripts/standalone.sh test bloodstro.loaders
bash docs/check.sh
```

1. Repeat the [storefront tests](examples/storefront/README.md#verification), [offline OAuth exchange](examples/storefront/GITHUB.md#run-the-offline-test),
   [offline mail checks](examples/mail-delivery/README.md#reproduce-safely) and [local order test](examples/storefront/ORDERS.md#reproduce-the-local-test).
   The last one consumes test inventory. Recreate local test services from the guides. No keys,
   test databases, private mailbox files, virtual environments or local launchers were committed.
2. Install the Astro reference dependencies separately. The DB reference uses Astro 6.4.8 and
   @astrojs/db 0.21.3 because Astro 7 removed that integration. Use the following from the root.

```bash
(cd astro-compare && npm ci)
export BLOODSTRO_ASTRO_NM="$PWD/astro-compare/node_modules"
export ASTRO_DB_DIR="$HOME/.cache/bs-db/ref-0213"
mkdir -p "$ASTRO_DB_DIR"
(cd "$ASTRO_DB_DIR" && npm install --no-audit --no-fund --save-exact astro@6.4.8 @astrojs/db@0.21.3)
ONLY=content_net,db_cli,build_integrations,content_r6_md JOBS=2 bash bloodstro/conformance/run.sh
```

3. Before the full run provision the isolated DB services referenced by
   [the DB harness](bloodstro/conformance/areas/_db.py). PostgreSQL and Redis start scripts
   (`~/.cache/bs-db/pg.sh`, `redis.sh`) and the sqld binary and test JWT material under
   `~/.cache/bs-db/sqld` were machine-local. Use dedicated disposable instances. The PostgreSQL
   suite resets its test schema. Never point it at a shared or production database.
   Recreate Playwright and optional framework, Tailwind and image tool dependencies. Check
   [the harness inputs](bloodstro/conformance/hermetic_audit.py). Run
   `BS_VISUAL=1 JOBS=3 bash bloodstro/conformance/run.sh` with free ports and ample disk.
4. Address residual failures and the open build CPU, memory, generated-size and edit budgets.
   Stop builds, servers and browser sessions before `bash bench/final.sh`. Respect its idle
   check and verify Node and Bun versions. Update the scoreboard and charts only after a
   completed controlled run. Check GitHub Actions for the latest push.
5. Live GitHub consent, Resend delivery, authenticated CMS checks and Stripe/Revolut sandbox
   payments still require authorized test credentials. Passkeys and OIDC remain unimplemented.
   See [account integration research](examples/storefront/AUTH.md) before choosing a dependency.
