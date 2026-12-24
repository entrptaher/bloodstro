#!/usr/bin/env python3
"""build-agent: template text compression exactly like Astro 7.5.3's default `compressHTML: "jsx"`.
usage: codegen-compress-jsx.py <cli/src dir>      (idempotent; fast lane for compiler-agent's codegen.blood)

Oracle: astro-compare/node_modules/@astrojs/compiler-binding 0.6.0 (`compileAstroSync(src, { compact: "jsx" })`,
the value @astrojs/vite-plugin-astro passes for the default `compressHTML: "jsx"`; `true` maps to "html").
Rules (Babel's cleanJSXElementLiteralChild, checked case by case against the oracle, see
conformance/areas/build_compress.py):
  * element text: split into lines on \\r\\n, \\n, \\r; tabs become spaces; every line but the first loses leading
    spaces, every line but the last loses trailing spaces; empty lines go; the rest join with one space.
    So whitespace runs that hold a newline disappear and runs without one stay as written (`ssr   spaces`).
  * text directly inside a component, <Fragment> or a custom element (name with `-`) is kept as written, except
    whitespace-only text with a line break, which goes.
  * <pre>, <textarea>, <script>, <style> and is:raw content are untouched (as before)."""
import os, sys

d = sys.argv[1]


def edit(name, pairs):
    p = os.path.join(d, name)
    s = open(p).read()
    n = 0
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, '%s: anchor not found or not unique: %r' % (name, old[:80])
        s = s.replace(old, new, 1)
        n += 1
    open(p, 'w').write(s)
    print('%-40s %d edit(s)' % (name, n))


OLD_FN = '''/// Collapses whitespace like Astro's `compressHTML`: runs become one space, and text that is only
/// whitespace with a newline disappears.
fn compress_text(t: str) -> str {
    let only_space = true
    let has_nl = false
    for i in 0..t.len() {
        let c = t.byte(i)
        if !is_space(c) { only_space = false }
        if c == '\\n' { has_nl = true }
    }
    if only_space { return if has_nl { "" } else { if t.is_empty() { "" } else { " " } } }
    let out = std.bytes.Bytes.with_capacity(t.len())
    let prev_space = false
    for i in 0..t.len() {
        let c = t.byte(i)
        if is_space(c) {
            if !prev_space { out.push_byte(' ') }
            prev_space = true
        } else {
            out.push_byte(c)
            prev_space = false
        }
    }
    out.to_str() ?? t.clone()
}
'''

NEW_FN = '''/// Astro's default `compressHTML: "jsx"` for element text (@astrojs/compiler-rs 0.6.0, Babel's JSX text rule):
/// lines split on `\\r\\n`, `\\n` or `\\r`, tabs become spaces, every line but the first loses its leading spaces and
/// every line but the last its trailing spaces, empty lines go and the rest join with one space. A whitespace run
/// with a line break disappears; one without stays as written (`a   b`).
pub fn compress_text(t: str) -> str {
    let n = t.len()
    let ls: Vec<u64> = []
    let le: Vec<u64> = []
    let s: u64 = 0
    let i: u64 = 0
    while i < n {
        let c = t.byte(i)
        if c == '\\n' || c == '\\r' {
            ls.push(s)
            le.push(i)
            if c == '\\r' && i + 1 < n && t.byte(i + 1) == '\\n' { i += 1 }
            s = i + 1
        }
        i += 1
    }
    ls.push(s)
    le.push(n)
    // Babel's lastNonEmptyLine: the last line holding a byte other than space and tab (0 when none does)
    let last_ne: u64 = 0
    for k in 0..ls.len() {
        for j in ls[k]..le[k] {
            let c = t.byte(j)
            if c != ' ' && c != '\\t' { last_ne = k; break }
        }
    }
    let out = std.bytes.Bytes.with_capacity(n)
    for k in 0..ls.len() {
        let a = ls[k]
        let b = le[k]
        if k > 0 { while a < b && (t.byte(a) == ' ' || t.byte(a) == '\\t') { a += 1 } }
        if k + 1 < ls.len() { while b > a && (t.byte(b - 1) == ' ' || t.byte(b - 1) == '\\t') { b -= 1 } }
        if a >= b { continue }
        for j in a..b {
            let c = t.byte(j)
            out.push_byte(if c == '\\t' { ' ' } else { c })
        }
        if k != last_ne { out.push_byte(' ') }
    }
    out.to_str() ?? t.clone()
}

/// Text written directly inside a component, `<Fragment>` or a custom element: Astro ("jsx") keeps it as written
/// and drops it only when it is whitespace with a line break.
pub fn compress_component_text(t: str) -> str {
    let has_nl = false
    for i in 0..t.len() {
        let c = t.byte(i)
        if !is_space(c) { return t.clone() }
        if c == '\\n' || c == '\\r' { has_nl = true }
    }
    if has_nl { "" } else { t.clone() }
}

/// Children of a component slot, `<Fragment>` or custom element: their own text follows `compress_component_text`.
fn gen_component_children(mut g: Gen, nodes: Vec<Node>) fails { CompileError } {
    for c in nodes {
        if c.kind == N_TEXT && g.pre == 0 {
            let t = compress_component_text(c.text)
            if !t.is_empty() { raw(mut g, t, c.pos) }
        } else {
            gen_node(mut g, c)?
        }
    }
}
'''

edit('codegen.blood', [
    (OLD_FN, NEW_FN),
    # <Fragment> children
    ('''        emit_line(mut g, "bloodstro.rt.emit(mut ${g.cur}, ${attr_code(a)})", a.pos)
        return
    }
    gen_children(mut g, n.children)?
}''', '''        emit_line(mut g, "bloodstro.rt.emit(mut ${g.cur}, ${attr_code(a)})", a.pos)
        return
    }
    gen_component_children(mut g, n.children)?
}'''),
    # custom elements
    ('''        let keep_ws = tag == "pre" || tag == "textarea"
        if keep_ws { g.pre += 1 }
        gen_children(mut g, n.children)?
        if keep_ws { g.pre -= 1 }''', '''        let keep_ws = tag == "pre" || tag == "textarea"
        if keep_ws { g.pre += 1 }
        if tag.contains("-") { gen_component_children(mut g, n.children)? } else { gen_children(mut g, n.children)? }
        if keep_ws { g.pre -= 1 }'''),
    # component slot bodies
    ('''    for c in nodes {
        // `<Fragment slot="x">` contributes only its children
        gen_node(mut g, c)?
    }''', '''    // `<Fragment slot="x">` contributes only its children
    gen_component_children(mut g, nodes)?'''),
])

TESTS = '''
test "template text compression matches Astro compressHTML jsx (compiler-rs 0.6.0)" {
    // input -> @astrojs/compiler-binding compileAstroSync(<p>INPUT</p>, { compact: "jsx" }) text
    assert compress_text("\\n    ssr   spaces\\n  ") == "ssr   spaces"
    assert compress_text("a\\n  b\\n\\n  c") == "a b c"
    assert compress_text(" a ") == " a "
    assert compress_text("\\ta\\t") == " a "
    assert compress_text("a\\t\\tb \\t c") == "a  b   c"
    assert compress_text("\\n  a ") == "a "
    assert compress_text("\\n  b\\n") == "b"
    assert compress_text("a\\r\\n  b") == "a b"
    assert compress_text("a\\rb") == "a b"
    assert compress_text("a  \\n  ") == "a"
    assert compress_text("  ") == "  "
    assert compress_text(" ") == " "
    assert compress_text("\\n  ") == ""
    assert compress_text("") == ""
    assert compress_text("  x\\n y") == "  x y"
    assert compress_text("a\\u{2003} \\n b") == "a\\u{2003} b"
    assert compress_text("a\\u{c}\\n b") == "a\\u{c} b"
    assert compress_text("&nbsp;a\\u{a0}  b") == "&nbsp;a\\u{a0}  b"
    assert compress_component_text("\\n  hi  \\n") == "\\n  hi  \\n"
    assert compress_component_text("\\t\\ta") == "\\t\\ta"
    assert compress_component_text("\\n  ") == ""
    assert compress_component_text("  ") == "  "
}
'''

p = os.path.join(d, 'codegen_tests.blood')
s = open(p).read()
if 'template text compression matches Astro compressHTML jsx' not in s:
    open(p, 'a').write(TESTS)
    print('%-40s 1 edit(s)' % 'codegen_tests.blood')
else:
    print('%-40s 0 edit(s)' % 'codegen_tests.blood')
