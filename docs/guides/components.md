# Components (`.bstro`)

A `.bstro` file is Bloodstro's `.astro`: a frontmatter block of Blood code between `---` fences, then
an HTML template. The compiler turns each file into one Blood function that writes HTML into a buffer.
Components render on the server only; for browser interactivity see [Islands](islands.md).

```bstro file=src/components/Greeting.bstro group=basic
---
struct Props { name: str, excited: bool = false }
let { name, excited } = props
let mark = if excited { "!" } else { "." }
---
<p class="greeting">Hello, {name}{mark}</p>
```

```bstro file=src/pages/greet.bstro group=basic
---
import Layout from "../layouts/Base.bstro"
import Greeting from "../components/Greeting.bstro"
---
<Layout title="Greet">
  <Greeting name="Ada" />
  <Greeting name="Grace" excited={true} />
</Layout>
```

```expect
FILE dist/greet/index.html
contains: <p class="greeting">Hello, Ada.</p>
contains: <p class="greeting">Hello, Grace!</p>
```

## The frontmatter

The code between the fences is Blood (read the [Blood language guide](https://github.com/anomalyco/blood)),
not JavaScript. It runs on every render: once per page at build time for prerendered pages, on every
request for on-demand pages. In scope:

| Name | What it is |
|---|---|
| `props` | the component's `Props` struct (`Astro.props`) |
| `ctx` | the request context `bloodstro.rt.Ctx` (`Astro` / `Astro.request` / `Astro.url`, see below) |
| `slots` | slot presence, `slots.has("name")` (`Astro.slots.has`) |

Frontmatter may contain:

- `import Name from "./path.bstro"` for components, and `import "./file.css"` for stylesheets.
  `.astro` in a path is read as `.bstro`.
- `struct Props { ... }` with optional field defaults (`= value`). A component without `Props` takes no props.
- `let` bindings, `let { a, b } = props` destructuring, loops, any Blood statement.
- `pub fn get_static_paths()` (pages only, see [Routing](routing.md)), `export prerender = true|false`
  (pages only, see [Rendering](rendering.md)), and helper `pub struct` / `@derive(std.Json)` types.

Blood is statically typed. Integer literals have no default type, so annotate numbers that are used
in expressions: `let n: u64 = 3` (an unannotated `let n = 3` followed by `{n + 1}` is a compile error).

### The `ctx` object

| `ctx.` | Astro equivalent |
|---|---|
| `param("slug")`, `has_param` | `Astro.params.slug` |
| `query_param("q") -> Option<str>` | `Astro.url.searchParams.get("q")` |
| `header("name") -> Option<str>` | `Astro.request.headers.get` |
| `cookie("name") -> Option<str>` | `Astro.cookies.get` |
| `body_text()`, `body_json<T>()` | `await Astro.request.text()` / `.json()` |
| `method`, `path`, `query` | `Astro.request.method`, `Astro.url.pathname`, `Astro.url.search` |
| `set_status(404)` | `Astro.response.status = 404` |
| `add_header("X-A", "b")` | `Astro.response.headers.set` |
| `redirect("/to", 302)` | `return Astro.redirect("/to", 302)` |
| `local("key")` (set by middleware with `set_local`) | `Astro.locals.key` |
| `set_cookie(name, value, bloodstro.rt.CookieOptions {})`, `delete_cookie(name)` | `Astro.cookies.set` / `.delete` |
| `let _ = ctx.rewrite("/target")` | `ctx.rewrite` (renders another route while keeping the URL) |
| `ctx.generator()`, `ctx.route_pattern`, `ctx.origin_pathname()` | `Astro.generator`, `Astro.routePattern` (field here), origin pathname |
| `url("/p")`, `absolute_url("/p")`, `site`, `base` | `Astro.site`, `import.meta.env.BASE_URL` |
| `dev`, `prerender` | `import.meta.env.DEV`, `Astro.isPrerendered` |

```bstro file=src/pages/search.bstro group=ctx
---
import Layout from "../layouts/Base.bstro"
export prerender = false
let q = ctx.query_param("q") ?? "nothing"
let ua = ctx.header("user-agent") ?? "unknown"
---
<Layout title="Search"><p>You searched for {q}</p><p>{ctx.method} {ctx.path}</p></Layout>
```

```blood file=bloodstro.config.blood group=ctx
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
```

```expect
GET /search?q=%3Cb%3E
contains: <p>You searched for &lt;b&gt;</p>
contains: <p>GET /search</p>
```

## Template expressions

`{expr}` inserts the value of a Blood expression, HTML-escaped (`& < > " '`). Strings, numbers and
booleans render as text. String interpolation is `"text $name ${expr}"`; Blood has no `+` for strings.

```bstro file=src/pages/expr.bstro group=expr
---
import Layout from "../layouts/Base.bstro"
let n: u64 = 3
let items: Vec<str> = ["a<b", "c&d"]
let user = "Ada"
let kind: u64 = 2
---
<Layout title="Expressions">
  <p>{n + 1} {n > 2} {"Hello $user, ${n * 2} items"}</p>
  <ul>{items.map { i => <li>{i}</li> }}</ul>
  {n > 2 && <p id="many">many</p>}
  {n > 5 && <p id="never">never</p>}
  {if n > 5 { <b>big</b> } else { <b>small</b> }}
  {match kind { 1 => <i>one</i>, 2 => <i>two</i>, _ => <i>other</i> }}
  <!-- comments are kept -->
  <p>&copy; entities pass through</p>
</Layout>
```

```expect
FILE dist/expr/index.html
contains: <p>4 true Hello Ada, 6 items</p>
contains: <li>a&lt;b</li><li>c&amp;d</li>
contains: <p id="many">many</p>
lacks: never
contains: <b>small</b>
contains: <i>two</i>
contains: <!-- comments are kept -->
contains: &copy;
```

Markup inside `{}` is accepted in these forms: `cond && <x/>`, `if c { <x/> } else { <y/> }`,
`match v { pat => <x/>, ... }`, `c ? <a/> : <b/>` (JavaScript ternary, including nested ternaries), and
`list.map { x => <li/> }` (also `list.map((x) => <li/>)` and `list.map(x => <li/>)`).

```bstro file=src/pages/ternary.bstro group=ternary
---
let show = true
---
{show ? <b>yes</b> : <b>no</b>}
```

```expect
FILE dist/ternary/index.html
contains: <b>yes</b>
lacks: <b>no</b>
```

## Attributes

| Syntax | Result |
|---|---|
| `href="/x"` | literal |
| `href={url}` | escaped value |
| `disabled={flag}` | boolean: written as `disabled` when true, omitted when false |
| `class:list={["card", extra, { active: flag }]}` | strings, and object keys whose value is true, joined (clsx rules) |
| `set:html={trusted}` | inner HTML, **not escaped** (the only unescaped path) |
| `set:text={value}` | inner text, escaped |
| `{...p}` | spread a list of `(name, value)` string pairs onto the element |
| `{id}` | attribute shorthand for `id={id}` |
| `style={{ color: c, fontSize: "1px" }}` | style object; property names become kebab-case |
| `is:raw` | write the inner text literally (braces not evaluated; `is:raw` itself omitted) |
| `<Fragment set:html={html} />` | raw HTML with no wrapper element |

```bstro file=src/pages/attrs.bstro group=attrs
---
import Layout from "../layouts/Base.bstro"
let flag = true
let off = false
let extra = "big"
let trusted = "<em>trusted</em>"
---
<Layout title="Attributes">
  <a href={"/tags/$extra"} class:list={["card", extra, { active: flag, hidden: off }]}>link</a>
  <input disabled={off} checked={flag}>
  <div set:html={trusted}></div>
  <p set:text="<not html>"></p>
  <Fragment set:html="<i>raw</i>" />
</Layout>
```

```expect
FILE dist/attrs/index.html
contains: <a href="/tags/big" class="card big active">link</a>
contains: <input checked>
contains: <div><em>trusted</em></div>
contains: <p>&lt;not html&gt;</p>
contains: <i>raw</i>
```

Spread attributes `{...p}`, attribute shorthand `{id}`, dynamic tag names (`let Tag = "h2"` then
`<Tag>...</Tag>`, sanitized as a tag name) and `style={{ ... }}` objects are all supported:

```bstro file=src/pages/spread.bstro group=spread
---
let p = [("id", "box"), ("data-k", "v")]
let id = "short"
let Tag = "h2"
---
<p {...p}>spread</p>
<p {id}>shorthand</p>
<Tag class="a">dyn</Tag>
<div is:raw>{not an expr}</div>
```

```expect
FILE dist/spread/index.html
contains: data-k="v"
contains: id="box"
contains: >spread</p>
contains: id="short"
contains: >shorthand</p>
contains: <h2 class="a">dyn</h2>
contains: <div>{not an expr}</div>
```

On a component, `{...p}` spreads a `Props` struct value, and named attributes after it override fields of
the spread. Writing named attributes *before* the spread on a component is a compile error:

```bstro file=src/components/SpreadCard.bstro group=spreadbad
---
struct Props { title: str = "" }
let { title } = props
---
<p>{title}</p>
```

```bstro file=src/pages/spreadbad.bstro group=spreadbad fails="attributes before"
---
import SpreadCard from "../components/SpreadCard.bstro"
let p = 1
---
<SpreadCard title="T" {...p} />
```

## Props

Declare `struct Props` and destructure it. A field with a default is optional at the call site; a field
without one is required, and leaving it out is a compile error. String props can be literal
(`title="x"`), any other type is passed as an expression (`count={3}`, `tags={["a", "b"]}`, `post={p}`).
A place expression such as `p.title` is cloned for you.

```bstro file=src/components/Tags.bstro group=props
---
struct Props { id: str, tags: Vec<str>, n: u64 = 0 }
let { id, tags, n } = props
---
<p class="tags" data-id={id}>{n}: {tags.map { t => <i>{t}</i> }}</p>
```

```bstro file=src/pages/props.bstro group=props
---
import Layout from "../layouts/Base.bstro"
import Tags from "../components/Tags.bstro"
pub struct Post { id: str, tags: Vec<str>, n: u64 }
let posts: Vec<Post> = [Post { id: "p1", tags: ["x", "y"], n: 1 }, Post { id: "p2", tags: ["z"], n: 2 }]
---
<Layout title="Props">
  {posts.map { p => <Tags id={p.id} tags={p.tags} n={p.n} /> }}
  <Tags id="lit" tags={["only"]} />
</Layout>
```

```expect
FILE dist/props/index.html
contains: data-id="p1"
contains: >1: <i>x</i><i>y</i></p>
contains: data-id="lit"
contains: >0: <i>only</i></p>
```

When a component has a scoped `<style>`, the compiler appends the scope class to the element's `class`
value (`class="title bs-..."`), so select by class rather than by attribute position (see
[Styles](styles-and-scripts.md)).

Leaving out a required prop fails the build:

```bstro file=src/components/Need.bstro group=required fails="missing_struct_field: id"
---
struct Props { id: str }
let { id } = props
---
<p>{id}</p>
```

```bstro file=src/pages/need.bstro group=required
---
import Need from "../components/Need.bstro"
---
<Need />
```

## Slots

`<slot />` renders the children passed to the component. Named slots are filled by children with a
`slot="name"` attribute (on an element or a `<Fragment>`). Content inside `<slot>` is the fallback.
`slots.has("name")` tells whether the caller filled a slot.

```bstro file=src/components/Box.bstro group=slots
---
struct Props { title: str = "untitled" }
let { title } = props
---
<section>
  <h2>{title}</h2>
  <slot />
  {slots.has("footer") && <footer><slot name="footer" /></footer>}
  <aside><slot name="aside">no aside</slot></aside>
</section>
```

```bstro file=src/pages/slots.bstro group=slots
---
import Box from "../components/Box.bstro"
---
<Box title="A">body A<Fragment slot="footer"><b>f1</b><i>f2</i></Fragment><span slot="aside">side</span></Box>
<Box>body B</Box>
```

```expect
FILE dist/slots/index.html
contains: <section><h2>A</h2>body A<footer><b>f1</b><i>f2</i></footer><aside><span>side</span></aside></section>
contains: <section><h2>untitled</h2>body B<aside>no aside</aside></section>
```

`slots.render("name")` and `slots.render("name", [args])` work like Astro's `Astro.slots.render`:
they render the slot's HTML with the slot's argument markers replaced by the escaped arguments.

## Errors point at your file

Compile and type errors are reported with the `.bstro` file, line and column, never the generated code:

```bstro file=src/pages/broken.bstro fails="src/pages/broken.bstro:3"
---
---
<p>{undefined_name}</p>
```
