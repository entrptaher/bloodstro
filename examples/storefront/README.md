# Stillroom

A Bloodstro storefront with real accounts and an optional [Blood Shop](https://github.com/mattstyles333/blood-shop)
catalog, basket and hosted test checkout. The forms work without client JavaScript. Use invented details
and a unique test password. This example runs on loopback for local development.

## Try sign-in

Build [Bloodstro from this checkout](../../README.md#build-from-source) with Blood 0.0.19.
From this directory, run the following commands. No Node, npm or JavaScript SDK is needed.

```sh
umask 077
bloodstro build
mkdir -p .storefront
export BLOODSTRO_DATABASE_FILE=.storefront/native.db
./dist/server --host 127.0.0.1 --in-process
```

Open [Stillroom](http://127.0.0.1:4412), choose **Create an account** and register with a test email
and a password of 15 to 128 characters. Registration starts a session automatically. Open another
browser profile and sign in again to see the active session count. Changing the password signs out
the other profile. Stop and restart the app to check that accounts and unexpired sessions persist.

- Use `PORT` to change 4412. Keep the host at 127.0.0.1 to match the origin check.
- The server binds directly in one process with `--in-process`. A crash ends that process.
- Keep the SQLite database and its journal files private, outside `public/` and `dist/`.
  The previous Node example's `.storefront/accounts.sqlite` remains untouched. Create a fresh
  test account here. Old passwords, cookies and carts are not imported.
- Account features work without a shop. Each session lasts 24 hours.

### Verify an address or add a second factor

The [account setup guide](AUTH.md) enables a private local mailbox for verification
and password resets. It also covers authenticator enrollment, recovery codes and
how to keep the MFA key across restarts. These features are optional.

### Sign in with GitHub

[Link a GitHub account](GITHUB.md) after confirming your local password and any
authenticator code. The optional integration includes a native loopback test that
needs no real credentials.

## Connect a test shop

Use an isolated [Blood Shop checkout](https://github.com/mattstyles333/blood-shop/tree/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7)
and its own disposable PostgreSQL 17 database. The following steps assume a local test machine, a running database, and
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
export TOKEN_SECRET=$(openssl rand -hex 32)
./bloodshop migrate
PUBLIC_URL=http://localhost:45431 PORT=45431 ./bloodshop serve
```

In another terminal in the Blood Shop checkout, point `DATABASE_URL` at the same database and
set the same `TOKEN_SECRET`. The upstream seed creates a **new** store. Run it once and save the
printed publishable key. For a complete test purchase, use the [seed with UK postage](ORDERS.md#reproduce-the-local-test)
instead of the cart-only seed below. The cart-only seed stops at checkout.

```sh
examples/cart/seed.sh ./bloodshop http://127.0.0.1:45431
```

Back in this example, keep `BLOODSTRO_DATABASE_FILE` set and restart Stillroom.

```sh
export SHOP_URL=http://localhost:45431
export SHOP_KEY=pk_replace_with_publishable_key
./dist/server --host 127.0.0.1 --in-process
```

Keep the shop on `localhost` and Stillroom on `127.0.0.1` so they have distinct cookie hosts.
Use a publishable key only. Visit **Shop**, add a
variant, and open **Continue to test checkout**. The store supplies prices and stock and owns
checkout. The example lists available simple variants from the first six products. It skips products
requiring configuration. From the signed-in menu, choose **Orders** to revisit your
[private receipts and payment status](ORDERS.md). No live payment or shipment occurs.

The minimal source build above omits the optional wallet bundle. Its checkout can request
`/pay.js` and receive a 404, then fall back to the standard test payment form. To include
wallet scripts, follow the upstream browser build instructions for `tools/engine.sh` before
building the shop binary. The local test flow used the standard form.

## How it works

- [The page](src/pages/%5B...path%5D.bstro) renders HTML forms. [Request handling](src/lib/view.blood)
  checks the host, origin, content type and body size. Member responses use `private, no-store`.
- [Account handlers](src/lib/auth.blood) use Blood's Argon2id with 16 random salt bytes,
  19 MiB, two passes and one lane. The browser holds a random 32-byte token in an HttpOnly,
  SameSite=Lax cookie. SQLite stores its SHA-256 digest. A password change replaces all sessions
  in one transaction. SQLite tracks five failed attempts per email and 30 total submissions
  across the local server in a rolling minute.
- [The shop client](src/lib/shop.blood) calls Blood Shop's HTTP API directly. SQLite holds the
  cart token for each member and store. Prices and totals come from the shop. Only a checkout
  URL under the configured shop origin can receive the redirect.

**Local test data only.** Blood 0.0.19's [crypto](https://github.com/anomalyco/blood/blob/v0.0.19/std/crypto/README.md)
and TLS are unaudited. The example uses plain HTTP on loopback. The mailbox simulates delivery.
Passkeys are unavailable. The Field Notes `bs_user` cookie is unrelated.

## Verification

Run the following after building. Disable the verdict cache so every run exercises the current
server binary and shop settings.

```sh
(cd tests && blood pkg fetch && BLOOD_NO_VERDICT_CACHE=1 blood test --timeout 40)
```

[The native tests](tests/check/store_tests.blood) launch the server on `127.0.0.1:45451`
with a temporary SQLite database and an empty tool search path. With `SHOP_URL` and `SHOP_KEY`
set they also create baskets, check isolation, open a hosted checkout and remove the item.
Use a disposable test store. Only the [opt-in order test](ORDERS.md#reproduce-the-local-test)
submits test customer details and completes payment with the shop's test provider.
