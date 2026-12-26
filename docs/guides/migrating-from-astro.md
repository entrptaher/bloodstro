# Migrating from Astro

Bloodstro keeps Astro's project layout, routing rules and component model, so most of a migration is
renaming files and rewriting frontmatter from JavaScript to Blood. Content (Markdown, most MDX) usually
moves unchanged: the demo site's 14 posts were copied byte for byte from its Astro twin.

## Files

| Astro | Bloodstro |
|---|---|
| `astro.config.mjs` | `bloodstro.config.blood` ([reference](configuration.md)) |
| `src/pages/*.astro` | `src/pages/*.bstro` |
| `src/pages/api/x.json.ts` | `src/pages/api/x.json.blood` ([endpoints](endpoints.md)) |
| `src/middleware.ts` | `src/middleware.blood` ([middleware](middleware.md)) |
| `src/content.config.ts` + Zod schema | a `@derive(std.Json)` struct where you query ([collections](content-collections.md)) |
| `src/components/X.jsx` (React island) | `src/islands/X.bstro` + `src/islands/X.island.blood` ([islands](islands.md)) |
| `public/` | `public/` |
| `dist/server/entry.mjs` + `node_modules` | `dist/server` (one binary) |

Import paths ending in `.astro` are read as `.bstro`, so `import Callout from "../components/Callout.astro"`
inside copied MDX keeps working once `Callout.bstro` exists.

## API mapping

| Astro | Bloodstro |
|---|---|
| `const { title } = Astro.props` + `interface Props` | `struct Props { title: str }` + `let { title } = props` |
| `Astro.params.slug` | `ctx.param("slug")` |
| `Astro.url.searchParams.get("q")` | `ctx.query_param("q")` (an `Option<str>`; `?? "default"`) |
| `Astro.request.headers.get("x")` | `ctx.header("x")` |
| `Astro.cookies.get("a")?.value` | `ctx.cookie("a")` |
| `Astro.locals.user` | `ctx.local("user")` |
| `Astro.response.status = 404` | `ctx.set_status(404)` |
| `return Astro.redirect("/x")` | `ctx.redirect("/x", 302)` |
| `Astro.site`, `import.meta.env.BASE_URL` | `ctx.site`, `ctx.base`, `ctx.url(path)`, `ctx.absolute_url(path)` |
| `Astro.slots.has("x")` | `slots.has("x")` |
| `export async function getStaticPaths() { return [{ params: { slug } }] }` | `pub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath>` with `StaticPath.of("slug", s)` |
| `export const prerender = false` | `export prerender = false` (pages), `pub const prerender: bool = false` (endpoints) |
| `export const GET: APIRoute = ({ params }) => new Response(...)` | `pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response { http.Response.text(200, "...") }` |
| `onRequest(ctx, next)` | `on_request(mut ctx, next) -> http.Response` calling `next(mut ctx)`, or `before(mut ctx)` + `after(mut ctx, mut res)` |
| `Astro.rewrite("/x")` | `let _ = ctx.rewrite("/x")` (in a page or middleware) |
| `getCollection("blog")` | `bloodstro.content.collection<Post>("src/content/blog")?` |
| `getEntry("blog", id)` | `bloodstro.content.get_entry<Post>(dir, id, mut loader)?` |
| `const { Content, headings } = await render(entry)` | `<div set:html={entry.body_html} />`, `entry.headings` |
| `paginate(posts, { pageSize: 5 })` | `bloodstro.rt.paginate(total, 5, current, "/blog")` + `paginate_paths_from` |
| `@astrojs/rss` `rss({...})` | `bloodstro.content.rss(site, items)?` |
| `<Image>` from `astro:assets` | `<Image>` (built in, `src` is a project path, not an import) |
| `<Code>` from `astro:components` | `<Code>` (built in) |
| `<ClientRouter />` | `view_transitions: true` in the config |
| `prefetch: true` | `prefetch: "hover"` in the config |
| `client:load` on a React component | `client:load` on a Blood island, or on a React/Preact/Vue-render-fn/Solid-precompiled framework island |

## JavaScript to Blood in frontmatter and templates

Blood is a typed, compiled language. These differences cause most of the compile errors during a port:

| JavaScript | Blood |
|---|---|
| `const x = 3` | `let x: u64 = 3` (annotate numbers: a bare `3` has no type) |
| `` `Hello ${name}` `` | `"Hello $name"` or `"Hello ${expr}"` |
| `"a" + b` | `"a$b"` (no `+` on strings) |
| `cond ? <a/> : <b/>` in markup | `{cond ? <a/> : <b/>}` works as in JSX, or `{if cond { <a/> } else { <b/> }}` |
| `x ?? "d"` on `undefined` | `opt ?? "d"` on `Option` values (`ctx.query_param`, `ctx.header`) |
| `items.map((i) => <li>{i}</li>)` | the same, or `items.map { i => <li>{i}</li> }` |
| `items.filter(p => !p.data.draft)` | a `for` loop pushing into a `let out: Vec<T> = []` |
| `posts.sort((a, b) => ...)` | `bloodstro.content.sort_by_date(mut posts, true)` or `v.sort()` |
| `{...props}` | `{...p}` works on elements; on components spread a `Props` struct first: `<C {...p} title="T" />` (not on framework islands or with `server:defer`) |
| `const Tag = "h2"; <Tag>` | `let Tag = "h2"` then `<Tag>...</Tag>` works |
| `await fetch(url)` | no fetch helper in `ctx`; read files at build time, or use Blood's `http` client package |
| `JSON.parse(s)` | `std.json.decode<T>(s)?` with `@derive(std.Json)` on `T` |
| `style={{ color: "red" }}` | `style={{ color: "red" }}` works (properties kebab-cased), or `style="color: red"` |

Read the Blood language guide (`skills/blood/references/language.md` in the Blood repository) for
ownership (`.clone()` when a value is used twice), `needs { std.sys.Fs }` effect declarations, and errors
(`fails { ... }`, `?`, `try`/`catch`).

Several rows of the table in one page:

```bstro file=src/pages/port.bstro group=table
---
export prerender = false
@derive(std.Json)
pub struct Cfg { color: str, sizes: Vec<u64> }
let cfg: Cfg = std.json.decode<Cfg>("{\"color\":\"teal\",\"sizes\":[3,1,2]}")?
let sizes = cfg.sizes.clone()
sizes.sort()
let big: Vec<u64> = []
for n in sizes { if n > 1 { big.push(n) } }
let level = ctx.query_param("level") ?? "info"
if level == "missing" { ctx.set_status(404) }
---
<p style={"color: ${cfg.color}"}>{big.map { n => <b>{n}</b> }} {level}</p>
```

```blood file=bloodstro.config.blood group=table
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
```

```expect
GET /port
contains: <p style="color: teal"><b>2</b><b>3</b> info</p>

GET /port?level=missing
status: 404
```

## A component, before and after

Astro:

```text
---
interface Props { title: string; tags?: string[] }
const { title, tags = [] } = Astro.props
const count = tags.length
---
<article>
  <h2>{title}</h2>
  {count > 0 ? <ul>{tags.map(t => <li>{t}</li>)}</ul> : <p>No tags</p>}
</article>
<style>h2 { margin: 0 }</style>
```

Bloodstro:

```bstro file=src/components/PostCard.bstro group=port
---
struct Props { title: str, tags: Vec<str> = [] }
let { title, tags } = props
let count = tags.len()
---
<article>
  <h2>{title}</h2>
  {if count > 0 { <ul>{tags.map(t => <li>{t}</li>)}</ul> } else { <p>No tags</p> }}
</article>
<style>h2 { margin: 0 }</style>
```

```bstro file=src/pages/cards.bstro group=port
---
import PostCard from "../components/PostCard.bstro"
---
<PostCard title="Tagged" tags={["a", "b"]} />
<PostCard title="Plain" />
```

```expect
FILE dist/cards/index.html
contains: <h2 class="bs-
contains: >a</li><li class="bs-
contains: >No tags</p>
```

## What has no equivalent yet (or is partial)

Most of the features older versions of this page listed here now exist and have executable checks:
`ctx.rewrite`, server islands (`server:defer`), actions (`src/actions.blood`), sessions (`session` config),
typed env (`env_schema`, `ctx.env_*`, `astro:env/*` virtual modules), i18n routing (`i18n` config),
Blood integrations (`Config.integrations`), React/Preact/Vue-render-fn/Solid-precompiled framework islands,
JSON/YAML/TOML data collections, processed Markdown images, Blood markdown hooks (`markdown_hooks()`), and
page streaming (`stream: true` default).

Remaining gaps and partial areas: **Svelte** components and `.vue`/`.svelte` SFC compilers (write render-fn
`.js`/`.ts` Vue components or precompile), a nanostores-equivalent store library (use DOM events or
`localStorage`), full Astro `getImage` result-shape equality and `inferSize` network fetching in sites
(row 95 `[~]`), mapping Markdoc tags directly to Blood components (row 158 `[~]`), loader `ctx.watcher` in
dev (row 159 `[~]`), user `markdown_hooks()` on page `.mdx` files in `src/pages` (row 162 caveat), full
`astro:config` field diff coverage for `i18n`/`srcDir` (row 213 `[~]`), `vite` passthrough (user-approved
N/A), and TextMate grammars (the highlighter uses Blood lexers). Also note build-speed budgets
(`<5 s` / `<450 MB` cold, `<0.5 s` warm `build` edit) are still unmet on the demo. The full list with states
and proofs is on the [Parity](parity.md) page.
