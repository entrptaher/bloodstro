# Optional Stillroom mail delivery

This standalone Blood 0.0.19 example forwards verification and password reset codes
from [Stillroom’s private mailbox](../storefront/AUTH.md) to explicitly approved
recipients through Resend. It runs once and exits. The storefront keeps its local
mailbox, existing UI and independent server process. **Delivery is off by default.**

## Reproduce safely

From `examples/mail-delivery` on Linux, with Blood 0.0.19 on PATH and all delivery
settings unset, run the following commands. Fetching the pinned Blood packages
requires a package cache or network access. The tests themselves are offline.

```sh
blood pkg fetch
blood check
BLOOD_NO_VERDICT_CACHE=1 blood test --timeout 40
mkdir -p dist
blood build delivery.main --dev -o dist/mail-delivery
./dist/mail-delivery
```

The last command exits silently with status 0. The native tests use invented
addresses, a private temporary directory, a live SQLite WAL writer and Blood’s
in-memory HTTP stub. They check the serialized request, allowlist isolation,
expiry, replacement, retries, locks, permissions and unsafe inputs. They require
no provider account, network listener or running storefront. The compiled worker
needs no shell, JavaScript, Node, Python, SQLite CLI or external HTTP client.

## Operator configuration for real submissions

Only enable this for consenting test recipients. First set up the [local server
and mailbox](../storefront/AUTH.md) with a private database and mailbox outside
the site. Use trusted, owner-controlled paths and an accurate system clock.
Give **only the worker** the provider key, using a private process environment.
Keep credentials and recipient lists out of source, command arguments, CI logs
and the server environment. Use a sending-only key scoped to a verified domain.

| Worker environment variable | Required value when enabled |
| --- | --- |
| `STILLROOM_MAIL_DELIVERY` | Exactly `resend`. Every other value exits before opening files or making requests. |
| `STILLROOM_MAIL_DIR` | Same canonical absolute path as the server, mode 0700. |
| `BLOODSTRO_DATABASE_FILE` | Canonical absolute path to the same existing local Stillroom SQLite database. |
| `STILLROOM_MAIL_FROM` | Single lowercase sender address on the verified domain. |
| `STILLROOM_MAIL_ALLOWLIST` | Comma-separated exact lowercase addresses, e.g. `reader@example.test,other@example.test`. No spaces, patterns or display names. |
| `RESEND_API_KEY` | Private Resend bearer key beginning with `re_`. |

After reviewing the mailbox, enable the worker last. Running the binary with
these settings **can send existing, still-valid codes immediately**. Run it
again on a private scheduler, for example once a minute. Disable the scheduler
and unset the switch to stop future submissions. Exit 2 means invalid settings.
Exit 1 means a file, lock, database, HTTP or receipt operation failed. Other
eligible slots can still succeed. Retry on the next scheduled pass, backing off
on repeated failures. Exit 0 includes disabled, empty, stale and already accepted
slots. Diagnostics never print addresses, paths, codes, credentials or responses.

## What happens to a code

- The worker derives the two [slot names](../storefront/src/lib/mail.blood) for each
  allowlisted address. It never enumerates other recipients. It requires a regular
  mode 0600 file, reads at most 513 bytes without following symlinks, and checks
  the exact purpose, address, template and 64 lowercase hex characters.
- A [Blood SQLite reader](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/bsqlite)
  checks the committed address, purpose, code digest and 15-minute expiry. A stale
  or future mtime, uncommitted issue, redeemed code or replaced slot is skipped.
  No server tables are modified and no database transaction spans the HTTP call.
- One [Resend request](https://resend.com/docs/api-reference/emails/send-email)
  per code goes to `https://api.resend.com/emails` with a single recipient,
  plain text, [bearer authentication and User-Agent](https://resend.com/docs/api-reference/introduction).
  The [Blood HTTP client](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/http)
  uses system TLS trust, denies private IPs and cleartext, and follows no redirects.
  Resend and the recipient’s mail infrastructure receive the address and code.
- A nonblocking directory lock serializes workers. Only HTTP 200 with a nonempty
  JSON `id` earns a mode 0600 atomic `.sent` receipt containing the SHA-256 digest
  of the original note. Keep receipts in the private mailbox. Neither success nor
  failure deletes or rewrites a `.txt` slot. A replacement has a different digest.
  If acceptance is uncertain, retries use the same [idempotency key](https://resend.com/docs/dashboard/emails/idempotency-keys)
  for that note. Resend keeps keys for 24 hours, longer than the code lifetime.
  Keep the same provider account and sender during retries.

Acceptance does not guarantee inbox delivery. A concurrent resend or redemption
after the last check can invalidate an in-flight message. Only the server decides
whether a code is still usable. The worker cannot retract mail already submitted.
This is a local integration example. No live provider delivery was tested.

The address validator and atomic write pattern come from this repository’s
[Stillroom auth](../storefront/src/lib/auth.blood) and mailbox code under the
[project MIT license](../../LICENSE). The locked HTTP, TLS and SQLite packages
come from [Blood 0.0.19 (MIT)](https://github.com/anomalyco/blood/blob/v0.0.19/LICENSE).
