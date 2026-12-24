# Endpoints

An endpoint is a `.blood` file in `src/pages` that returns any HTTP response: JSON, XML, text, images.
The file name includes the output extension: `src/pages/api/posts.json.blood` serves `/api/posts.json`.

The file is a Blood module with a `namespace` line and one public function per HTTP method:
`get`, `post`, `put`, `patch`, `delete`, `options`, or `all` (any method). Each takes the request
context and returns an `http.Response`, Astro's `export const GET: APIRoute`.

```blood file=src/pages/api/posts.json.blood group=static
namespace site.api.posts

@derive(std.Json)
pub struct Post { slug: str, title: str }

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let posts: Vec<Post> = [Post { slug: "a", title: "First" }, Post { slug: "b", title: "Second" }]
    http.Response.json(200, posts)
}
```

```expect
FILE dist/api/posts.json
contains: [{"slug":"a","title":"First"},{"slug":"b","title":"Second"}]
```

In static output, `get` runs once at build time and its body is written to `dist/api/posts.json`.

## Responses

From `pkg/http`: `http.Response.text(status, s)`, `.json(status, value)` (any `@derive(std.Json)` value),
`.bytes(status, v)`, `.empty(status)`, `.no_content()`, chained with `.with_content_type("application/xml")`,
`.with_header(name, value)` and `.with_added_header(name, value)` (for repeated headers such as `Set-Cookie`).

## On-demand endpoints

With `output: .Server` (see [Rendering](rendering.md)), endpoints run per request. Read the request through
`ctx`: `ctx.method`, `ctx.query_param`, `ctx.header`, `ctx.cookie`, `ctx.body_text()`, `ctx.body_json<T>()`,
`ctx.param` for `[param]` file names.

```blood file=bloodstro.config.blood group=server
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
```

```blood file=src/pages/api/echo.blood group=server
namespace site.api.echo

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let name = ctx.query_param("name") ?? "world"
    http.Response.text(200, "hello $name").with_header("X-Echo", "1")
}

pub fn post(ctx: bloodstro.rt.Ctx) -> http.Response {
    http.Response.text(201, "created")
}
```

```blood file=src/pages/api/items/[id].json.blood group=server
namespace site.api.item

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let id = ctx.param("id")
    if id == "0" { return http.Response.text(404, "no such item") }
    http.Response.text(200, "{\"id\":\"$id\"}").with_content_type("application/json")
}
```

```expect
GET /api/echo?name=docs
status: 200
header: X-Echo: 1
contains: hello docs

POST /api/echo
status: 201

GET /api/items/7.json
contains: {"id":"7"}

GET /api/items/0.json
status: 404

DELETE /api/echo
status: 405
```

Methods the file does not define answer `405 Method Not Allowed`.

## `prerender` for endpoints

Endpoints follow the output mode: prerendered in static output, on demand in server output. Override
per file with a constant (pages use `export prerender` instead):

```blood file=bloodstro.config.blood group=prerender
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
```

```blood file=src/pages/index.json.blood group=prerender
namespace site.index_json

/// Built to dist/client/index.json even though the site is in server output.
pub const prerender: bool = true

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let v: Vec<str> = ["a", "b"]
    http.Response.json(200, v)
}
```

```expect
FILE dist/client/index.json
contains: ["a","b"]

EXISTS dist/server
```

`pub const prerender: bool = false` does the opposite in static output: the endpoint is left out of
`dist/` and needs the server. A typical prerendered endpoint is a JSON index that changes only when the
site is rebuilt.
