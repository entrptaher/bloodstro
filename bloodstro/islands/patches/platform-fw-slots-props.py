#!/usr/bin/env python3
"""Framework island slots and tagged props (Astro astro-island parity), codegen side. Idempotent.
usage: platform-fw-slots-props.py <cli/src dir>
codegen.blood gen_framework_island:
  - children are no longer refused: each slot (`slot="name"`, else default) becomes one
    `<template data-astro-template="name">...</template>` (default: `<template data-astro-template>`) inside the island,
    as Astro writes for slots of client islands. The island loader (islands/assets/bloodstro-islands.js) collects them
    (and rendered `<astro-slot name>`) and passes `slots` as the third argument of the bundle's mount.
  - `tagged:props={expr}`: `expr` is the props text in Astro's tagged encoding (islands/src/props.blood
    `bloodstro.islands.tagged_props([("when", bloodstro.islands.tag_date(iso)), ...])`); the island gets `tagged` and
    the loader revives Date, Map, Set, BigInt, URL, RegExp, typed arrays and Infinity. It cannot be mixed with plain props."""
import os, sys

src = sys.argv[1]


def edit(fname, pairs):
    p = os.path.join(src, fname)
    s = open(p).read()
    n = 0
    for old, new, done_marker in pairs:
        if done_marker in s:
            continue
        assert old in s, "%s: anchor not found: %r" % (fname, old[:80])
        s = s.replace(old, new, 1)
        n += 1
    open(p, "w").write(s)
    print("%-13s %d edits" % (fname, n))


DIRECTIVE_OLD = '''    for a in n.attrs {
        if !a.name.starts_with("client:") { continue }
        if !client.is_empty() { fail gerr(g, a.pos, "a component takes one `client:*` directive") }'''
DIRECTIVE_NEW = '''    // `tagged:props={expr}`: the props text in Astro's tagged encoding (bloodstro.islands.tagged_props)
    let tagged_expr = ""
    for a in n.attrs {
        if a.name != "tagged:props" { continue }
        if a.kind == A_STATIC || a.kind == A_BOOL { fail gerr(g, a.pos, "`tagged:props` takes an expression: tagged:props={bloodstro.islands.tagged_props([...])}") }
        tagged_expr = attr_code(a)
    }
    for a in n.attrs {
        if !a.name.starts_with("client:") { continue }
        if !client.is_empty() { fail gerr(g, a.pos, "a component takes one `client:*` directive") }'''

CHILDREN_OLD = '''    for c in n.children {
        if c.kind != N_TEXT || !c.text.trim().is_empty() { fail gerr(g, c.pos, "children (slots) of framework islands are not supported yet; pass the content as a prop") }
    }
    flush(mut g)'''
CHILDREN_NEW = '''    // slots (fw_slot_templates): names in first-use order
    let slot_names: Vec<str> = []
    for c in n.children {
        if c.kind == N_TEXT && c.text.trim().is_empty() { continue }
        let sl: str = if c.kind != N_TEXT && c.kind != N_EXPR && c.attr("slot") is .Some(sa) { sa.value.clone() } else { "" }
        if !slot_names.contains(sl) { slot_names.push(sl.clone()) }
    }
    flush(mut g)'''

PROPS_OLD = '''    for a in n.attrs {
        if a.name.contains(":") || a.name == "slot" { continue }
        if a.name == "..." { fail gerr(g, a.pos, "`{...spread}` is not supported on framework islands; pass each prop by name") }
        let key = blood_str(a.name)'''
PROPS_NEW = '''    for a in n.attrs {
        if a.name.contains(":") || a.name == "slot" { continue }
        if a.name == "..." { fail gerr(g, a.pos, "`{...spread}` is not supported on framework islands; pass each prop by name") }
        if !tagged_expr.is_empty() { fail gerr(g, a.pos, "`${a.name}`: with `tagged:props` every prop goes in the tagged_props list") }
        let key = blood_str(a.name)'''

CLOSE_OLD = '''    raw(mut g, "<bloodstro-island client=\\"$client\\"$media_attr framework=\\"$fwattr\\" component=\\"${html_escape_text(alias)}\\" data-bs-ssr=\\"$target\\" component-url=\\"@@BSURL:$target|${if fwname.is_empty() { "auto" } else { fwattr.clone() }}|$alias@@\\" props=\\"", n.pos)
    flush(mut g)
    emit_line(mut g, "${g.cur}.text($json.finish())", n.pos)
    raw(mut g, "\\"></bloodstro-island>", n.pos)'''
CLOSE_NEW = '''    let tagged_attr: str = if tagged_expr.is_empty() { "" } else { " tagged" }
    raw(mut g, "<bloodstro-island client=\\"$client\\"$media_attr framework=\\"$fwattr\\" component=\\"${html_escape_text(alias)}\\" data-bs-ssr=\\"$target\\" component-url=\\"@@BSURL:$target|${if fwname.is_empty() { "auto" } else { fwattr.clone() }}|$alias@@\\"$tagged_attr props=\\"", n.pos)
    flush(mut g)
    if tagged_expr.is_empty() { emit_line(mut g, "${g.cur}.text($json.finish())", n.pos) } else { emit_line(mut g, "${g.cur}.text($tagged_expr)", n.pos) }
    raw(mut g, "\\">", n.pos)
    fw_slot_templates(mut g, n, slot_names)?
    raw(mut g, "</bloodstro-island>", n.pos)'''

FN_ANCHOR = '''/// `<C server:defer a="x" n={n}><p slot="fallback">...</p></C>`'''
FN_NEW = '''/// Slots of a framework island as Astro writes them for client islands: one `<template data-astro-template="name">`
/// per slot (default slot: no value) holding its children, `slot` attributes dropped. The island loader hands them to
/// the component's mount (`slots`, islands/assets/bloodstro-islands.js).
fn fw_slot_templates(mut g: Gen, n: Node, names: Vec<str>) fails { CompileError } {
    for name in names {
        raw(mut g, if name.is_empty() { "<template data-astro-template>" } else { "<template data-astro-template=\\"${html_escape_text(name)}\\">" }, n.pos)
        for c in n.children {
            if c.kind == N_TEXT && c.text.trim().is_empty() { continue }
            let sl: str = if c.kind != N_TEXT && c.kind != N_EXPR && c.attr("slot") is .Some(sa) { sa.value.clone() } else { "" }
            if sl != name { continue }
            let stripped = c.clone()
            let kept: Vec<Attr> = []
            for a in c.attrs { if a.name != "slot" { kept.push(a.clone()) } }
            stripped.attrs = kept
            gen_node(mut g, stripped)?
        }
        raw(mut g, "</template>", n.pos)
    }
}

/// `<C server:defer a="x" n={n}><p slot="fallback">...</p></C>`'''

edit("codegen.blood", [
    (DIRECTIVE_OLD, DIRECTIVE_NEW, "let tagged_expr = \"\""),
    (CHILDREN_OLD, CHILDREN_NEW, "let slot_names: Vec<str> = []"),
    (PROPS_OLD, PROPS_NEW, "with `tagged:props` every prop goes"),
    (CLOSE_OLD, CLOSE_NEW, "fw_slot_templates(mut g, n, slot_names)?"),
    (FN_ANCHOR, FN_NEW, "fn fw_slot_templates("),
])
