# Integration verification

These changes are on `main` after [v0.1.1](https://github.com/entrptaher/bloodstro/releases/tag/v0.1.1).
[Build the CLI from source](../README.md#build-from-source) to try them. The storefront, mail worker and CMS sync
worker use Blood and run without Node or npm. The separate Astro comparison suite uses JavaScript
tooling, as do optional framework renderers and the Sätteri compatibility mode.

## What you can run

| Feature | Verified behavior | Scope |
| --- | --- | --- |
| [Integration catalog](guides/plugins.md#browse-the-offline-catalog) | List, search, inspect, discover local hooks and install supported entries twice | 38 entries, including 13 installable recipes, settings or deployment options. The others describe built-ins, loaders, examples and renderers. |
| [Accounts](../examples/storefront/AUTH.md) | Registration, session expiry and revocation, password changes, verification, reset, authenticator enrollment, replay rejection and one-use recovery codes | Private local mailbox by default. No passkeys. Keep test accounts on loopback. |
| [GitHub OAuth](../examples/storefront/GITHUB.md) | Password-confirmed linking, sign-in, unlinking, cancellation, state and code replay, conflicting links and MFA | The production build uses GitHub HTTPS endpoints. A local Blood provider drove the tests. Live GitHub consent is unverified. |
| [Mail delivery](../examples/mail-delivery/README.md) | Four offline tests cover verification and reset emails, invalid codes, retries and replacement messages | Resend requests use a stub. Delivery defaults to off and requires an explicit recipient list. |
| [Orders](../examples/storefront/ORDERS.md) | Two member accounts, isolated baskets, test bank redirect, pending and paid states, private receipts and new baskets after checkout | Blood Shop and PostgreSQL on loopback. Stripe and Revolut sandboxes remain untested. No live charges, shipments or messages. |
| [Reading room](../examples/cms-sync/README.md) | Poll, validate, persist and refresh collections. Failed imports retain the previous snapshot. | Public reads include Payload, a Strapi-compatible API, RSS, Atom, JSON and GitHub releases. See the [loader evidence](guides/integrations.md) for credentials and stub coverage. |
| [Dispatch](../bloodstro-demo/src/pages/dispatch/index.bstro) | Browse ten stories and filter by source | Saved Contentful, Strapi and Payload responses keep the demo reproducible offline. |
| [Earth gallery, atlas and handbook](../bloodstro-demo/EARTH-AND-HANDBOOK.md) | 16 photographs, bilingual routes, keyboard filters and 12 new handbook chapters with search | Static and server builds. The original six documentation pages share the search index. |
| [Dashboard and playground](../bloodstro-demo/ondemand/README.md) | Watch SQLite guestbook changes and edit shareable Counter, Swatch and Callout snippets | Server build. The playground accepts a small component syntax and never runs arbitrary submitted Blood. |

## How to repeat the checks

- [Build Field Notes](../bloodstro-demo/README.md#build-and-run), visit `/examples` and run
  [the route checks](../bloodstro-demo/test/routes.sh) against each output mode. The server
  also has [dashboard and playground tests](../bloodstro-demo/test/dashboard_playground.py).
- [Run Stillroom's native tests](../examples/storefront/README.md#verification) first without a shop.
  The [opt-in order test](../examples/storefront/ORDERS.md#reproduce-the-local-test)
  creates a paid test order and consumes one item of test stock.
- Run the [GitHub exchange](../examples/storefront/GITHUB.md#run-the-offline-test) in a
  temporary project and the [mail checks](../examples/mail-delivery/README.md#reproduce-safely)
  with delivery disabled. Both use local test data.
- Run the [CMS checks](../examples/cms-sync/README.md#checks) for edits, removals,
  recovery after a failed refresh and persistence across restarts.

## Remaining verification

- [ ] Verify live GitHub consent with a test OAuth App. Passkeys remain unimplemented.
- [ ] Verify external delivery and payment sandboxes with dedicated test accounts.
- [ ] Run authenticated CMS checks with read-only test credentials. Public and local test
  coverage is listed separately in the [integration guide](guides/integrations.md).
- [ ] Complete the full browser conformance run and the controlled [benchmark](../bench/README.md)
  before updating performance claims. The [parity plan](PARITY_PLAN.md) tracks individual gaps.
