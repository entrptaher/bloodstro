# bloodstro.loaders

Optional remote content loaders for Bloodstro collections, the counterparts of the Astro ecosystem loaders:

| function | Astro package | entry id | data |
|---|---|---|---|
| `json_api(JsonApi { url, items, id, headers })` | generic API loaders | `id` field (string or number) | the item |
| `feed(url)` / `parse_feed(text, url)` | `@ascorbic/feed-loader` (RSS 2.0 and Atom via `pkg/xml`) | guid / atom id, else link | `{title, link, description, published, guid}` |
| `github_releases(owner, repo, token, api)` | `astro-loader-github-releases` | `tag_name` | the release |
| `notion_database(db, token, api)` | `astro-loader-notion` (follows `next_cursor`) | page id | the page |
| `airtable(base, table, token, api)` | `astro-airtable-loader` (follows `offset`) | record id | `fields` |
| `pocketbase(url, collection, token)` | `astro-loader-pocketbase` (pages to `totalPages`) | record id | the record |
| `contentful(space, environment, content_type, token, api)` / `parse_contentful(text, url)` | Contentful Delivery API (pages with `skip` to `total`) | `sys.id` | `fields` |
| `strapi(url, collection, token)` / `parse_strapi(text, url)` | Strapi v4 and v5 REST (pages with `pagination[page]` to `meta.pagination.pageCount`) | `documentId`, else `id` | `attributes` (v4) or the entry itself (v5) |
| `payload(url, collection, token)` / `parse_payload(text, url)` | Payload REST (pages with `page` to `totalPages`) | `id` | the document |

Network functions use `http.Client`. Provide `http.Client.Host` at the program root or
`http.Client.Stub` in tests. Each returns `Vec<bloodstro.content.RawEntry>` or fails with
`LoaderError { url, status, message }`. The `parse_*` variants read one body offline.

Contentful and Strapi send `Authorization: Bearer <token>`, Payload sends
`Authorization: users API-Key <token>`. An empty token omits the header. Standard Contentful
Delivery API requests need a token. Custom Strapi-compatible routes with `?page=N` and a
server-selected page size can use `strapi_flat(url, collection, token)`.

## Refresh a collection

For one build, use `bloodstro.content.collection_from<T>(entries)?`. For a persistent
collection, pass the **complete** result to `bloodstro.loaders.sync<T>(name, dir, entries)?`.
It validates the schema and duplicate ids, calls `into_store`, publishes by rename and returns
a `bloodstro.content.LoadReport`. Validation and persistence errors are `ContentError`.
An unchanged nonempty snapshot skips the write. Missing ids are deleted, so an empty result
clears the collection. Use one writer per collection in a trusted, private directory.

To manage the store yourself, `into_store(mut ctx, entries)` updates a
`bloodstro.content.LoaderContext` in memory and returns the number inserted or changed.
Call `ctx.finish()?` to save it. Read with `LoaderContext.open(name, dir)` and
`bloodstro.content.store_entries<T>(ctx.store)?`.

The [native worker and server](../../examples/cms-sync/README.md) demonstrate one-shot and
automatic refreshes. See [live checks and limits](../../docs/guides/integrations.md#verification-and-limits)
for supported pagination, provider tests and anonymous API results.

## Fonts (`fonts.blood`)

`google(family, weights, styles, subsets, dir, api)` and `fontsource(id, weights, styles, subsets, dir, cdn)` fetch
the provider's stylesheet with a current Chrome User-Agent, download every `@font-face` file into `dir` and return
`Vec<bloodstro.extras.fonts.FontVariant>` for `render_family`. `parse_faces(css)` reads a stylesheet without
downloading anything and `download_faces(faces, dir, subsets)` does the download. Failures are
`ProviderError { url, message }`.

## Remote images (`images.blood`)

`fetch_remote(url, cfg, max_bytes)`, `remote_source(url, cfg)` (bytes, width, height, format),
`infer_remote_size(url, cfg)` (Astro's `inferSize`) and `respond_with_fetch(query, cfg)` for the image endpoint with
a remote `href`. Every hop of a redirect is checked against `image.domains` / `image.remotePatterns`, non-2xx
answers and bodies over `max_bytes` are refused, and failures are `RemoteError { url, status, message }`.

## Build-time wrappers (`net.blood`)

`bloodstro.loaders.net` holds the same functions with the HTTP client provided inside (`http.ClientFetch` over TLS,
system DNS), so a page's frontmatter can call them with the effects of its own row. Build-time fetches allow
`http://` and private addresses, as Astro's do; the on-demand image endpoint keeps its allowlist in front of every
fetch.

## Tests

`bash bloodstro/loaders/scripts/standalone.sh test loaders` runs them in a private workspace copy (loaders, content
and extras; the http grants are in the script).
