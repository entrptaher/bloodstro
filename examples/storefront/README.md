# Stillroom

A Bloodstro storefront with real accounts and an optional [Blood Shop](https://github.com/mattstyles333/blood-shop)
catalog, basket and hosted test checkout. The forms work without client JavaScript. Use invented details
and a unique test password. This example runs on loopback for local development.

## Try sign-in

Use [Bloodstro from this checkout](../../README.md#build-from-source), Node 22.13+ and npm.
From this directory, run the following commands.

```sh
npm ci
npm run build
npm start
```

Open [Stillroom](http://127.0.0.1:4412), choose **Create an account** and sign in with an email
and a password of 15 to 128 characters. Registration starts a session automatically. Open another
browser profile and sign in again to see the active session count. Changing the password signs out
the other profile. Stop and restart the app to check that accounts and unexpired sessions persist.

- `PORT` and `RENDER_PORT` default to 4412 and 4413. Open only the first port. The gateway starts
  and stops the second process, which accepts only internal render requests.
- `STORE_DATA` defaults to the ignored `.storefront/` directory. Keep it private and outside
  `public/` and `dist/`. It contains SQLite account data, cart tokens and the generated signing secret.
- With no shop configured, sign-in, session counts, password changes and logout work independently.

## Connect a test shop

Use an isolated [Blood Shop checkout](https://github.com/mattstyles333/blood-shop/tree/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7)
and its own disposable PostgreSQL 17 database. The example uses its official SDK, which is distributed
in the source tree. The following steps assume a local test machine, a running database, and
`DATABASE_URL` set to that empty database. Blood Shop listens on all interfaces, so run it on a
private development machine. Use the [upstream setup instructions](https://github.com/mattstyles333/blood-shop/blob/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7/docs/setup.md)
for its separate Blood 0.0.28 compiler. Bloodstro itself stays on 0.0.19.

In a separate directory, run the following once. Keep the token secret stable across shop restarts.

```sh
git clone https://github.com/mattstyles333/blood-shop.git
cd blood-shop
git checkout --detach c9f9943d1bc9dd81601c6c8d0069543282b4f5c7
blood pkg fetch
blood build shop.main -o bloodshop
(cd sdk && npm ci --ignore-scripts && npm run build)
export TOKEN_SECRET=$(openssl rand -hex 32)
./bloodshop migrate
PUBLIC_URL=http://localhost:45431 PORT=45431 ./bloodshop serve
```

In another terminal in the Blood Shop checkout, point `DATABASE_URL` at the same database and
set the same `TOKEN_SECRET`. The upstream seed creates a **new** store. Run it once and save the
printed publishable key.

```sh
examples/cart/seed.sh ./bloodshop http://127.0.0.1:45431
```

Back in this example, after `npm ci`, link the built SDK and restart Stillroom.

```sh
npm install --no-save --ignore-scripts /absolute/path/to/blood-shop/sdk
export SHOP_URL=http://localhost:45431
export SHOP_KEY=pk_replace_with_publishable_key
npm start
```

Keep the shop on `localhost` and Stillroom on `127.0.0.1` so they have distinct cookie hosts.
Use a publishable key only. A later `npm ci` removes the optional link. Visit **Shop**, add a
variant, and open **Continue to test checkout**. The store supplies prices and stock and owns
checkout. The example lists available simple variants from the first six products. It skips products
requiring configuration. No real payment provider, shipping or order fulfillment is configured.

The minimal source build above omits the optional wallet bundle. Its checkout can request
`/pay.js` and receive a 404, then fall back to the standard test payment form. To include
wallet scripts, follow the upstream browser build instructions for `tools/engine.sh` before
building the shop binary. The local test flow used the standard form.

## How it works

- [server.mjs](server.mjs) accepts forms at a fixed origin, limits request size, filters inputs,
  checks the session on protected routes and marks responses private and uncacheable.
- [auth.mjs](auth.mjs) uses [Better Auth](https://better-auth.com/docs/authentication/email-password)
  for password hashing, verification, session cookies, expiry and revocation. Sessions last 24 hours.
  The built-in rate limiter uses the socket address. Its counters reset on restart.
- [shop.mjs](shop.mjs) associates the opaque cart token with the authenticated user ID in SQLite.
  The browser supplies a SKU or line ID. Prices and totals come from the shop. Only the configured
  shop origin can receive a checkout redirect.
- [The Blood view](src/lib/view.blood) decodes a typed display model for the
  [server page](src/pages/index.bstro). The gateway passes no passwords, session cookies or cart
  tokens to the renderer. The gateway checks permissions before it requests any private data.

Email ownership verification, forgotten-password email, OAuth, MFA, public HTTPS deployment and
production hardening are outside this example. The Field Notes `bs_user` cookie is unrelated.
Never use that middleware exercise for access control.

## Verification

Run `npm test` after the build. It uses a temporary SQLite database and launches its own servers
on 45451 and 45452 (override with `TEST_PORT` and `TEST_RENDER_PORT`). Set
`CHROMIUM=/path/to/chromium` to include the browser flow. With `SHOP_URL` and `SHOP_KEY` set,
the tests create test baskets and request checkout links on that server. Use only a disposable store.
The browser test opens the hosted checkout and stops before submitting any customer or payment details.
