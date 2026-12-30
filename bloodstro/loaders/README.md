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

All of them `needs { http.Client }`: provide `http.Client.Host` at the program root (or `http.Client.Stub` in tests)
and return `Vec<bloodstro.content.RawEntry>`. Validate with `bloodstro.content.collection_from<T>(entries)?` or
write them into a persisted store with `into_store(mut ctx, entries)` (`bloodstro.content.LoaderContext`).
Failures are `LoaderError { url, status, message }`.

The three CMS loaders send `Authorization: Bearer <token>` (Contentful, Strapi) or
`Authorization: users API-Key <token>` (Payload) when `token` is not empty, and an empty token reads a public
collection. Each `parse_*` reads one response body without a request, so a fixture or a cached response can feed a
collection too. The tests cover both paths against an HTTP stub; no test talks to a live space or server.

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
