# Integrations

Bloodstro has no integration marketplace and no provider SDKs. Three things exist today: build-time loaders that
read remote content into collections, a database layer for server output, and server-side sessions. This page
states what each one does, what is tested and what is not, so a project knows where the framework stops.

Every snippet here is a listing: `docs/check.sh` does not execute it. The runnable versions are the files of
`bloodstro-demo` named in each section, which the demo builds on every run.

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

Two calling conventions:

- `bloodstro.loaders.<fn>` needs `http.Client`. Provide `http.Client.Host` at the program root, or
  `http.Client.Stub` in tests.
- `bloodstro.loaders.net.<fn>` provides the client itself (TLS, system DNS) and needs
  `std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots, std.sys.Clock, std.sys.Random`, so a page's
  frontmatter can call it with the effects of its own row.
- The `parse_*` functions read one response body with no request at all, so a fixture, a cached response or a file
  in the repository feeds the same collection as a live call.

Failures are `bloodstro.loaders.LoaderError { url, status, message }`; `e.format()` renders one line for a page.
The three CMS loaders send `Authorization: Bearer <token>` (Contentful, Strapi) or
`Authorization: users API-Key <token>` (Payload) when the token is not empty; an empty token reads a public
collection.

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

### What is tested, and what is not

- `bloodstro/loaders/src/loaders_tests.blood` has 11 tests, all against `http.Client.Stub`: paging for Contentful
  (`skip` to `total`), Strapi (`pagination[page]` to `meta.pagination.pageCount`), Payload (`page` to
  `totalPages`), Airtable (`offset`), Notion (`next_cursor`) and PocketBase (`totalPages`); the Strapi v4 and v5
  shapes; the id fallbacks; HTTP errors and missing ids; and the `parse_*` functions.
- No test talks to a live Contentful space, Strapi server, Payload instance, Notion, Airtable, PocketBase or
  GitHub. Tokens, rate limits, real TLS to those hosts and their undocumented response quirks are unverified.
- `into_store(mut ctx, entries)` (a persisted store instead of a per-build read) is documented in
  `bloodstro/loaders/README.md` and is not covered by those 11 tests.
- Build-time fetches allow `http://` and private addresses, as Astro's loaders do. The on-demand image endpoint
  keeps `image.domains` / `image.remotePatterns` in front of every hop, refuses non-2xx answers and bodies over
  `max_bytes`.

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
same data. The demo config sets `session: { enabled: true, driver: "file" }`; `driver: "redis"` makes the
generator add `bloodstro.db.rsession` and the `redis` package, which this repository does not run against a live
Redis.

## Sign-in: what exists and what does not

- What exists: a middleware gate. `bloodstro-demo/src/middleware.blood` reads `ctx.cookie("bs_user")` and answers
  401 for `/admin` without it. That is a demonstration of middleware, not authentication: the cookie is not
  signed, not checked against anything and can be set by hand.
- What does not exist: user accounts, registration, password verification, password reset, email, OAuth or OIDC,
  and CSRF tokens on forms (the guestbook form has none).
- Password hashing: the Blood standard library has Argon2id (`std/crypto/argon2.blood`, RFC 9106) and it is used
  nowhere in this repository. The crypto module is unaudited pre-alpha, so a project that needs accounts should
  have its hashing path reviewed before it ships.
