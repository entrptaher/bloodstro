#!/usr/bin/env python3
"""Framework island slots and tagged props (Astro parity), build side; pairs with platform-fw-slots-props.py (codegen
writes `<template data-astro-template>` slots and `tagged`). Idempotent.
usage: platform-fw-slots-build.py <cli/src dir>   (also edits ../assets/ssr-worker.mjs)
fwbundle.blood : react and preact client entries take `mount(el, props, slots)`, server entries `render(props, slots)`;
                 each slot becomes `<astro-slot name>` with the slot HTML (Astro's StaticHtml in @astrojs/react and
                 @astrojs/preact): the default slot is `children`, a named slot the prop of that name.
ssr.blood      : the island's original content (the slot templates) stays in the element after the server HTML, and
                 the worker request carries it (`inner`) and `tagged`.
ssr-worker.mjs : revives tagged props (Astro's propTypes), reads the slots from `inner`, calls render(props, slots)."""
import os, sys

src = sys.argv[1]


def edit(path, pairs):
    s = open(path).read()
    n = 0
    for old, new, done_marker in pairs:
        if done_marker in s:
            continue
        assert old in s, "%s: anchor not found: %r" % (path, old[:80])
        s = s.replace(old, new, 1)
        n += 1
    open(path, "w").write(s)
    print("%-15s %d edits" % (os.path.basename(path), n))


# --- fwbundle.blood (text of Blood string literals: \" is a quote)
REACT_S = 'const S = (p, s) => { p = { ...p }; for (const k in s || {}) { const e = createElement(\\"astro-slot\\", { name: k == \\"default\\" ? undefined : k, suppressHydrationWarning: true, dangerouslySetInnerHTML: { __html: s[k] } }); if (k == \\"default\\") p.children = e; else p[k] = e; } return p; };\\n'
PREACT_S = 'const S = (p, s) => { p = { ...p }; for (const k in s || {}) { const e = h(\\"astro-slot\\", { name: k == \\"default\\" ? undefined : k, dangerouslySetInnerHTML: { __html: s[k] } }); if (k == \\"default\\") p.children = e; else p[k] = e; } return p; };\\n'
edit(os.path.join(src, "fwbundle.blood"), [
    ('export default function mount(el, props) { const v = createElement(C, props);',
     REACT_S + 'export default function mount(el, props, slots) { const v = createElement(C, S(props, slots));',
     'mount(el, props, slots) { const v = createElement(C, S(props, slots));'),
    ('export default function render(props) { return renderToString(createElement(C, props)); }',
     REACT_S + 'export default function render(props, slots) { return renderToString(createElement(C, S(props, slots))); }',
     'render(props, slots) { return renderToString(createElement(C, S(props, slots))); }'),
    ('export default function mount(el, props) { (el.hasAttribute(\\"ssr\\") ? hydrate : render)(h(C, props), el);',
     PREACT_S + 'export default function mount(el, props, slots) { (el.hasAttribute(\\"ssr\\") ? hydrate : render)(h(C, S(props, slots)), el);',
     'mount(el, props, slots) { (el.hasAttribute(\\"ssr\\") ? hydrate : render)(h(C, S(props, slots)), el);'),
    ('export default function render(props) { return renderToString(h(C, props)); }',
     PREACT_S + 'export default function render(props, slots) { return renderToString(h(C, S(props, slots))); }',
     'render(props, slots) { return renderToString(h(C, S(props, slots))); }'),
])

# --- ssr.blood
edit(os.path.join(src, "ssr.blood"), [
    ('''    /// false for client:only: only the bundle URL is filled in, no server HTML
    pub render: bool
}''', '''    /// false for client:only: only the bundle URL is filled in, no server HTML
    pub render: bool
    /// what the page wrote inside the element: the slots as `<template data-astro-template>` (codegen); kept after the
    /// server HTML for the island loader, and sent to the worker, which renders them into the component
    pub inner: str = ""
    /// props in Astro's tagged encoding (the element has `tagged`)
    pub tagged: bool = false
}''', 'pub inner: str = ""'),
    ('''            props: if props.is_empty() { "{}" } else { props }, render: tag_attr(open, "client") != "only" })''',
     '''            props: if props.is_empty() { "{}" } else { props }, render: tag_attr(open, "client") != "only",
            inner: if close >= html.len() { "" } else { sub(html, gt + 1, close) }, tagged: open.contains(" tagged ") || open.contains(" tagged>") })''',
     'inner: if close >= html.len()'),
    ('''            req.push_str("{\\"id\\":$id,\\"bundle\\":${std.json.encode(path)},\\"props\\":${x.props}}\\n")''',
     '''            req.push_str("{\\"id\\":$id,\\"bundle\\":${std.json.encode(path)},\\"props\\":${x.props},\\"tagged\\":${if x.tagged { "true" } else { "false" }},\\"inner\\":${std.json.encode(x.inner)}}\\n")''',
     '\\"tagged\\":${if x.tagged'),
    ('''            text = "${sub(text, 0, x.start)}$open$inner</bloodstro-island>${sub(text, x.end, text.len())}"''',
     '''            // client:only keeps the slot templates as written; a rendered island gets the worker's HTML, which ends with
            // the templates of slots the component did not render (Astro render/component.js unrenderedSlots)
            text = "${sub(text, 0, x.start)}$open${if x.render { inner } else { x.inner.clone() }}</bloodstro-island>${sub(text, x.end, text.len())}"''',
     '${if x.render { inner } else { x.inner.clone() }}'),
])

# --- ssr-worker.mjs
edit(os.path.join(src, "..", "assets", "ssr-worker.mjs"), [
    ('''const mods = new Map();''', '''const mods = new Map();
// Astro's tagged props (@astrojs/runtime astro-island.js propTypes), for islands with `tagged`
const T = [v => O(v), v => v.map(V), v => new RegExp(v), v => new Date(v), v => new Map(v.map(V)), v => new Set(v.map(V)), v => BigInt(v),
  v => new URL(v), v => new Uint8Array(v), v => new Uint16Array(v), v => new Uint32Array(v), v => Number.POSITIVE_INFINITY * v];
const V = ([t, v]) => T[t]?.(v), O = o => typeof o != "object" || o === null ? o : Object.fromEntries(Object.entries(o).map(([k, v]) => [k, V(v)]));
// slots from the island's `<template data-astro-template="name">` children (codegen), nested templates kept whole
function slotsOf(inner) {
  const slots = {}, open = /<template data-astro-template(?:="([^"]*)")?>/g;
  let m;
  while ((m = open.exec(inner || ""))) {
    let depth = 1, i = open.lastIndex;
    const tag = /<template\\b|<\\/template>/g;
    tag.lastIndex = i;
    let t;
    while (depth && (t = tag.exec(inner))) depth += t[0] == "</template>" ? -1 : 1;
    const end = t ? t.index : inner.length;
    slots[m[1] || "default"] = inner.slice(i, end);
    open.lastIndex = t ? tag.lastIndex : inner.length;
  }
  return slots;
}
// Astro (render/component.js): after the component's HTML, a template for each slot it did not render as <astro-slot>
const unrendered = (html, slots) => Object.keys(slots).filter(k => !html.includes(k == "default" ? "<astro-slot>" : `<astro-slot name="${esc(k)}">`))
  .map(k => `<template data-astro-template${k == "default" ? "" : `="${esc(k)}"`}>${slots[k]}</template>`).join("");
const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");''', 'function slotsOf(inner)'),
    ('''    const html = await mods.get(req.bundle).default(req.props || {});''',
     '''    const slots = slotsOf(req.inner), out = String(await mods.get(req.bundle).default(req.tagged ? O(req.props || {}) : req.props || {}, slots));
    const html = out + unrendered(out, slots);''',
     'slotsOf(req.inner)'),
])
