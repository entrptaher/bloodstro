# Reading room

A native Blood worker fetches one remote collection and publishes a local snapshot.
A separate Bloodstro server reads the snapshot on each request. Reload the page
after a successful poll to see edits and removals. The site needs no CMS credentials,
client script or rebuild.

## Run

Build [Bloodstro from source](../../README.md#build-from-source) with Blood 0.0.19.
From this directory, build the worker and server, then try the public JSON API.

```sh
umask 077
./build.sh
bloodstro build
CMS_URL=https://jsonplaceholder.typicode.com/posts ./out/refresh
./dist/server --host 127.0.0.1 --in-process
```

Open [the reading room](http://127.0.0.1:4412/). From another terminal in this
directory, run the worker with a polling interval. The following command switches
the same collection to the public Payload blog. It fetches immediately and waits
15 minutes between attempts. Stop with Ctrl+C.

```sh
CMS_PROVIDER=payload CMS_URL=https://payloadcms.com CMS_INTERVAL=900 ./out/refresh
```

For a scheduled job, omit `CMS_INTERVAL` or set it to `0`. One run exits with
`0` on success, `1` on fetch or sync failure and `2` for invalid configuration.
Polling accepts 1 through 86400 seconds and retries on the next interval.
Choose an interval appropriate for the provider. Each poll fetches the whole
collection, including unchanged entries.

## Select a source

All sources must provide a string `title` in the data returned by the loader.
Edit [the shared schema](src/lib/posts.blood) and [the page](src/pages/index.bstro)
together for other fields, then rebuild both binaries. For CMS roots omit the
trailing slash and `/api`. `CMS_COLLECTION` defaults to `posts`.

| `CMS_PROVIDER` | `CMS_URL` | Other settings |
|---|---|---|
| `json` (default) | Full URL for one JSON response | `CMS_ITEMS` selects the array (default root), `CMS_ID` the id (default `id`). Both accept dot paths. |
| `feed` | Full RSS 2.0 or Atom URL | Uses the items currently in the feed. |
| `strapi` | Strapi v4 or v5 root | Set `CMS_COLLECTION` to the plural API id. Uses `pagination[page]`. |
| `strapi-flat` | Root of a custom Strapi-compatible API | Same response, with `?page=N` and server-selected page size. |
| `payload` | Payload root | Use the collection slug. Requests depth 1. |
| `contentful` | Defaults to `https://cdn.contentful.com` | Set `CMS_SPACE` and the content type in `CMS_COLLECTION`. `CMS_ENVIRONMENT` defaults to `master`. |
| `pocketbase` | PocketBase root | Use the collection name or id. |

For a private collection, supply `CMS_TOKEN` to the worker through its environment.
Use a read-only token and a trusted HTTPS endpoint. Contentful and Strapi send
a bearer token, Payload uses `users API-Key`, and PocketBase sends the value
as the Authorization header. JSON and feed mode accept public URLs only.
The worker permits loopback and private addresses for self-hosted services.
Keep configuration under operator control and credentials out of URLs.

```sh
# Public Strapi-compatible demo with custom pagination
CMS_PROVIDER=strapi-flat CMS_URL=https://strapi-store-server.onrender.com CMS_COLLECTION=products ./out/refresh

# Set CMS_TOKEN in the worker environment for your own space first
CMS_PROVIDER=contentful CMS_SPACE=myspace CMS_COLLECTION=article ./out/refresh
```

## Persistence and failure handling

Run both processes from the same directory. Keep `.cms/` private and persistent,
outside the web root. The snapshot contains full normalized entry data, even
fields omitted from the page. Use one writer per store. Changing the source
replaces the collection, and a valid empty result clears it.

The worker reports updated, unchanged, removed and total counts. It validates
ids and titles before publishing `.cms/posts.json` by rename. HTTP failures,
detected pagination errors, duplicates, schema failures and failed writes leave
the last published file in place. A missing or unreadable snapshot appears as
an empty list. This example targets modest collections that fit in memory.

## Checks

After both builds, run `./test.sh` for a loopback test with two native servers
and a polling worker. It uses Bash, curl and standard shell utilities. Set
`CMS_TEST_PORT` to change the first of two consecutive ports (default 45701).
The test changes the source while the reader stays up, checks failed validation,
recovery, HTML escaping, deletion and a one-shot restart.

Run `./test.sh --live` separately to read JSONPlaceholder, BBC RSS, GitHub Atom, the
Strapi-compatible demo and Payload. Both modes use temporary stores and clear
CMS credentials. Public services can change or rate-limit requests. See the
[verification notes](../../docs/guides/integrations.md#verification-and-limits)
for the difference between public and stub coverage.
