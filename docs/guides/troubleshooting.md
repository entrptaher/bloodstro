# Troubleshooting

Known problems and their workarounds, collected from [bloodstro/GAPS.md](../../bloodstro/GAPS.md) and
the documentation checks. Framework bugs that have a workaround are marked **bug**.

## Build and toolchain

**`error: this store belongs to another branch`** (bug). Bloodstro compiles every project into one shared
Blood store (`~/.cache/bloodstro/store`, or `$BLOODSTRO_STORE`) on a branch named after the project path,
and the store currently accepts only the first branch that used it. A second project at another path then
fails `check` and `build`. Workaround: give each project its own store directory:

```sh run in=project prints="check passed"
export BLOODSTRO_STORE="$PWD/.bloodstro/store"
bloodstro check 2>&1
echo "check passed"
```

The first build into an empty store compiles the framework and takes longer.

**`source was superseded by a newer owner`**. Another `blood` process is building into the same store.
Retry after a few seconds.

**`I/O errno 122` during `blood build`**. The disk or a quota of the directory holding the store or the
project is full (`df -h`); `/tmp` is often a small tmpfs.

**Islands do not build: `wasm-ld` not found.** Island modules compile to `wasm32`; install `wasm-ld`
(LLVM's `lld` package).

## Compile errors in `.bstro` files

**`rejected untyped_literal: the literal has no type from its slot`**: an integer literal used in an
expression has no type. Annotate the binding:

```bstro file=src/pages/n.bstro fails="untyped_literal"
---
let n = 3
---
<p>{n + 1}</p>
```

Write `let n: u64 = 3`.

**`` attributes before `{...spread}` would be replaced by it ``**: on a component, write the
`{...p}` spread before named attributes (`<Card {...p} title="T" />`) so the named attributes override the
spread. Spreads are also refused on framework islands, on `server:defer` components, and alongside
`client:*` directives.

**Two spreads on one component**: merge them in frontmatter — a component takes at most one spread attribute (`{...spread}`). pass two spreads merged in frontmatter instead.

**`unknown component <X>`**: import it in the frontmatter (`import X from "../components/X.bstro"`).
For a dynamic tag name in a variable, bind `let Tag = "h2"` (a capitalized variable in scope is treated as
a dynamic tag name via `sanitize_tag`, not looked up as a component import).

**`rejected missing_struct_field: name`**: a required prop (a `Props` field without a default) was not
passed.

**`` `client:load` only applies to components ``**: directives go on island components, not on HTML
elements.

**Borrowing errors with strings passed to helpers.** A `fn f(s: str) -> str` result is tied to its
argument; `.clone()` a slice before passing it on. Props built from a field (`title={post.title}`) are
cloned for you.

## Output that looks wrong

**`<script define:vars={{ a: a }}>` sets `const a = {"a":1}`** (bug), a JSON object of the binding's
name and value instead of the bare value (`codegen.blood`). Pass values through `data-*` attributes and read
them with `dataset` instead, which works reliably.

**A component's `define:vars` custom properties are missing on a child component's inner element.**
`<style define:vars>` writes inline `style="--name: value;"` on the elements of that template (head elements
excluded); child component roots get their own attributes. Put `define:vars` on the component that owns the
elements you style, or pass CSS variables through a `style` string on the child.

**A stylesheet is still linked despite a large `inline_limit` (or inlined despite `inline_stylesheets: "never"`).**
Check `inline_stylesheets`: when set to `"never"` it disables inlining, and when unset `inline_limit: 0`
means auto (< 4096 B pruned group). Note CSS is pruned and split per page group before the limit is checked
(`cssout`, `css_inline`), so the byte count tested against `inline_limit` is the pruned group size, not the
raw source CSS size.

**An MDX heading with an expression gets a strange id** (bug): `# {fm_title}` gives
`id="{fm_title}"`.

**Raw HTML in collection Markdown appears escaped.** Collections escape raw HTML by default (Markdown
pages in `src/pages` do not). Astro passes it through.

**Code blocks are colored with inline hex colors instead of `tok-*` classes.** Default Markdown fences
use the `github-dark` Shiki-style theme (and `<Code>` block defaults to `github-dark` too); `<Code inline>`
still emits `tok-*` classes. For `tok-*` class blocks use `theme: "classes"` (via `markdown()` config) and
include `bloodstro.content.highlight_css()`. CSS, HTML, YAML, TOML, Go and Java are all among the lexed
languages (`bloodstro.content.highlight_languages()`).

**Frontmatter format.** Both YAML (`---`) and TOML (`+++`) frontmatter are read.

**Frontmatter errors point at the parent key.** For nested fields the line is that of the top-level key.

## Server output

**`dist/server` exits with `I/O error` at start** (bug). It could not read a file in `dist/client`,
usually because it runs as another user (Docker `USER nobody`, systemd `DynamicUser`) and the file is
mode 0600: `bloodstro new` currently creates files readable by the owner only, and `public/` keeps those
modes in `dist/`. Fix the modes (`chmod -R a+rX dist`, or `COPY --chmod=a+rX` in a Dockerfile).

**500 pages vs a native trap.** Caught render errors (I/O, JSON decode, SQL or content errors) answer
status 500 with `Cache-Control: no-store` and the body of `src/pages/500.bstro` (written to `500.html`) when
present (`rt/src/server.blood`). An uncaught native trap (index out of bounds, failed unwrap in unguarded
code) still aborts that shard process instead of returning 500; with the default `--shards` the other
processes keep serving. Run under a supervisor that restarts it (systemd `Restart=on-failure`, Docker
`--restart`).

**`route conflict` right after `listening`** (bug). Two parameters in one path segment
(`[lang]-[version].bstro`) compile but are refused by the router. Use one parameter per segment.

**Middleware headers are missing on a static host.** Static output has no server; configure headers in
the web server ([Deployment](deployment.md)).

**`/404` returns 200 on a static host.** The host decides the status of `404.html`; map unknown URLs to it
(nginx `error_page 404 /404.html`).

**Stopping `bloodstro preview` or `dev`.** Send `SIGTERM`/`SIGINT` to the `bloodstro` process; it
forwards the signal to the site server. Do not `pkill -f` a pattern that also matches your own shell's
command line.

## Islands

**An island module is 30 KB or more.** Each wasm module carries part of Blood's standard library
(allocator, UTF-8 checks, formatting); there is no shared runtime between modules. Use a plain
`<script>` for very small widgets.

**Island code cannot read layout or call DOM APIs directly.** Islands record operations that the loader
applies. Focus, scroll, animations, `FormData` and WebSocket are not available; reads (`localStorage`,
`matchMedia`, input values, `fetch`) answer through `event`.

**`--lto full` fails for wasm builds.** Use `--opt z` (what `bloodstro build` does).

## Working on the framework itself

**`blood test` at the workspace root is refused** while the `extras` member has dependencies missing from
`package.lock` (`dep has no locked entry`). Run `bash cli/scripts/test.sh` (core) or
`content/scripts/standalone.sh test` / `extras/scripts/standalone.sh test`, which test in private
workspace copies.

**`package path is a real directory`**: the store refuses symlinked `src` directories; copy instead.
