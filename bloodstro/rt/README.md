# bloodstro.rt

Runtime used by generated code and by the site binary (`--prerender`, `--dev`, `--static`, `--port`, `--client`).
Package `bloodstro.rt`, namespace `bloodstro.rt`; its only dependency is `http`.

- `Ctx`: `param`, `query_param`, `header`, `cookie`, `body_text`, `body_json<T>`, `set_status`, `add_header`, `redirect`, `set_local`/`local`, `url`, `absolute_url`, `path`.
- `Config` (`bloodstro.config.blood`, `pub fn config()`): `site`, `base`, `output` (`.Static|.Server`), `trailing_slash`, `redirects`, `port`, `host`.
- Dynamic routes: `pub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath>` in the page frontmatter; `StaticPath.of("slug","x").with("lang","en")`.
- Pagination: `paginate(total, size, current, base_url) -> Page {current,last,start,end,prev_url,next_url}`, `paginate_paths_from(total, size, first)` for a `[page]` route (pair with an index page for page 1).
- Endpoints: `src/pages/**/name.ext.blood`; middleware: `src/middleware.blood`.
- Static serving: ETag/304, HEAD, `Cache-Control: immutable` on `/_bs/*`, `.br`/`.gz` negotiation, `application/wasm`.
- Dev: `/_bs/dev` SSE stream carries the build id; the page reloads when it changes.

## Validate production secrets

Server startup reports missing or invalid secret fields. If a route reads one with
`ctx.env_str`, `ctx.env_int`, `ctx.env_bool` or `ctx.env_num`, the runtime returns HTTP 500
when finalizing the response. Routes that do not access the field still work. Responses
are buffered while a configured secret is invalid, so a failed read cannot leave a partial
success response. The handler still runs to completion. Check the returned option before
performing work that requires the secret. Raw `ctx.get_secret` reads bypass validation.

## Stream a text endpoint

A dynamic GET can send the first part of a text response while the handler prepares the rest.
For example, in `src/pages/data.csv.blood` you can send column names before reading a report.

```blood
namespace site.api.csv
pub const prerender: bool = false

pub fn get(mut ctx: bloodstro.rt.Ctx) -> http.Response needs { bloodstro.rt.Stream } {
    ctx.set_status(202)
    ctx.add_header("X-Source", "stock")
    let stream = ctx.stream_text("text/csv", "sku,price\n")
    // Publish rows as they become available.
    if !stream.write("pen,3\n") { return stream.finish("") }
    stream.finish("mug,14\n")
}
```

Set headers, cookies and status before calling `stream_text` with a nonempty prefix.
Call `write` for intermediate text and `finish` for the final part. A write returns false
after the runtime detects that the reader disconnected. The server may combine adjacent writes.
Writes queue until the reactor can send them, so use this API for finite reports and responses.
A response ready within 10 ms is sent whole. The same code returns a complete body for
prerendering, middleware, HEAD and sites with `stream: false`.

## Generated code

`bloodstro build` writes the site packages under `<project>/.bloodstro/gen`; what they call in this package is
emitted by `cli/src/gen.blood` (see [../CONTRACT.md](../CONTRACT.md) for the contract). The site binary is built
from that tree and links this package; `--prerender` renders every static page, otherwise it serves on-demand
routes and the prerendered files.

## Shared helpers

`rt/src/x_*.blood` are copies of the dependency-free helpers in `extras/src` (`util`, `cookies`, `i18n`, `env`,
`security`) with the namespace rewritten, because rt cannot depend on extras. Edit them in `extras/src` and run
`bash bloodstro/rt/scripts/sync-extras.sh`; do not edit the copies.

## Testing

```text
bash bloodstro/cli/scripts/test.sh                # builds the CLI, runs `blood test` (rt, islands, content, cli), then the e2e suite
bash bloodstro/rt/scripts/check-extras-sync.sh    # fails when rt/src/x_*.blood drift from extras/src
```
