# Redirects

## Configured redirects

List redirects in `bloodstro.config.blood`. `from` and `to` use route syntax; parameters in `from` are
substituted into `to`. Status defaults to 301.

```blood file=bloodstro.config.blood group=cfg
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://example.com"
        output: .Server
        redirects: [
            bloodstro.rt.Redirect { from: "/old", to: "/about", status: 302 },
            bloodstro.rt.Redirect { from: "/posts/[slug]", to: "/blog/[slug]" },
            bloodstro.rt.Redirect { from: "/docs/[...rest]", to: "/guide/[rest]" },
        ]
    }
}
```

```bstro file=src/pages/about.bstro group=cfg
---
---
<p>about</p>
```

```expect
GET /old
status: 302
header: Location: /about

GET /posts/hello
status: 301
header: Location: /blog/hello

GET /docs/a/b
status: 301
header: Location: /guide/a/b
```

A rest parameter (`[...rest]`) in a redirect is allowed (Astro rejects it).

### Static output

A static host cannot send a 301, so `bloodstro build` writes an HTML page at the old URL with
`<meta http-equiv="refresh">` and a canonical link, as Astro does. For a dynamic `from`, the paths come
from `get_static_paths` of the target route:

```blood file=bloodstro.config.blood group=static
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        redirects: [bloodstro.rt.Redirect { from: "/posts/[slug]", to: "/blog/[slug]" }]
    }
}
```

```bstro file=src/pages/blog/[slug].bstro group=static
---
pub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> {
    let v: Vec<bloodstro.rt.StaticPath> = [bloodstro.rt.StaticPath.of("slug", "hello")]
    v
}
---
<p>post {ctx.param("slug")}</p>
```

```expect
FILE dist/posts/hello/index.html
contains: http-equiv="refresh"
contains: /blog/hello
```

## Redirects from a page

`ctx.redirect(location, status)` in the frontmatter of an on-demand page turns the response into a
redirect (`return Astro.redirect(...)`):

```bstro file=src/pages/go.bstro group=page
---
export prerender = false
let to = ctx.query_param("to") ?? "/"
ctx.redirect(to, 302)
---
<p>redirecting</p>
```

```blood file=bloodstro.config.blood group=page
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
```

```expect
GET /go?to=/about
status: 302
header: Location: /about
```

`ctx.rewrite` (serve another route under the same URL) does not exist.
