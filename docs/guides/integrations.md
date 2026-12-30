# Integrations

Bloodstro includes build-time content loaders, database support and server sessions. The
[Stillroom storefront](../../examples/storefront/README.md) uses Blood for password accounts
and calls the optional Blood Shop HTTP API for products, baskets and hosted test checkout.

[Reading room](../../examples/cms-sync/README.md) runs live content updates with a native Blood
worker. [Field Notes](../../bloodstro-demo/README.md) includes offline CMS and database examples.

## Remote content at build time

`bloodstro.loaders` reads a source and returns `Vec<bloodstro.content.RawEntry>`.
`bloodstro.content.collection_from<T>(entries)?` then validates the entries against a `@derive(std.Json)` struct,
exactly as a Markdown collection is validated. The full function list is in `bloodstro/loaders/README.md`.

| function | source | entry id | data |
|---|---|---|---|
| `json_api(JsonApi { url, items, id, headers })` | any JSON API | the `id` field | the item |
| `feed(url)` / `parse_feed(text, url)` | RSS 2.0 and Atom | guid or atom id, else link | `{title, link, description, published, guid}` |
| `github_releases(owner, repo, token, api)` | GitHub releases | `tag_name` | the release |
| `notion_database(database, token, api)` | Notion database | page id | the page |
| `airtable(base, table, token, api)` | Airtable table | record id | `fields` |
| `pocketbase(url, collection, token)` | PocketBase collection | record id | the record |
| `contentful(space, environment, content_type, token, api)` / `parse_contentful(text, url)` | Contentful Delivery API | `sys.id` | `fields` |
| `strapi(url, collection, token)` / `parse_strapi(text, url)` | Strapi v4 and v5 REST | `documentId`, else `id` | `attributes` (v4) or the entry itself (v5) |
| `payload(url, collection, token)` / `parse_payload(text, url)` | Payload REST | `id` | the document |

Choose how to supply the HTTP client.

- `bloodstro.loaders.<fn>` needs `http.Client`. Provide `http.Client.Host` at the program root, or
  `http.Client.Stub` in tests.
- `bloodstro.loaders.net.<fn>` provides the client itself (TLS, system DNS) and needs
  `std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots, std.sys.Clock, std.sys.Random`, so a page's
  frontmatter can call it with the effects of its own row.
- The `parse_*` functions read one response body with no request at all, so a fixture, a cached response or a file
  in the repository feeds the same collection as a live call.

Failures are `bloodstro.loaders.LoaderError { url, status, message }`; `e.format()` renders one line for a page.
The three CMS loaders send `Authorization: Bearer <token>` (Contentful, Strapi) or
`Authorization: users API-Key <token>` (Payload) when a token is supplied. An empty token omits the header.
Contentful's Delivery API normally requires a token.

### Automatic updates without a rebuild

Follow the [Reading room setup](../../examples/cms-sync/README.md#run) to build the
native worker and server from a source checkout. Start with one public JSON read, then
switch the worker to Payload with `CMS_INTERVAL=900` for a refresh every 15 minutes.
The [loopback test](../../examples/cms-sync/README.md#checks) exercises updates and
failed imports without contacting a remote service.

Reload [the page](http://127.0.0.1:4412/) after a poll. The [worker](../../examples/cms-sync/worker/main.blood)
fetches all pages, then calls `bloodstro.loaders.sync<Post>("posts", ".cms", entries)?`.
The [reader](../../examples/cms-sync/src/lib/posts.blood) opens the store on every request.
The page disables route and HTTP caching. Static pages still require a rebuild.

`sync<T>` checks unique ids and the schema before applying the full collection. It writes
a temporary store in the same directory, then renames it over the old file. The report
counts inserts and edits together as `updated`, plus `unchanged`, `removed` and `total`.
A valid empty response clears the store. A fetch, validation or write failure keeps
the previous snapshot. Use a single writer and a private persistent directory outside
`public/` and `dist/`. The snapshot includes every normalized field. Pass credentials
only to the worker. Use trusted endpoint configuration, since the client allows HTTP
and private addresses for self-hosted services.

### Reading response bodies from files: the demo's Dispatch section

`bloodstro-demo/src/pages/dispatch/` lists ten stories from four response bodies in
`bloodstro-demo/src/data/cms/` (Contentful, Strapi v5, Strapi v4 and Payload shapes), read with
`bloodstro.loaders.parse_contentful`, `parse_strapi` and `parse_payload` in `bloodstro-demo/src/lib/cms.blood`.
Both pages set `export prerender = true`, so the stories are read once at build time in static and in server
output.

```text
// one `try` binds one error type: read_text fails with IoError/Malformed, the loader with LoaderError,
// so the read happens first and the parse gets its own `try` that converts the error
let text = std.sys.Fs.read_text(path)?
let raw = try { bloodstro.loaders.parse_strapi(text, path)? } catch { e => fail loader_error(path, e) }
let entries: Vec<bloodstro.content.Entry<Fields>> = bloodstro.content.collection_from<Fields>(raw)?
```

### What the generator does when a file mentions `bloodstro.loaders`

Any `.bstro`, `.md`, `.mdx` or `.blood` file of the site that contains the text `bloodstro.loaders` (and a config
with `fn image(` or `fn image_endpoint(`) switches the loaders package on: `_fw/loaders` joins the generated
workspace, `bloodstro.extras` is pulled in as well, and the generated rows gain the network effects
(`extend_net` in `bloodstro/cli/src/gen.blood`).

The widening only rewrites rows that match the generator's own row shapes. A function that declares its own
`needs` row is left alone, so a `.blood` endpoint or a library function that calls `bloodstro.loaders.net` has to
list `std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots` (plus `std.sys.Clock, std.sys.Random`) by hand.
`bloodstro-demo/src/lib/sitemap.blood`, `bloodstro-demo/ondemand/src/lib/sitemap.blood` and
`bloodstro-demo/src/pages/sitemap-0.xml.blood` do that.

### Verification and limits

The [offline tests](../../bloodstro/loaders/src/loaders_tests.blood) exercise request and response
shapes with `http.Client.Stub`. [Store tests](../../bloodstro/loaders/src/sync_tests.blood) use
temporary directories. The example's [loopback test](../../examples/cms-sync/test.sh) runs two
native servers and a poller, then changes the source while the reader stays up.
Use `./test.sh --live` in the built example for optional anonymous HTTPS checks.
The following observations are from public reads with Blood 0.0.19. Counts can change.

| Provider | Live result | Offline coverage and limits |
|---|---|---|
| Payload | [Public posts](https://payloadcms.com/api/posts?limit=100&page=1&depth=1) returned 131 documents over two pages. | Stubs cover the API-key header and a failure on page two. No authenticated live read. |
| Strapi | A [compatible store demo](https://strapi-store-server.onrender.com/api/products?page=1) returned 21 v4-shaped products over three pages with `strapi_flat`. | This custom API uses `?page=N`. Standard `strapi` bracket pagination, v5 `documentId` and bearer auth have stub coverage only. |
| Contentful | An anonymous Delivery API request returned 401 and the previous store stayed available. | Bearer auth, `fields`, `sys.id` and `skip` paging have stub coverage. No live space was read successfully. |
| JSON and feeds | [JSONPlaceholder](https://jsonplaceholder.typicode.com/posts) returned 100 posts. [BBC World RSS](https://feeds.bbci.co.uk/news/world/rss.xml) returned 32 items and the [uv Atom feed](https://github.com/astral-sh/uv/releases.atom) returned 10 entries. | Generic JSON reads one response. Feeds keep only the current items. |
| GitHub releases | A separate native `github_releases` call for [octokit/rest.js](https://api.github.com/repos/octokit/rest.js/releases?per_page=100) returned 100 releases. | The loader requests only the first page. The example's feed mode uses Atom. |
| PocketBase, Airtable and Notion | No live read. | Stubs cover PocketBase pages, Airtable offsets and a single Notion database query. The worker supports PocketBase. |

Live CMS loaders require pagination totals (`total`, `meta.pagination.pageCount` or `totalPages`).
Use `parse_*` for individual response bodies without pagination metadata. Paginated loaders
fail if more than 1,000 pages are required. Separate HTTP requests cannot guarantee a
consistent view if records change mid-fetch. Rate limits and provider-specific access rules
depend on the deployment.

## Database (server output)

`db/config.blood` declares the schema with `bloodstro.db.define_db` and `bloodstro.db.define_table`, the shape of
Astro DB. A page opens the database and runs its queries inside one `provide`:

```text
let rows: Vec<site.lib.guestbook.Entry> = bloodstro.db.page(try {
    provide { sql.sqlite.Open(bloodstro.db.db_file(), .{}) } {
        if store { site.lib.guestbook.sign(author, message)? }
        site.lib.guestbook.latest()?
    }
})?
```

`bloodstro-demo/ondemand/pages/guestbook.bstro` is the worked example: a form that validates its fields, inserts
one row with bound parameters (`bloodstro.db.insert("Entry").set(...).exec()?`), answers 303 so a reload does not
post twice, and lists the newest entries. It exists in server output only; a static build does not take
`ondemand/`.

## Sessions

`ctx.session.get`, `.set`, `.destroy` and `.regenerate` work on a server-side store; the cookie carries a signed
id and no data. `bloodstro-demo/ondemand/pages/session.bstro` is a visit counter that also shows a new id for the
same data. The demo uses the file driver. SQL and Redis drivers are also implemented. The
[SQL](../../bloodstro/conformance/areas/db_session.py) and [Redis](../../bloodstro/conformance/areas/db_redis.py)
suites check restart persistence and logout. A session store by itself cannot verify a password.

## Accounts and a storefront

Run [Stillroom](../../examples/storefront/README.md) to register, sign in, see active sessions,
change a password and sign out. Its [account handlers](../../examples/storefront/src/lib/auth.blood)
use Blood's Argon2id and the framework's SQLite connection. The server checks session expiry
before accessing a basket. Personalized pages disable route caching and send
`Cache-Control: private, no-store`.

The [Blood Shop adapter](../../examples/storefront/src/lib/shop.blood) uses Blood's HTTP client.
The [Blood tests](../../examples/storefront/tests/check/store_tests.blood) launch the compiled
server, exercise account flows across restarts and optionally open a hosted test checkout.
Use disposable data on loopback. Blood 0.0.19's [cryptography is unaudited](https://github.com/anomalyco/blood/blob/v0.0.19/std/crypto/README.md).
[Account setup](../../examples/storefront/AUTH.md) covers the optional local mailbox,
verification codes, password resets and authenticator sign-in with one-use recovery codes.
The private mailbox simulates delivery and cannot prove ownership of an internet address.
The optional [Blood mail worker](../../examples/mail-delivery/README.md) reads that mailbox,
checks the current code against SQLite and submits it to Resend for approved recipients.
It runs once per invocation and defaults to off. The offline checks use a stub provider.

Members can [link GitHub](../../examples/storefront/GITHUB.md) by confirming their local
password. GitHub sign-in checks the linked numeric ID and still requires the member’s
second factor when MFA is enabled. Matching email addresses never link accounts.
Passkey sign-in is unavailable.

[Order verification](../../examples/storefront/ORDERS.md)
covers the hosted test provider, private receipts and payment status.

Field Notes keeps a separate [middleware exercise](../../bloodstro-demo/src/middleware.blood).
Its `/admin` page reads an unsigned `bs_user` cookie to match the Astro twin. Anyone can
supply that cookie. Never rely on it for account access.
