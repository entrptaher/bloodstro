# Middleware

`src/middleware.blood` intercepts every request before and after the page or endpoint runs: Astro's
`onRequest(context, next)` split into two functions. Both are optional.

| Function | Runs | Can |
|---|---|---|
| `pub fn before(mut ctx: bloodstro.rt.Ctx) -> Option<http.Response>` | before routing to the page | set locals, add headers, return `.Some(response)` to answer early |
| `pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response)` | after the page rendered | add headers with `ctx.add_header` |

```blood file=src/middleware.blood group=mw
namespace site.middleware

pub fn before(mut ctx: bloodstro.rt.Ctx) -> Option<http.Response> {
    ctx.set_local("user", ctx.cookie("user") ?? "guest")
    if ctx.path.starts_with("/admin") && ctx.cookie("user") is .None {
        return .Some(http.Response.text(403, "forbidden"))
    }
    if ctx.path == "/login-old" {
        return .Some(http.Response.empty(302).with_header("Location", "/login"))
    }
    .None
}

pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {
    ctx.add_header("X-Powered-By", "bloodstro")
    ctx.add_header("X-Request-Id", "r${ctx.request_id}")
}
```

Pages read what `before` stored with `ctx.local(name)` (Astro's `Astro.locals`; values are strings):

```bstro file=src/pages/me.bstro group=mw
---
import Layout from "../layouts/Base.bstro"
---
<Layout title="Me"><p>Signed in as {ctx.local("user")}</p></Layout>
```

```bstro file=src/pages/admin/index.bstro group=mw
---
---
<p>secret</p>
```

```blood file=bloodstro.config.blood group=mw
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
```

```expect
GET /me
status: 200
header: X-Powered-By: bloodstro
header: X-Request-Id: r
contains: Signed in as guest

GET /admin
status: 403
contains: forbidden

GET /login-old
status: 302
header: Location: /login
```

Middleware also runs while pages are prerendered, so `ctx.local` values set in `before` are visible in
static pages:

```blood file=src/middleware.blood group=mwstatic
namespace site.middleware

pub fn before(mut ctx: bloodstro.rt.Ctx) -> Option<http.Response> {
    ctx.set_local("built_by", "middleware")
    .None
}
```

```bstro file=src/pages/who.bstro group=mwstatic
---
---
<p>set by {ctx.local("built_by")}</p>
```

```expect
FILE dist/who/index.html
contains: <p>set by middleware</p>
```

Headers, however, exist only on live responses: a static host never sends them. Configure
headers for static output in your web server ([Deployment](deployment.md)).

## Differences from Astro

- `on_request(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response`
  gives Astro's `next()` shape: call `next(mut ctx)` to run the rest of the chain and page. With `before` /
  `after`, the page runs between them, and `bloodstro.rt.with_body(res, text)` (with
  `bloodstro.rt.response_text(res)` to read the old body) replaces a response body in `after`.
- `bloodstro.rt.sequence2` through `sequence5` compose handlers (`return bloodstro.rt.sequence3(mut ctx, next, a, b, c)`
  in `on_request`).
- `locals` support strings (`set_local` / `local`) and JSON values (`set_local_json` / `local_json`), rather
  than a typed `App.Locals` interface.
- Redirect from middleware by returning a response with a `Location` header, as `/login-old` does above.
