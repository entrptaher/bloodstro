# Link GitHub to a Stillroom account

Use a disposable local account. GitHub sign-in is optional. When either setting is
absent or empty, the sign-in and account pages omit GitHub and the routes return
404. Password sign-in, existing second factors, the mailbox and the shop work
independently.

## Configure a GitHub OAuth App

1. Follow the [local build and database instructions](README.md#try-sign-in).
   Use a dedicated [GitHub OAuth App](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/creating-an-oauth-app).
   For the default port, set its callback URL to
   `http://127.0.0.1:4412/github/callback`. Match `PORT` exactly if you change it.
   Keep the host at `127.0.0.1` and use the exact path without a trailing slash.
2. Supply `STILLROOM_GITHUB_CLIENT_ID` and `STILLROOM_GITHUB_CLIENT_SECRET` as
   private environment variables to the server at runtime. Keep them out of source,
   build logs, browser code and shell history. Restart the normal server with
   `./dist/server --host 127.0.0.1 --in-process`.
3. Register or sign in with a Stillroom password. On **Account**, confirm that
   password under **GitHub sign-in** and enter a fresh authenticator code if
   enrolled. Select **Link GitHub**, choose the intended GitHub account and
   approve access. Check the user ID on your account page.
4. Sign out. Select **Sign in with GitHub** and complete authorization. If
   prompted, enter a fresh Stillroom authenticator code within two minutes.
   A failed code requires a new sign-in. [Recovery codes](AUTH.md#set-up-an-authenticator)
   work only with the password.
5. To remove the link, confirm your password and any authenticator code, then
   select **Unlink GitHub and sign out**. This ends all Stillroom sessions.
   You can also [revoke the grant on GitHub](https://docs.github.com/en/apps/oauth-apps/using-oauth-apps/reviewing-your-authorized-oauth-apps).
   Revoking the grant there alone leaves the local link and existing sessions intact.
   A password change or reset also preserves the link.

## How identity is checked

[The Blood handler](src/lib/github.blood) follows GitHub’s
[web application flow](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps#web-application-flow).
Same-origin forms start authorization. The server generates independent 32-byte
random values for state and the PKCE verifier. The browser keeps the verifier in a
five-minute HttpOnly, SameSite=Lax cookie scoped to `/github`. SQLite stores digests
and binds the flow to the initiating session and local account, or to an anonymous
browser. A matching callback consumes the row atomically before exchanging the
code. The server checks expiry and the session again after the network round trip.

The [normal build](src/lib/github_provider.blood) uses fixed GitHub HTTPS endpoints.
It sends the same redirect URI at both steps, requests S256 PKCE and asks for no
extra scopes. Use a separate app because GitHub can reuse prior scope grants.
Blood’s single-hop HTTP client exchanges the code and immediately calls
[`GET /user`](https://docs.github.com/en/rest/users/users#get-the-authenticated-user).
The application neither saves nor logs GitHub access or refresh tokens. It uses
only the [durable numeric ID](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/best-practices-for-creating-an-oauth-app#use-the-durable-unique-id-to-store-the-user).
Unique database constraints enforce one link per account and one owner per ID.
A matching email or username cannot create, link or verify a member. The usual
local session and [private receipt checks](ORDERS.md#how-payment-is-verified) apply.
MFA accounts receive a single-use challenge instead of a session until the
existing authenticator check succeeds.

## Run the offline test

The normal [native test](tests/check/github_tests.blood) checks disabled operation
and inspects an authorization redirect using dummy credentials without following
it. Run it from the built storefront.

```sh
(cd tests && blood pkg fetch && BLOOD_NO_VERDICT_CACHE=1 blood test --timeout 40 -k 'GitHub OAuth')
```

For the full exchange, run the following in a subshell from `examples/storefront`
with `bloodstro` and Blood 0.0.19 on the path. Only the private copy gets
[the loopback adapter](tests/fixture/github_provider.blood). It ignores environment
credentials and uses fixed dummy values. Never deploy this copy or point it at
an existing database. The test switch affects only the test runner.

```sh
(
  set -eu
  umask 077
  scratch=$(mktemp -d)
  trap 'rm -rf "$scratch"' EXIT
  mkdir "$scratch/tests"
  cp -R src public bloodstro.config.blood "$scratch/"
  cp -R tests/check tests/workspace.blood tests/package.lock "$scratch/tests/"
  cp tests/fixture/github_provider.blood "$scratch/src/lib/"
  cd "$scratch"
  export BLOOD_JOBS=1
  bloodstro build
  cd tests
  blood pkg fetch
  blood build stillroom.main --dev -o provider
  STILLROOM_TEST_GITHUB=1 BLOOD_NO_VERDICT_CACHE=1 blood test --timeout 40 -k 'GitHub OAuth'
)
```

## Evidence and limits

Both builds and both branches of the native test passed on Linux with Blood
0.0.19. The [existing account tests](tests/check/store_tests.blood) and the
[offline order test](tests/check/order_tests.blood) also passed. For this run,
the existing tests ran sequentially with their ports changed to 45453 in private
copies. The committed tests retain their original ports.

The full exchange drives Stillroom on port 45453 and a [Blood provider](tests/check/provider.blood)
on port 45454 over loopback, with a temporary SQLite database. It checks state,
cookie and session mismatch, cancellation, swapped codes, replay, link conflicts,
sign-in, unlinking, and authenticator enforcement. Both fake profiles advertise
the same email and handle. The test expires flow and MFA records directly in the
temporary database and seeds a private receipt for the other member. The owner
could view that receipt. The GitHub-authenticated member received 404 and an
empty history.

This implementation uses the existing Stillroom password, session and
[MIT-licensed authenticator adaptation](AUTH.md#evidence-and-limits), Bloodstro’s
[random bytes and Base64url helpers](../../bloodstro/rt/src/secure.blood), and
[Blood 0.0.19 HTTP](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/http).
It adds no OAuth SDK or client script.

**Limits.** The offline exchange exercises the HTTP protocol and database logic.
No live GitHub OAuth App, browser consent UI or GitHub TLS connection was tested.
The local server uses plaintext HTTP on loopback. Keep other local services
trusted because cookies are shared across ports. Keep callback URLs, request
bodies and authorization headers out of any proxy or debug logs. The example
has no background grant revocation or token refresh.
