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

All of them `needs { http.Client }`: provide `http.Client.Host` at the program root (or `http.Client.Stub` in tests)
and return `Vec<bloodstro.content.RawEntry>`. Validate with `bloodstro.content.collection_from<T>(entries)?` or
write them into a persisted store with `into_store(mut ctx, entries)` (`bloodstro.content.LoaderContext`).
Failures are `LoaderError { url, status, message }`.

Tests: `scripts/standalone.sh test loaders` (private workspace with content; the http grants are in the script).
