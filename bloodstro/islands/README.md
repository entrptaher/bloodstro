# bloodstro.islands

Partial hydration for Bloodstro: server-rendered HTML with small interactive islands written in Blood,
compiled to WebAssembly, started by a 2 KB loader according to a `client:*` directive.

| Part | Where | Runs |
|---|---|---|
| SSR wrapper: `open`, `close`, `Manifest`, `loader_tag`, `inject_loader`, wasm entry generators | `src/` (package `bloodstro.islands`) | server, native |
| Browser loader (`<bloodstro-island>`) | `assets/bloodstro-islands.js`, minified `assets/bloodstro-islands.min.js` | browser |
| Client runtime and wasm ABI: `Island` trait, `Ctx`, op stream, JSON reader, in-memory DOM for tests | `client/` (package `bloodstro.islands.client`) | wasm32, and native in tests |
| Reference islands Counter, ThemeToggle, Search, Shortcuts | `examples/<name>/` (logic + tests) and `examples/<name>/wasm/` (exports) | wasm32 |
| Test site (Blood server using the SSR API) and Chromium tests | `examples/site/`, `test/browser/` | native + headless Chromium |

`client/` is not `src/client/`: a wasm module may only contain one package's exports, and `src/` is
compiled natively by the SSR package, which must not link wasm imports (see `../GAPS.md`).

## How the three reference systems do it, and what was taken

**Astro** renders a framework component to HTML on the server and wraps it in `<astro-island uid
component-url renderer-url props ssr client opts>`. A custom element reads `client`: `load` hydrates at
once, `idle` waits for `requestIdleCallback`, `visible` for an `IntersectionObserver`, `media` for a
`matchMedia` query, `only` skips the server HTML. Props are serialised into an attribute. Hydration reuses
the server DOM through the framework's own hydrate call. *Taken:* the element, the directive set, props in an
attribute, one script per page only when an island exists.

**Leptos islands** compile only the code inside `#[island]` to wasm (a 24 KB module versus 274 KB for
whole-app hydration) and render `<leptos-island data-component=...>`. Wasm size scales with interactivity,
not page size. *Taken:* one wasm module per island component, loaded only when its element activates.

**Yew SSR hydration** reconciles a client virtual DOM against server markup and requires both trees to match
exactly; any mismatch (even a browser-inserted `<tbody>`) breaks it, and components render twice while
hydrating. *Rejected:* a client virtual tree. Server and client are different programs here (a `.bstro`
template and a Blood island), so matching trees would be a promise nothing could check.

**Bloodstro's model.** The server marks every node an island will touch with `data-bs="name"`. The island's
`view` calls `ctx.el(parent, "button", "inc")`. Hydrating, that adopts the existing `[data-bs=inc]` node. For
`client:only` the same call creates `<button data-bs="inc">` and appends it. One `view` function serves both
modes, and static content (labels, `type=button`, aria attributes) is written with `static_text` /
`static_attr`, which do nothing when the server already rendered it. Dynamic nodes are then set with
`set_text`, and the loader skips a write whose value already equals the DOM. Hydration therefore creates
zero nodes and writes zero text when server and client agree; the browser test asserts this with a
`MutationObserver` and per-node identity stamps. A server node that is missing is reported in the console and
ignored, so one bad marker cannot break the other handlers.

## Server API (what generated code calls)

```blood
bloodstro.islands.open(mut out: http.HtmlBuf, name: str, directive: str, props_json: str, ssr_html: str)
bloodstro.islands.close(mut out: http.HtmlBuf)
```

`open` writes `<bloodstro-island component="Counter" client="visible" props="{&quot;start&quot;:3}" ssr>` and
then `ssr_html` (trusted markup the caller rendered). `close` writes `</bloodstro-island>`. The directive is
`client:load`, `client:idle`, `client:visible`, `client:only` or `client:media=(max-width: 50em)` (prefix and
quotes optional). `props_json` is escaped as an attribute value; an empty string means `{}`. `client:only` omits
`ssr` and the markup is only a placeholder. An unknown directive writes `client="invalid" error="..."` and still
renders the server HTML, so `open`/`close` stay balanced. Also: `open_safe` (takes `http.SafeHtml`),
`parse_directive`, `is_valid_directive` (for compile-time errors), `Directive`.

The wasm URL is resolved through a manifest, not written per element:

```blood
let m = bloodstro.islands.Manifest.new("/_bs/bloodstro-islands.3fa9.js")     // loader URL
m.add("Counter", "/_bs/Counter.91c2.wasm")                                    // component name -> wasm URL
let json = m.to_json()      // {"loader":"...","islands":{"Counter":"..."}}  written by `bloodstro build`
let m2 = bloodstro.islands.Manifest.from_json(json)? // fails std.json.Bad     read by the server
```

Once per page, after the page is rendered:

```blood
let final_html: str = bloodstro.islands.inject_loader(page_html, m)
```

`inject_loader` scans for `<bloodstro-island component=...>`. With none, it returns the page unchanged (no
script, no bytes). Otherwise it inserts, before the last `</body>` (or at the end),
`<script type="application/json" id="bs-islands">{"Counter":"/_bs/..."}</script><script type="module" src="LOADER">`,
listing only the components on that page. Lower-level: `components_in(html) -> Vec<str>` and
`loader_tag(mut out, m, used)`. An element may carry `component-url="..."` to bypass the manifest.

Wasm entry generation for the cli (island package `P` holding type `ns.T`):

```blood
bloodstro.islands.entry_package("P.wasm", "P")      // text of the entry package.blood
bloodstro.islands.entry_exports("ns_wasm", "ns.T")  // text of exports.blood
// then: blood build <entry dir> --target wasm32-unknown-unknown --emit cdylib --opt z -o X.wasm
// then: wasm-opt -Oz --all-features --strip-debug --strip-producers (optional, -8%)
```

The reference islands' entry files are byte-identical to this output (a test checks it).
Serve `.wasm` as `application/wasm` (the loader falls back to `ArrayBuffer` compile otherwise) and fingerprinted
files with `Cache-Control: immutable`.

## Browser loader

`bloodstro-islands.js` is loaded as a module script and does nothing but define `<bloodstro-island>`.

| `client=` | starts |
|---|---|
| `load` | on connect |
| `idle` | `requestIdleCallback` (timeout 2 s; `setTimeout` where missing) |
| `visible` | first `IntersectionObserver` hit |
| `media` | `matchMedia(media)` matches now or on `change` |
| `only` | on connect, server children replaced (render mode) |

Start: fetch and compile the module once per page (cached promise, shared by all instances), instantiate one
instance per element, then call `bs_event` with an empty history to mount. One instance per island means one
island cannot corrupt another's memory.

Events and API on the element (all `bloodstro:` events bubble):

- `bloodstro:hydrated` after a successful mount (and `hydrated` attribute), `bloodstro:unmount` after `stop`, `bloodstro:error` with the cause as `detail` (also logged). A failed island keeps its server HTML.
- Dispatch `bloodstro:rehydrate` on an island to stop it and mount a fresh instance over the current DOM; `el.unmount()` and `el.hydrate()` do the halves. State restarts from the `props` attribute.
- Changing the `props` attribute calls the island's `props_changed`.
- Removing the element unmounts it (instance dropped, listeners removed).

## Wasm island ABI (version 3)

Exports of every island module (generated by `entry_exports`; a page module that holds several islands exports
`bs_event<k>` per island, picked by the `#<k>` fragment of the module URL):

| export | signature | |
|---|---|---|
| `bs_event` | `(handle: i64, count: i32, log_ptr, log_len)` | the conversation so far, which the island replays |

`log` is `u32 mode, u32 len, props` followed by `count` records of `u32 token, u32 len, payload`, oldest
first; `mode` 0 hydrates the server HTML, 1 renders (`client:only`), and `handle` is always 0. `count` 0 is the
mount: the island builds itself from `props`, runs `view` and flushes its operations. A later call replays
`props`, `view` and every record but the last with their operations dropped, then runs the last record and
flushes it, so a module needs no instance table and no other export. A record with token `TOKEN_PROPS`
(4294967295) carries a new `props` attribute and runs `props_changed`; removing the element drops the
instance. The loader writes `log` into linear memory, through `blood_alloc` when the module exports it and by
growing `memory` otherwise.

Import: **one function**, `env.bs_flush(ptr, len)`. Island code never calls the DOM; `Ctx` records operations
into a byte buffer, and the runtime flushes it once after each `view`, `event` or `props_changed`. This
shape is forced by the language (traits cannot declare `needs`, so island code cannot call an extern service)
and has two benefits: one boundary crossing per interaction, and every island is a pure function of
(state, event) -> (state, op stream), testable natively.

Op stream: opcode byte then fields, `u32` little endian, strings as `u32 length` + bytes. Node ids: 0 island
element, 1 `documentElement`, 2 `body`, then ids the island allocates itself (so no op needs a reply).
Full table in `client/ops.blood`:

| op | fields | |
|---|---|---|
| 1 ADOPT | id, name | bind `id` to the island's `[data-bs=name]` (not inside a nested island) |
| 2 CREATE / 3 TEXT_NODE | id, tag / text | |
| 4 INSERT | parent, child, before | `before = 0xFFFFFFFF` appends |
| 5 REMOVE | id | detach, forget |
| 6 SET_PROP | id, name, value | `textContent` / `value`, skipped when equal |
| 7 SET_ATTR / 8 REMOVE_ATTR / 9 CLASS | id, name, value / on | |
| 10 LISTEN | id, type, token | delegated: one listener per type on the island, dispatched by `event.target` ancestry |
| 11 STORAGE_SET, 12 STORAGE_GET | key, value / key, token_some, token_none | `localStorage` |
| 13 MEDIA | query, token | answers `"1"` / `"0"` |
| 14 FETCH | url, token_ok, token_err | answers body / `"HTTP 404"` |
| 15 READ_VALUE | id, token | answers an input's value (typing before hydration is not lost) |
| 16 LOG | text | `console.log` |

Queries answer through `bs_event` on a microtask, never synchronously inside `bs_flush`. Event payload: an
input's `value`, a keyboard event's `key`, or the answer text. `submit` is `preventDefault`ed.

## Writing an island

```blood
namespace counter

pub struct Counter { n: i64, out: bsclient.Node }

impl bsclient.Island for Counter {
    fn init(props: str) -> Self {
        Counter { n: bsclient.json_i64_or(props, "start", 0), out: bsclient.Node.none() }
    }
    fn view(mut isl: Self, mut ctx: bsclient.Ctx) {
        let inc = ctx.el(bsclient.root(), "button", "inc")   // hydrate: adopt; client:only: create
        ctx.static_text(inc, "+")                            // only when creating
        isl.out = ctx.el(bsclient.root(), "output", "count")
        ctx.on(inc, "click", 1)                              // token 1
        ctx.set_text(isl.out, "${isl.n}")                    // no-op in the browser when equal
    }
    fn event(mut isl: Self, mut ctx: bsclient.Ctx, token: u32, payload: str) {
        if token == 1 { isl.n += 1; ctx.set_text(isl.out, "${isl.n}") }
    }
    fn props_changed(mut isl: Self, mut ctx: bsclient.Ctx, props: str) {}
}
```

Server markup it adopts: `<button data-bs="inc">+</button><output data-bs="count">0</output>`.
`bsclient.json_*` is a 5 KB reader for flat props and API data (never traps, `Option` results); decoding
with `@derive(std.Json)` costs 30 KB more wasm per island. Package layout per island: `P` (logic and native tests,
depends on `bloodstro.islands.client`) and `P/wasm` (generated entry). In a workspace both are members.

## Tests and how to run them

```text
export PATH=$HOME/.blood/bin:$PATH
cd bloodstro/islands && blood test        # native tests: SSR wrapper, client runtime, entry generators, reference islands
blood check && blood lint                 # clean; the lint output is advice from dependencies
BS_VISUAL=1 test/browser/run.sh           # builds wasm + site, runs the Chromium scenarios (add --only NAME for a subset)
```

Native island tests use `bsclient.MemDoc`, a Blood interpreter of the same op stream with fake storage, media
queries, fetch responses and input values, and `Page<T>` (`mount`, `fire`, `change_props`, `settle`). They
assert `created == 0` for hydration, `text_writes`, adoption, bubbling, bad props and missing nodes.

`test/browser/run.py` (Python Playwright, headless Chromium, no Node) starts `examples/site` (Blood, built
with the SSR API above) and checks, by network requests and DOM state:

- a page without islands makes exactly one request, has no script and no custom element;
- server HTML is present with JavaScript disabled and in the raw response;
- `load`, `idle` and `only` start at once; `visible` makes no wasm or data request until scrolled to, `media` none until the viewport matches; the search module is requested before its data;
- hydration adopts nodes (identity stamps), adds and removes no elements, writes no text; clicks change only the count node, still the same element;
- ThemeToggle: `data-theme`, `localStorage`, reload persistence, `prefers-color-scheme` fallback not persisted;
- Search: fetch `/api/posts.json` once, filtering, ordering, links, Enter does not navigate, text typed before the island hydrated is kept;
- `client:only` renders the full tree; two islands of one component stay independent;
- `bloodstro:rehydrate` / `unmount()` / `hydrate()` / props attribute / element removal; a wasm module fetched once; unmount removes the global listeners;
- a framework island mounts its bundle and receives props; islands remount after a client router navigation drops the manifest;
- the focus, clipboard, key and scroll ops;
- a missing module reports `bloodstro:error` and keeps the server HTML.

`test/browser/run.sh` exits 0 with `skipped` unless `BS_VISUAL=1` is set. One-time setup:
`python3 -m venv .venv && .venv/bin/pip install playwright && .venv/bin/playwright install --with-deps chromium`.
`tools/build.sh [OUT]` builds the four reference modules (`--opt z`, then `wasm-opt -Oz` when present) and the
minified loader (esbuild from `$ESBUILD`, `PATH` or `npx`).

## Sizes

Lean demo islands built by the cli (`../../bloodstro-demo/src/islands`, measured with
`../../bloodstro-demo/scripts/weight.py dist`), level-9 gzip, brotli q11:

| file | raw | gzip | brotli |
|---|---:|---:|---:|
| `bloodstro-islands.min.js` (lean loader) | 2,737 | 1,450 | 1,227 |
| `ThemeToggle.wasm` | 8,828 | 4,615 | 4,237 |
| `Counter.wasm` | 10,179 | 5,335 | 4,908 |
| `Search.wasm` | 13,528 | 7,023 | 6,409 |

The reference islands in `examples/` use `str` props and `"${n}"` formatting, which pull in UTF-8 validation and
integer formatting (30 KB or more each). The demo islands read props as bytes (`raw_i64_or`, `raw_get`) and write numbers with `set_i64`.

Two loaders: `assets/bloodstro-islands.js` (lean, shipped; no `unmount`/`rehydrate`, no `bloodstro:*` events,
no missing-node warning) and `assets/bloodstro-islands.full.js` (everything described above). `test/browser/run.sh`
runs the scenarios against both; the unmount, rehydrate and missing-module scenarios run only against the full one.

## What does not work, or only partly

- A module is 9 KB or more even for a toggle button: allocator, `std.hot` instance table (about 2.8 KB), trap frames per export. There is no shared runtime between modules; a hand-written JS island is far smaller for a widget this size. The size of a module grows with its logic (Search: 80 KB), not with the page.
- Island code cannot touch the DOM synchronously, and has no layout reads. Anything beyond the listed ops (focus, scroll, `contenteditable`, animations, `FormData`, WebSocket) needs a new op in `ops.blood`, the loader and `MemDoc`.
- Events on nodes outside the island (`window`, `document`) are not supported.
- `Instance` state lives in `std.hot` boxes; a trap inside an island kills that instance (the loader logs it), other islands keep running.
- The loader never deduplicates islands that share a component across pages (no cache beyond the HTTP cache); `client:visible` has no root margin option.
- Props are plain JSON in an attribute, not Astro's typed serialisation (no Date/Map/BigInt).
- `client:only` shows the server children until the module loads, then replaces them; there is no named fallback slot.
- The cli must connect a `.bstro` island to its Blood client package; this directory provides the generators (`entry_package`, `entry_exports`) and the contract, not the project-level wiring.
- Not run: Firefox and WebKit (Playwright has them; the loader uses only features present in current versions of both), Safari's missing `requestIdleCallback` is covered by the `setTimeout` fallback but untested.
