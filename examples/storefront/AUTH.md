# Stillroom account integrations

Use disposable accounts and test passwords on loopback. The server and tests run in Blood 0.0.19.
The mailbox simulates delivery for one trusted local operator who can read **every** message.
This exercises the ownership challenge locally. It cannot prove control of an internet address.
The server sends no external email and exposes no web inbox.

## Start the example

From `examples/storefront`, follow the [build instructions](README.md#try-sign-in) and run the
following in a private shell. The directory must be owned and controlled by you, outside
`public/` and `dist/`. Use a separate key per database. Generate it only once and keep it
separate from database backups. The example uses OpenSSL only to provision the key.

```sh
umask 077
mkdir -p .storefront/mail
chmod 700 .storefront .storefront/mail
export STILLROOM_MAIL_DIR="$PWD/.storefront/mail"
export BLOODSTRO_DATABASE_FILE="$PWD/.storefront/native.db"
test -f .storefront/mfa.key || openssl rand -hex 32 > .storefront/mfa.key
export STILLROOM_MFA_KEY="$(cat .storefront/mfa.key)"
./dist/server --host 127.0.0.1 --in-process
```

The two optional settings work independently. Omitting both leaves the usual registration,
login and shop flow available. Previously enrolled accounts still require a second factor.
Keep the same key on restart. A missing or incorrect key prevents authenticator validation.
A saved recovery code still works with the password.

## Verify and recover

1. Register or sign in at [Stillroom](http://127.0.0.1:4412). Under **Email verification**,
   select **Request verification code**. In a private terminal, open the matching
   `.storefront/mail/verify-*.txt` file. Check its recipient. Paste the 64-character code
   into **Verification code** and select **Verify email**.
2. Sign out and select **Forgot password?**. Submit the same email, then use the code
   in `.storefront/mail/reset-*.txt` at [Reset password](http://127.0.0.1:4412/reset).
   Choose a new password of 15 to 128 characters and sign in again.
3. Delete local messages when done. Each new message replaces the previous one for that
   recipient and purpose. Files remain on disk after redemption or expiry.

The server checks for a mode 0700 directory and atomically replaces mode 0600 files.
Filenames use a SHA-256 digest of the normalized address. The database holds only digests
of 32 random token bytes encoded as hex. Codes travel in POST bodies, expire after 15
minutes, and are checked under the same SQLite write lock as redemption. Verification
requires a session for that address. Sign-up and shopping do not require verification.

Only verified addresses get reset mail. The request returns the same confirmation for unknown,
unverified and verified addresses. Local filesystem timing can differ. Reset invalidates all
sessions for that address and requires a new sign-in, including any active second factor.
Changing or resetting a password also cancels outstanding email codes and incomplete
authenticator setups. The server shares a 30-submission rolling minute across account actions.
There are separate five-attempt limits per address for credentials, mail requests, code
redemption by purpose and authenticator management.

## Set up an authenticator

On **Account**, enter your password under **Two-step sign-in**. Enter the displayed Base32
key manually in a test authenticator using time-based SHA-1, six digits and 30 seconds.
Confirm in the same session within ten minutes. Save the single-use recovery code privately
when it appears. Enabling the factor ends other sessions.

On the sign-in page, expand **Using an authenticator?** and enter a fresh code with the
password. Wait for the next code after each successful use. Changing your password or
turning off the authenticator also requires a fresh code. Turning it off ends all sessions.
If you lose the device, sign in with your password and the recovery code. This removes
the factor and ends previous sessions. Set it up again with a new seed.

The server accepts one adjacent time step in either direction and records the last accepted
step transactionally to reject replays. Blood's ChaCha20-Poly1305 protects each 20-byte
seed in Base32 form with a random 12-byte nonce and the account address as associated data.
SQLite stores only a SHA-256 digest of the random 16-byte recovery code.

## GitHub sign-in

Follow the [GitHub setup and offline test](GITHUB.md) to link an existing local
account by GitHub user ID. Signing in through GitHub still requires a fresh
authenticator code when enrolled. Keep your local password for recovery.

## Evidence and limits

Run [the server tests](tests/check/store_tests.blood) after building.

```sh
(cd tests && blood pkg fetch && BLOOD_NO_VERDICT_CACHE=1 blood test --timeout 40 -k "through the native server")
```

The test launches the compiled server on 127.0.0.1 port 45451 with a temporary database,
a private mailbox and an empty tool search path. It checks cross-account rejection,
resend and reuse, reset session revocation, session-bound enrollment, authenticator replay,
persistence of MFA through password reset, and recovery. The test authenticator checks
the six-digit suffix of an [RFC 6238 Appendix B](https://www.rfc-editor.org/rfc/rfc6238.html#appendix-B)
vector before using fresh codes.

An independent local HTTP and SQLite check also exercised the mode 0700 requirement,
expiry, invalidation on password change, rejection with a different MFA key, replay
after a restart and authenticated removal of a factor. This was a manual check against
an isolated build, separate from the committed Blood test.

- [Travis Jeffery’s blood-totp](https://github.com/travisjeffery/blood-totp/tree/78ce4e7b2a63b30a4b05fed2f06346773822a8ad)
  targets Blood 0.0.22. [The local adaptation](src/lib/totp.blood) uses its RFC 4226
  truncation, decimal formatting and RFC 6238 window logic with fixed parameters and
  [the MIT notice](LICENSE.blood-totp). [Blood 0.0.19](https://github.com/anomalyco/blood/tree/v0.0.19/std/crypto)
  supplies the crypto primitives. They are unaudited. HTTP is plaintext on loopback.
- The [OWASP recovery guidance](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
  informed the generic request response and single-use, time-limited codes.
- Passkeys and OIDC are outside this working demo. [verx-auth](https://github.com/opraying/verx-auth/tree/b87078ef09206c4a96a2c7063e56aff563742c5a)
  is MIT and targets Blood 0.0.25. Its OIDC and common passkey algorithms need additional
  signature verifiers. Passkeys also require browser WebAuthn integration. The
  [Blood AuthKit demo](https://github.com/amandamartin-dev/blood-authkit/tree/893c28b96113bbd2f1911d0834d6ad3f3a30e40d)
  uses Node for token verification. [Blood 0.0.19 JWT](https://github.com/anomalyco/blood/blob/v0.0.19/pkg/jwt/README.md)
  supports HMAC and Ed25519, without RS256 or remote key discovery. The default setup needs no provider credentials,
  JavaScript runtime or external mail service.
