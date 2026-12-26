# Islands and client directives

Pages are static HTML. An island is a component that also runs in the browser. In Astro an island is a
React/Svelte/Vue component; in Bloodstro it is a Blood type compiled to WebAssembly, started by a small
JavaScript loader (`<bloodstro-island>` custom element) when its `client:*` directive says so.
Pages without islands ship no JavaScript at all.

## Anatomy of an island

An island named `Counter` is two files in `src/islands/`:

| File | Runs | Role |
|---|---|---|
| `Counter.bstro` | server | the HTML rendered into the page (like any component) |
| `Counter.island.blood` | browser (wasm32) | a `pub struct Counter` implementing `bsclient.Island` |

The server markup marks every node the island will touch with `data-bs="name"`:

```bstro file=src/islands/Counter.bstro group=counter
---
struct Props { start: i64 = 0 }
let { start } = props
---
<button type="button" data-bs="dec" aria-label="Decrement">-</button>
<output data-bs="count">{start}</output>
<button type="button" data-bs="inc" aria-label="Increment">+</button>
```

The client half adopts those nodes in `view`, registers events, and reacts in `event`. The first
`namespace` line names the Blood namespace; the struct must have the file's name:

```blood file=src/islands/Counter.island.blood group=counter
namespace counter

const DEC: u32 = 1
const INC: u32 = 2

pub struct Counter {
    n: i64
    out: bsclient.Node
}

impl bsclient.Island for Counter {
    fn init(props: [u8]) -> Self {
        Counter { n: bsclient.raw_i64_or(props, "start", 0), out: bsclient.Node.none() }
    }

    fn view(mut isl: Self, mut ctx: bsclient.Ctx) {
        let root = bsclient.root()
        let dec = ctx.el(root, "button", "dec")
        ctx.static_text(dec, "-")
        isl.out = ctx.el(root, "output", "count")
        let inc = ctx.el(root, "button", "inc")
        ctx.static_text(inc, "+")
        ctx.on(dec, "click", DEC)
        ctx.on(inc, "click", INC)
        ctx.set_i64(isl.out, isl.n)
    }

    fn event(mut isl: Self, mut ctx: bsclient.Ctx, token: u32, payload: [u8]) {
        if token == INC { isl.n += 1 }
        else if token == DEC { isl.n -= 1 }
        else { return }
        ctx.set_i64(isl.out, isl.n)
    }

    fn props_changed(mut isl: Self, mut ctx: bsclient.Ctx, props: [u8]) {
        isl.n = bsclient.raw_i64_or(props, "start", 0)
        ctx.set_i64(isl.out, isl.n)
    }
}
```

Use it from a page with a directive. Props become JSON in the `props` attribute:

```bstro file=src/pages/counter.bstro group=counter
---
import Layout from "../layouts/Base.bstro"
import Counter from "../islands/Counter.bstro"
---
<Layout title="Counter">
  <h1>Counter</h1>
  <Counter client:visible start={3} />
</Layout>
```

```expect
FILE dist/counter/index.html
contains: <bloodstro-island component="Counter" client="visible"
contains: <output data-bs="count">3</output>
contains: <script type="module" src="/_bs/

EXISTS dist/_bs/Counter.*.wasm

FILE dist/index.html
lacks: bloodstro-island
lacks: <script
```

`bloodstro build` compiles each island to `/_bs/Counter.<hash>.wasm` (cached by a digest of the island
sources), writes a manifest, and adds the loader script only to pages that contain an island.

## How hydration works

`ctx.el(parent, tag, name)` adopts the server node `[data-bs=name]` while hydrating, and creates it under
`client:only`. `static_text` and `static_attr` only write when the node was created, and `set_text` /
`set_i64` skip a write when the DOM already holds the value. When server HTML and island agree, hydration
creates no nodes and writes no text. Island code never touches the DOM directly: `ctx` records
operations, and the loader applies them once per `view`, `event` or `props_changed` call.

Reads are asynchronous and come back as events with the token you gave:
`ctx.fetch(url, ok, err)`, `ctx.storage_get(key, some, none)` / `storage_set`, `ctx.media(query, token)`
(answers `"1"`/`"0"`), `ctx.read_value(node, token)` (an input's current value). Other node operations:
`create`, `create_text`, `append`, `insert`, `remove`, `set_attr`, `remove_attr`, `set_class`, `set_value`,
`log`. Props helpers: `bsclient.raw_i64_or`, `json_get`, `json_str_or`, `json_u64_or`, `json_elems`.

## Client directives

| Directive | Starts the island |
|---|---|
| `client:load` | as soon as the page loads |
| `client:idle` | on `requestIdleCallback` (falls back to a timeout) |
| `client:visible` | when it first scrolls into view (`IntersectionObserver`) |
| `client:media="(max-width: 50em)"` | when the media query matches |
| `client:only` | at load, without server HTML: the island creates its nodes |

A directive on a plain element is a compile error:

```bstro file=src/pages/bad.bstro fails="only applies to components"
---
---
<p client:load>x</p>
```

## Differences from Astro

- Islands are Blood, not a UI framework. There is no virtual DOM; you name the nodes you update.
- Each island ships its own wasm module (tens of KB, see `bloodstro/islands/README.md` for sizes). For a
  tiny widget a hoisted `<script>` is lighter ([Styles and scripts](styles-and-scripts.md)).
- Props to Blood islands are plain JSON (Blood has no native `Date`/`Map`/`Set`/`BigInt` literal types).
  For framework islands, `tagged:props={bloodstro.islands.tagged_props(...)}` with `tag_date` / `tag_map` /
  `tag_set` / `tag_bigint` / `tag_url` sends Astro's tagged `[type, value]` encoding, and default/named
  `<astro-slot>` slots reach the framework component (`build_island_props` 2/2 + `build_frameworks` 5/5).
- `client:visible={{ rootMargin: "..." }}` and `client:idle={{ timeout: ... }}` options and a fallback slot
  on `client:only` are supported; `client:only="react|preact|vue|solid"` selects a framework renderer.
- Server islands are supported with `<C server:defer prop="x"><p slot="fallback">...</p></C>` in server
  output: props are sealed and the island is fetched from `/_server-islands/<Name>` (or
  `server_islands_route_prefix`). Static output rejects server islands, and `server:defer` cannot be
  combined with `client:*` or `{...spread}` (`codegen.blood`).
- Islands do not share state; use `localStorage` (`storage_get`/`storage_set`) or DOM events.
