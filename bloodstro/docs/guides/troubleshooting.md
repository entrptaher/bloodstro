# Troubleshooting

Known problems and their workarounds, collected from `bloodstro/GAPS.md`, the core status file and
what the documentation checks ran into. Bugs reported to the framework are marked **bug**.

## Build and toolchain

**`error: this store belongs to another branch`** (bug). Bloodstro compiles every project into one shared
Blood store (`~/.cache/bloodstro/store`, or `$BLOODSTRO_STORE`) on a branch named after the project path,
and the store currently accepts only the first branch that used it. A second project at another path then
fails `check` and `build`. Workaround: give each project its own store directory:

```sh run in=project prints="check passed"
export BLOODSTRO_STORE="$PWD/.bloodstro/store"
bloodstro check 2>&1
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

**`markup is only supported as ...`**: markup inside `{}` must be `cond && <x/>`, `if`/`else`, `match`
or a `.map` closure. Rewrite a JavaScript ternary as `if`/`else`.

**`spread or bare {...} attributes are not supported`**: pass props by name.

**`unknown component <X>`**: import it in the frontmatter (`import X from "../components/X.bstro"`).
This is also the error for a dynamic tag name stored in a variable.

**`rejected missing_struct_field: name`**: a required prop (a `Props` field without a default) was not
passed.

**`` `client:load` only applies to components ``**: directives go on island components, not on HTML
elements.

**Borrowing errors with strings passed to helpers.** A `fn f(s: str) -> str` result is tied to its
argument; `.clone()` a slice before passing it on. Props built from a field (`title={post.title}`) are
cloned for you.

## Output that looks wrong

**`.a :global(b)` compiles to `.ab`** (bug). `:global()` right after a descendant space loses the space
and the scope. Use a child combinator (`.a > :global(b)`) or give the element its own class.

**`<script define:vars={{ a: a }}>` sets `const a = {"a":1}`** (bug), the whole object instead of the
value. Pass values through `data-*` attributes and read them with `dataset` instead.

**`define:vars` on `<style>` is global.** The custom properties are written on `:root`, so two
instances of a component cannot have different values.

**`inline_limit` has no effect** (bug) when written on the same line as the closing brace
(`Config { inline_limit: 4096 }`). Put it on its own line.

**An MDX heading with an expression gets a strange id** (bug): `# {fm_title}` gives
`id="{fm_title}"`.

**Raw HTML in collection Markdown appears escaped.** Collections escape raw HTML by default (Markdown
pages in `src/pages` do not). Astro passes it through.

**Code blocks in CSS, HTML, YAML, TOML, Go or Java are not colored.** The highlighter knows Blood, Rust,
JS/TS/JSX/TSX, Python, shell, JSON, C/C++, SQL and diff.

**TOML frontmatter (`+++`) is ignored.** Only YAML frontmatter is read.

**Frontmatter errors point at the parent key.** For nested fields the line is that of the top-level key.

## Server output

**`dist/server` exits with `I/O error` at start** (bug). It could not read a file in `dist/client`,
usually because it runs as another user (Docker `USER nobody`, systemd `DynamicUser`) and the file is
mode 0600: `bloodstro new` currently creates files readable by the owner only, and `public/` keeps those
modes in `dist/`. Fix the modes (`chmod -R a+rX dist`, or `COPY --chmod=a+rX` in a Dockerfile).

**The server stops after one request to a broken page** (bug). A trap at run time (index out of bounds,
failed unwrap) ends the server process instead of answering 500. With the default `--shards` (one process
per CPU) the other processes keep serving. Run it under a supervisor that restarts it (systemd
`Restart=on-failure`, Docker `--restart`).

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
