# Stillroom orders

Sign in, add a product and choose **Continue to test checkout**. Use invented guest
details, a UK delivery address and the **Paid** test outcome. Follow the shop's
return link to **Orders**. Visit `/orders` again to refresh the order, payment and
fulfilment states. Only purchases made through this Stillroom account and shop
appear here. The email typed at checkout does not link accounts. If payment is
pending, finish in the original hosted checkout tab. Starting checkout again
can produce a link containing an order token, so Stillroom sends that retry
back to the private status page. Keep the hosted tab open until payment ends.

## Reproduce the local test

Use the [Stillroom build and database setup](README.md) with the pinned Blood Shop
and an isolated test store. Keep `PUBLIC_URL=http://localhost:45431`,
`PORT=45431`, `PAYMENTS_MODE=off` and `MAIL_MODE=log` on Blood Shop. Use its classic
hosted checkout and built-in test provider, without external mail, webhooks or
payment keys. Stillroom needs only the matching publishable key.

The upstream [cart seed](https://github.com/mattstyles333/blood-shop/blob/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7/examples/cart/seed.sh)
has no shipping rate. For a fresh store, use the
[other-shop seed](https://github.com/mattstyles333/blood-shop/blob/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7/examples/other-shop/seed.sh)
instead. It creates a stocked mug and UK postage. From the Blood Shop checkout,
with its database and token secret set, capture just the publishable key from
the generated HTML. Run this once per new store.

```sh
export SHOP_URL=http://localhost:45431
SHOP_KEY=$(examples/other-shop/seed.sh ./bloodshop "$SHOP_URL" http://127.0.0.1:4412 stillroom-orders |
  sed -n 's/.*data-key="\([^"]*\)".*/\1/p')
export SHOP_KEY
```

The upstream demo catalog with UK postage also works. In the same shell, from
the Stillroom directory, run the following. The test starts its own server on
`127.0.0.1:45452` with a temporary SQLite database. Each opted-in run places
one test order and consumes stock in the shop's PostgreSQL database. Without
the opt-in, this test only checks sign-in, allowed methods and offline behaviour.

```sh
umask 077
bloodstro build
cd tests
blood pkg fetch
STILLROOM_TEST_ORDER=1 BLOOD_NO_VERDICT_CACHE=1 blood test -k 'hosted order' --timeout 60
```

[The Blood test](tests/check/order_tests.blood) uses the storefront forms, exchanges
the one-use checkout link for the shop's cookie and submits contact, address,
delivery and payment forms. It requires the test-only outcome control, sends
the displayed cart version and amounts, and chooses the test provider's bank
redirect. It checks the unpaid state before approving the payment and following
the return link. A second account registered with the checkout email cannot
read the receipt. A new basket leaves the receipt intact.

On the pinned demo catalog, the native test saw **pending payment** and
**unpaid** before approval, then **confirmed**, **paid** and **unfulfilled**.
A separate PostgreSQL check matched the order total (£14.00 plus £3.95
postage) to the test provider's paid amount of 1,795 GBP minor units.
The immediate **Paid** checkout path and the offline test also passed.

## How payment is verified

- [The shop client](src/lib/shop.blood) reads the member's cart from Blood Shop.
  A completed cart with an open order can still need payment. Stillroom keeps
  the cart while that order is open or the final order reference is missing.
- [The orders handler](src/lib/orders.blood) saves the placed order's ID and
  holder token in private SQLite before releasing the basket. Both `/shop` and
  `/orders` do this, so another tab can discover completion first. Keep this
  database private. Losing it also loses Stillroom's receipt history.
- A receipt URL selects a cart reference scoped to the signed-in member, shop
  origin and publishable key. It carries no holder token. Each view reads
  `GET /v1/orders/{id}` with the stored `Order-Token` and renders only the
  order number, items, total and current states. Query parameters cannot
  confirm payment. Orders are discovered when a member revisits the site,
  so this page is unsuitable as a fulfilment trigger.

## Other providers

Blood Shop owns the payment boundary. Its
[hosted checkout](https://github.com/mattstyles333/blood-shop/blob/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7/docs/cart.md#the-hosted-checkout)
supports the [test, Stripe and Revolut adapters](https://github.com/mattstyles333/blood-shop/blob/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7/docs/payment-adapters.md).
Only the local test provider was exercised. A separate sandbox deployment needs
a merchant sandbox account, provider and webhook secrets held by Blood Shop,
`PAYMENTS_MODE=sandbox`, an HTTPS shop URL and the provider's webhook endpoint
on Blood Shop. Follow the upstream [Stripe](https://github.com/mattstyles333/blood-shop/blob/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7/docs/operate.md#stripe)
or [Revolut](https://github.com/mattstyles333/blood-shop/blob/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7/docs/operate.md#revolut)
setup and event list. This loopback example has no live-payment configuration,
external notifications or shipping integration.
