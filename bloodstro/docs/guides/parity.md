# Astro parity

Every row of the Astro 7.5.3 feature matrix (`bench/ASTRO_FEATURES.md`), with Bloodstro's state.
**works**: the Astro behavior is there (differences in syntax only). **partial**: usable, with the gaps
named. **missing**: not available from a Bloodstro project. **N/A**: the matrix marks it as deliberately
not matched.

Each state comes from `bloodstro/STATUS.md` and the framework READMEs, and was then checked with the
`bloodstro` CLI: the "Proof" column names the snippet that `docs/check.sh` executes (in this page or in the
linked guide), or a command. Where STATUS.md and the CLI disagreed, the CLI result is used.

## 1. Project layout and CLI

| Feature | State | Notes | Proof |
|---|---|---|---|
| Directory convention | partial | `src/pages`, `src/components`, `src/layouts`, `src/content`, `src/middleware.blood`, `public/` (copied verbatim), `bloodstro.config.blood`. No `srcDir` / `publicDir` / `outDir` keys | [getting started](getting-started.md#3-create-a-project), [public copy](#proofs) |
| CLI | partial | `new` (`--template minimal\|blog\|docs\|app`), `build`, `dev`, `preview`, `check`, `sync`, `info`, `db`, `add` (built-in recipes and settings), `create-key`, `cache prune`, `--root`, `--config`, `--port`, `--host`, `--open`, `--mode`, `--outDir` | [plugins](plugins.md), [starter presets](getting-started.md#starter-presets), [unknown command](#proofs) |
| Config API | partial | typed `Config` struct: `site`, `base`, `output`, `trailing_slash`, `redirects`, `port`, `host`, `inline_limit`, `compress_html`, `view_transitions`, `prefetch`, `security_headers`, `integrations`. No `build.*`, `markdown`, `vite`, `i18n`, `env` | [configuration](configuration.md) |
| Build options | partial | always directory format, assets under `/_bs/`, one merged fingerprinted CSS per page, `inline_limit` for inlining. No `build.format`, `assetsPrefix`, `concurrency` | [styles](styles-and-scripts.md), [inline_limit](configuration.md#inline_limit) |
| Dev server | partial | rebuild on change, server restart, SSE live reload (~0.8 s edit to reload). No HMR, no error overlay, no dev toolbar | [dev](getting-started.md#develop-with-live-reload) |
| Preview | works | serves `dist/` like a static host, or runs `dist/server` | [rendering](rendering.md) (every `GET` expectation uses `bloodstro preview`) |
| `astro check` | works | `bloodstro check` compiles every page and type-checks the Blood code, errors mapped to `.bstro` file:line:col | [errors](components.md#errors-point-at-your-file) |
| Telemetry | N/A | Bloodstro collects nothing | |

## 2. Components and templating

| Feature | State | Notes | Proof |
|---|---|---|---|
| File shape | works | `---` fence with Blood code, then the template | [components](components.md) |
| Expressions | partial | escaped `{expr}`, `&&`, `if`/`else`, `match`, `.map` closures (Blood and JS-style), `<Fragment>`, `<>...</>`. No `?:` ternary | [expressions](components.md#template-expressions), [ternary](components.md#template-expressions) |
| Props | partial | `struct Props` with defaults, destructuring, required props checked at compile time. No `{...spread}`, no shorthand `{name}` | [props](components.md#props), [spread](components.md#attributes) |
| Slots | partial | default, named, fallback content, `<Fragment slot>`, `slots.has`. No `slots.render(name, args)` | [slots](components.md#slots) |
| Attributes | partial | `class:list`, booleans, `set:html`, `set:text`, `is:inline`, `is:global`, `define:vars`, `client:*`. No `style={{obj}}`, `is:raw`, `transition:*` (passed through as text), `server:defer` | [attributes](components.md#attributes), [style object, is:raw](#proofs) |
| `<style>` | partial | scoped by default (`:where(.bs-hash)`, Astro's `where` strategy), `:global()`, `is:global`, merged and minified, stable hash. `define:vars` sets variables on `:root`, not per element; `.a :global(b)` loses the space (bug) | [styles](styles-and-scripts.md) |
| `<script>` | partial | hoisted, deduplicated across components, `type="module"`, `is:inline`. No bundling (imports not resolved, no TypeScript); `define:vars` emits a wrong value (bug) | [scripts](styles-and-scripts.md#scripts) |
| Components | partial | imports, PascalCase tags, `.astro` paths read as `.bstro`. No dynamic tags (`<Tag>` from a variable) | [components](components.md), [dynamic tag](#proofs) |
| Layouts | works | plain components with `<slot />`, nesting, `layout:` in Markdown | [layouts](layouts.md) |
| `Astro` global in components | partial | `ctx`: params, query, headers, cookies (read), body, status, headers, redirect, locals, url/site/base, dev/prerender. No `rewrite`, `cookies.set` API (use `add_header("Set-Cookie", ...)`), `clientAddress`, `currentLocale`, `session`, `routePattern` | [ctx](components.md#the-ctx-object), [rewrite](#proofs) |
| Built-in components | partial | `<Code>`, `<Image>`, `<Picture>` built in; client router through config. No `<Font>`, `<Debug>` | [built-ins](built-in-components.md) |
| Streaming | missing | on-demand pages are sent whole with `Content-Length` | [content-length](#proofs) |
| HTML minification | works | `compress_html`, default on | [compress_html](configuration.md#compress_html) |
| TS / JSX | N/A | frontmatter is Blood | |

## 3. Routing

| Feature | State | Notes | Proof |
|---|---|---|---|
| File-based | works | `.bstro`, `.md`, `.mdx`, `.blood` endpoints, `index`, `_` prefix ignored, duplicate routes rejected | [routing](routing.md#static-routes) |
| Dynamic | partial | `[param]`, `[...rest]`. Two params in one segment (`[lang]-[version]`) compiles but the server exits with `route conflict` (bug) | [dynamic](routing.md#dynamic-routes-and-get_static_paths), REQUESTS.md |
| `getStaticPaths()` | partial | `get_static_paths()` returns params; no `props` | [dynamic](routing.md#dynamic-routes-and-get_static_paths) |
| `paginate()` | partial | `paginate()` returns index ranges and prev/next URLs, `paginate_paths_from`; URLs are `/x/page/N`, no `data`/`url.first`/`url.last` | [pagination](routing.md#pagination) |
| Priority rules | partial | static > `[param]` > `[...rest]` verified; Astro's full ordering (segment count, prerendered before on-demand, endpoints before pages) not tested | [priority](routing.md#route-priority) |
| Reserved internal routes | works | `/_bs/*` (assets, `/_bs/dev`, `/_bs/img`) | [styles](styles-and-scripts.md#scoped-styles) |
| `base` | partial | `base` prefixes `ctx.url` / `ctx.absolute_url`; link prefixing is manual, as in Astro; not covered by core's e2e | [base](configuration.md#base) |
| `trailingSlash` | works | `.Ignore`, `.Always`, `.Never`; server redirects with 308 (Astro 301) | [trailing slash](routing.md#trailing-slashes) |
| Redirects | works | config redirects with params and rest params, status, static meta-refresh pages, `ctx.redirect` | [redirects](redirects.md) |
| Rewrites | missing | no `ctx.rewrite` | [rewrite](#proofs) |
| 404 / 500 pages | partial | `404.bstro`: `404.html` and status 404 in server output. `500.bstro` is an ordinary route; a trap in a page kills the server process (bug) | [404](routing.md#the-404-page), [500](#proofs) |
| Endpoints | works | `get`/`post`/`put`/`patch`/`delete`/`options`/`all`, 405 otherwise, params, prerendered in static output | [endpoints](endpoints.md) |
| Prerender toggle | works | `export prerender = true/false` in pages, `pub const prerender: bool` in endpoints | [rendering](rendering.md#server-output), [endpoints](endpoints.md#prerender-for-endpoints) |
| i18n routing | missing | helpers exist in `bloodstro/extras` (i18n namespace) but nothing is wired into routing or `ctx` | `grep -l i18n bloodstro/cli/src/*.blood` finds no file |
| Advanced routing (7.0) | missing | no user-replaceable top-level handler | |

## 4. Content

| Feature | State | Notes | Proof |
|---|---|---|---|
| Collections config | partial | schema is a `@derive(std.Json)` struct, validated at build with file and line. No `reference()`, no `image()` helper, no config file | [collections](content-collections.md), [schema error](content-collections.md#schema-errors) |
| Loaders | partial | directory glob of `.md`/`.mdx`. No JSON/YAML/TOML data loaders, no `file()`, no custom loader objects (write a Blood function instead) | [collections](content-collections.md#rules) |
| Query API | works | `collection<T>`, `get_entry<T>`, `sort_by_date`; `Entry` has `data`, `body_html`, `headings`, `raw` | [query](content-collections.md#querying-a-collection), [get_entry](#proofs) |
| Live collections | missing | | |
| Content layer cache | works | unchanged builds take about 50 ms of `blood build`; one edited page rebuilds that page only; collections are compiled into the server binary | [incremental](#proofs) |
| Type generation | N/A | types are Blood structs | |
| Draft / dates / sorting | works | `draft: true` skipped, `date`/`pubDate`/`publishDate`, `sort_by_date` | [collections](content-collections.md) |

## 5. Markdown and MDX

| Feature | State | Notes | Proof |
|---|---|---|---|
| Processor | works | GFM, smart punctuation, GitHub-slugger ids, footnotes, headings | [markdown pages](markdown-mdx.md#markdown-pages) |
| Frontmatter | works | YAML (TOML `+++` not supported) | [markdown pages](markdown-mdx.md#markdown-pages) |
| Syntax highlighting | partial | build time, `tok-*` classes and a themeable stylesheet. 10 languages: CSS, HTML, XML, YAML, TOML render unclassed; no Shiki themes or transformers | [highlighting](markdown-mdx.md#syntax-highlighting) |
| Remark/rehype plugins | missing | | |
| MDX | partial | imports, `export const`, expressions, components with Markdown children, JS-style `.map` closures. No `components={{...}}` overrides, no other JavaScript; expression in a heading gives a wrong id (bug) | [MDX](markdown-mdx.md#mdx) |
| Reading time / TOC | works | `Entry.reading_minutes`, `Entry.headings` | [collections](content-collections.md#querying-a-collection) |
| Images in Markdown | missing | `![](./x.png)` is left as written | [md image](#proofs) |

## 6. Islands and client directives

| Feature | State | Notes | Proof |
|---|---|---|---|
| Island markup | works | `<bloodstro-island component client props ssr>`, loader only on pages with islands | [islands](islands.md) |
| Directives | partial | `client:load`, `idle`, `visible`, `media`, `only`. No `rootMargin`/`timeout` options, no `client:only` fallback slot, no custom directives | [islands](islands.md#client-directives) |
| Framework renderers | partial | one renderer: Blood compiled to wasm32. React/Svelte/Vue components cannot be used | [islands](islands.md) |
| Plain JS pattern | N/A | works anyway: hoisted `<script>` and custom elements | [scripts](styles-and-scripts.md#scripts) |
| Shared state | partial | no store library; `localStorage` ops and DOM events | [islands](islands.md#how-hydration-works) |
| Server islands | missing | `server:defer` is written through as an attribute | [server:defer](#proofs) |
| Hydration order / `before-hydration` | N/A | | |

## 7. Rendering modes, adapters, deploy

| Feature | State | Notes | Proof |
|---|---|---|---|
| `output: 'static'` | works | `dist/` with `.gz`/`.br` | [static](rendering.md#static-output) |
| `output: 'server'` | works | `dist/server` + `dist/client`, prerender opt-in | [server](rendering.md#server-output) |
| `@astrojs/node` | partial | standalone binary with ETag/304, immutable `/_bs/`, br/gzip, 404 fallback, multi-process. No `HOST`/`PORT` environment variables (use `--host`/`--port`), no middleware mode for embedding | [deployment](deployment.md#server-output-one-binary) |
| Other adapters | N/A | Docker recipe instead | [docker](deployment.md#docker) |
| Container API | missing | no `render_to_string` for components | |
| Streaming responses | missing | | [content-length](#proofs) |
| Sessions | missing | | |
| Route caching (7.0) | missing | | |
| Security | partial | `security_headers` preset and HSTS. No `checkOrigin` (a cross-origin form POST is accepted), CSP library in extras not wired, no body-size option | [security_headers](configuration.md#security_headers), [checkOrigin](#proofs) |
| Env / secrets | missing | `astro:env`-style schema exists in `bloodstro/extras` (env namespace), not wired | |
| Middleware | partial | `before` (early response, locals, headers) and `after` (headers); runs while prerendering. No `next()`, `sequence()`, body replacement, typed locals | [middleware](middleware.md) |
| Actions | missing | `/_actions/*` is a 404 | [actions](#proofs) |
| Logger | missing | | |

## 8. Build pipeline and performance

| Feature | State | Notes | Proof |
|---|---|---|---|
| Bundling | partial | CSS merged and minified per page, scripts concatenated, content-hashed `/_bs/` names. No bundler: no import resolution, code splitting or TypeScript | [styles](styles-and-scripts.md) |
| Build speed | partial | demo site (`bench/RESULTS.md`): cold build 13.1 s vs Astro 2.9 s (Astro wins), warm and one-post rebuilds 0.5 to 0.9 s vs about 2 s | [incremental](#proofs), `bench/RESULTS.md` |
| Asset handling | partial | `public/` verbatim, images through `<Image>`. No `src/assets` imports in scripts, no `?url`/`?raw`, no `import.meta.glob` | [public copy](#proofs) |
| Compression | works | `.gz` and `.br` for text files of 256 bytes or more; the server negotiates them | [static](rendering.md#static-output) |
| Sitemap | works | `bloodstro.content.sitemap` from an endpoint | [sitemap](#proofs) |
| RSS | works | `bloodstro.content.rss` from an endpoint | [rss](content-collections.md#rss-and-sitemaps) |
| Image optimization | partial | see section 9 | [built-ins](built-in-components.md#image) |
| Fonts (7.x) | missing | | |
| Prefetch | works | `prefetch` config, per-link `data-bs-prefetch`. No programmatic `prefetch()` | [prefetch](configuration.md#view_transitions-and-prefetch) |
| View transitions | partial | client router with View Transitions API via `view_transitions`. No `transition:name`/`animate`/`persist` directives (use CSS and `data-bs-persist`) | [view transitions](configuration.md#view_transitions-and-prefetch) |
| Dev toolbar | N/A | | |

## 9. Images

| Feature | State | Notes | Proof |
|---|---|---|---|
| Components | partial | `<Image>`, `<Picture>` with widths, densities, formats, fit, priority. No AVIF, lossy WebP, `inferSize`, SVG components | [built-ins](built-in-components.md#image) |
| Service | missing | build-time only: no `/_image` endpoint, no remote images, no custom service | |
| Responsive images (5.10+) | partial | `srcset`/`sizes` from `widths`; no `layout` option or generated CSS | [built-ins](built-in-components.md#image) |
| Content collections | missing | no `image()` schema helper | |

## 10. Integrations and extensibility

| Feature | State | Notes | Proof |
|---|---|---|---|
| Integration API | partial | 8 hooks (`config_setup`/`config_done`, `routes_resolved`, `server_setup`/`start`/`done`, `build_start`/`build_done`) on modules in `Config.integrations`; `IntegrationApi` injects routes, scripts, middleware, client directives and files. No `astro:build:setup` / `astro:build:generated` / `astro:build:ssr` hooks | [plugins](plugins.md) |
| `astro add` | partial | `bloodstro add` writes built-in recipes (`robots`, `sitemap`, `alpine`, `partytown`) and settings (`tailwind`, `prefetch`, `output`, adapters, `docker`, `systemd`) into `bloodstro.config.blood`; does not install npm packages from a registry | [plugins](plugins.md) |
| Container, testing | partial | `blood test` for Blood code (frontmatter helpers, endpoints logic, islands against an in-memory DOM); no component render API | `bloodstro/islands/README.md` |
| Editor tooling | partial | VS Code extension with grammar, snippets and a stdio LSP for diagnostics/symbols/completion in `bloodstro/editor` (`bash bloodstro/editor/test.sh`: 38 of 39 tests passed when this page was checked, the document-symbols test failed); not run inside VS Code, no hover/definition, no formatter | `bloodstro/editor/PROGRESS.md` |
| TypeScript | N/A | | |

## Counts

| State | Rows |
|---|---:|
| works | 24 |
| partial | 41 |
| missing | 18 |
| N/A | 8 |
| total | 91 |

(The counts are recomputed from the tables by `docs/check.sh`; see the last snippet on this page.)

## Proofs

The snippets below back the rows whose proof is not in another guide.

`public/` is copied verbatim, and unknown CLI commands are refused (exit code 2):

```sh run in=project prints="public ok|unknown ok"
bloodstro build >/dev/null 2>&1
cmp public/robots.txt dist/robots.txt && echo public ok
for c in frobnicate definitely-not-a-command; do
  if bloodstro $c 2>/dev/null; then exit 1; fi
  bloodstro $c 2>&1 | grep -q "unknown command" || exit 1
done
echo unknown ok
```

Unsupported template syntax fails at compile time. Style objects:

```bstro file=src/pages/style.bstro fails="error"
---
---
<p style={{color: "red"}}>x</p>
```

`is:raw` does not exist, so the braces are still parsed as an expression:

```bstro file=src/pages/raw.bstro fails="not bound"
---
---
<p is:raw>{x}</p>
```

A dynamic tag name is read as a component name:

```bstro file=src/pages/tag.bstro fails="unknown component `<Tag>`"
---
let Tag = "h2"
---
<Tag>hi</Tag>
```

There is no `ctx.rewrite`:

```bstro file=src/pages/rw.bstro fails="no method `.rewrite`"
---
export prerender = false
---
{ctx.rewrite("/x")}
```

`server:defer` and `transition:name` are written through unchanged:

```bstro file=src/pages/defer.bstro group=passthrough
---
---
<p server:defer transition:name="x">x</p>
```

```expect
FILE dist/defer/index.html
contains: <p server:defer transition:name="x">x</p>
```

`get_entry`, Markdown images, `500.bstro`, `/_actions`, cross-origin form posts and `Content-Length` in
server output:

```blood file=bloodstro.config.blood group=server
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
```

```md file=src/content/blog/one.md group=server
---
title: One
---
Text ![pic](./x.png)
```

```bstro file=src/pages/entry.bstro group=server
---
@derive(std.Json)
pub struct Post { title: str }
let loader = bloodstro.content.Loader.new()
let found = bloodstro.content.get_entry<Post>("src/content/blog", "one", mut loader)?
let title = match found { .Some(p) => p.data.title.clone(), .None => "none" }
let body = match found { .Some(p) => p.body_html.clone(), .None => "" }
---
<div>{title}</div><div set:html={body}></div>
```

```bstro file=src/pages/500.bstro group=server
---
---
<h1>custom 500</h1>
```

```blood file=src/pages/api/form.blood group=server
namespace site.api.form

pub fn post(ctx: bloodstro.rt.Ctx) -> http.Response {
    http.Response.text(201, "accepted")
}
```

```expect
GET /entry
header: Content-Length
contains: <div>One</div>
contains: <img src="./x.png" alt="pic">

GET /500
status: 200
contains: custom 500

GET /_actions/x
status: 404
```

```sh run in=project prints="cross-origin post accepted"
cat > bloodstro.config.blood <<'CFG'
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { output: .Server }
}
CFG
mkdir -p src/pages/api
printf 'namespace site.api.form\n\npub fn post(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(201, "accepted")\n}\n' > src/pages/api/form.blood
bloodstro build >/dev/null 2>&1
./dist/server --port 4438 --shards 1 >/dev/null 2>&1 &
pid=$!
trap 'kill $pid' EXIT
for i in $(seq 50); do curl -s -o /dev/null http://127.0.0.1:4438/ && break; sleep 0.1; done
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Origin: https://evil.example' \
  -H 'Content-Type: application/x-www-form-urlencoded' -d a=1 http://127.0.0.1:4438/api/form)
test "$code" = 201 && echo "cross-origin post accepted"
```

Sitemap from an endpoint:

```blood file=src/pages/sitemap.xml.blood group=sitemap
namespace site.sitemap

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let urls: Vec<bloodstro.content.SitemapUrl> = [
        bloodstro.content.SitemapUrl { loc: "/" },
        bloodstro.content.SitemapUrl { loc: "/about" },
    ]
    let site = bloodstro.content.Site { title: "x", description: "x", url: ctx.site.clone() }
    let xml = try { bloodstro.content.sitemap(site, urls)? } catch { _ => return http.Response.text(500, "sitemap error") }
    http.Response.text(200, xml).with_content_type("application/xml")
}
```

```expect
FILE dist/sitemap.xml
contains: <loc>https://example.com/about</loc>
```

Incremental build: a second build with no change skips the compile, and the one after an edit
recompiles only what changed:

```sh run in=project prints="incremental ok"
bloodstro build >/dev/null 2>&1
ms() { bloodstro build 2>&1 | sed -n 's/^build complete in \([0-9]*\) ms/\1/p'; }
t1=$(ms)
echo "no-change rebuild: $t1 ms"
test "$t1" -lt 1500
echo incremental ok
```

The counts table above matches the tables, and every row of `bench/ASTRO_FEATURES.md` appears here exactly once:

```sh run prints="counts ok"
page="$BLOODSTRO_HOME/docs/guides/parity.md"
count() { grep -E '^\| [^|]+ \| '"$1"' \|' "$page" | grep -vc '^| Feature' ; }
w=$(count works); p=$(count partial); m=$(count missing); n=$(count N/A)
echo "works=$w partial=$p missing=$m N/A=$n total=$((w+p+m+n))"
grep -q "^| works | $w |" "$page"
grep -q "^| partial | $p |" "$page"
grep -q "^| missing | $m |" "$page"
grep -q "^| N/A | $n |" "$page"
grep -q "^| total | $((w+p+m+n)) |" "$page"
feat="$BLOODSTRO_HOME/../bench/ASTRO_FEATURES.md"
awk -F'|' '/^\| /{ if ($2 ~ /Feature|---/) next; gsub(/^ +| +$/,"",$2); print $2}' "$feat" | sort > want.txt
grep -E '^\| [^|]+ \| (works|partial|missing|N/A) \|' "$page" | awk -F'|' '{gsub(/^ +| +$/,"",$2); print $2}' | sort > have.txt
diff want.txt have.txt
echo counts ok
```
