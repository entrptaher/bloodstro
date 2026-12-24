#!/usr/bin/env python3
"""compiler-agent: table-driven routes.blood. One shared `render_page(st, ctx, idx)` (one try/catch) replaces the per-page
try/catch in every r_N, and defs() uses a one-line `rd(...)` helper. Idempotent. usage: compiler-routes-table.py gen.blood"""
import sys
p = sys.argv[1]
t = open(p).read()
if "render_page(st, mut ctx" in t:
    sys.exit(0)

old_defs = 'out_line(mut r, "    d.push(bloodstro.rt.RouteDef { pattern: ${blood_str(page_pattern_with_base(base, router_pattern(pg.pattern)))}, kind: $kind, methods: $methods, prerender: ${bool_text(pre)}, has_paths: ${bool_text(has_paths)} })")'
new_defs = 'out_line(mut r, "    d.push(rd(${blood_str(page_pattern_with_base(base, router_pattern(pg.pattern)))}, $kind, $methods, ${bool_text(pre)}, ${bool_text(has_paths)}))")'
assert old_defs in t
t = t.replace(old_defs, new_defs)
for a in ['"/[...__d]"', '"/"', '"/_actions/[...__a]"']:
    pass
t = t.replace('d.push(bloodstro.rt.RouteDef { pattern: ${blood_str(page_pattern_with_base(base, "/[...__d]"))}, kind: 0, methods: 128, prerender: false, has_paths: false })',
              'd.push(rd(${blood_str(page_pattern_with_base(base, "/[...__d]"))}, 0, 128, false, false))')
t = t.replace('d.push(bloodstro.rt.RouteDef { pattern: ${blood_str(page_pattern_with_base(base, "/"))}, kind: 0, methods: 128, prerender: false, has_paths: false })',
              'd.push(rd(${blood_str(page_pattern_with_base(base, "/"))}, 0, 128, false, false))')
t = t.replace('d.push(bloodstro.rt.RouteDef { pattern: ${blood_str(page_pattern_with_base(base, "/_actions/[...__a]"))}, kind: 1, methods: 128, prerender: false, has_paths: false })',
              'd.push(rd(${blood_str(page_pattern_with_base(base, "/_actions/[...__a]"))}, 1, 128, false, false))')
a = 'out_line(mut r, "pub fn defs() -> Vec<bloodstro.rt.RouteDef> {")'
assert a in t
t = t.replace(a, 'out_line(mut r, "fn rd(move pattern: str, kind: u8, methods: u32, prerender: bool, has_paths: bool) -> bloodstro.rt.RouteDef {")\n    out_line(mut r, "    bloodstro.rt.RouteDef { pattern: pattern, kind: kind, methods: methods, prerender: prerender, has_paths: has_paths }")\n    out_line(mut r, "}")\n    out_line(mut r, "")\n    ' + a)

old = t[t.index('        out_line(mut r, "    let out = http.HtmlBuf.with_capacity(16384)")\n        out_line(mut r, "    try {")'):]
end = old.index('        out_line(mut r, "}")\n        out_line(mut r, "")\n    }\n    gen_files.push(("site/routes.blood"')
old = old[:end]
new = '''        // the render and its error arms live once in `render_page` (one try/catch for every page)
        let arm = std.bytes.Bytes.new()
        if units[ui].compiled.has_static_paths && (units[ui].compiled.prerender ?? !cfg.server) {
            let q = if units[ui].compiled.paths_fail { "?" } else { "" }
            arm.push_str("site.bs_attrs.apply_static_props(mut ctx, $ns.get_static_paths()$q); ")
        }
        arm.push_str("$ns.render(mut out, mut ctx, $ns.Props {}, bloodstro.rt.Slots.new())?")
        rp_arms.push("        $pi => { ${arm.to_str() ?? ""} },")
        rp_files.push("        $pi => ${blood_str(pg.file)},")
        out_line(mut r, "    render_page(st, mut ctx, $pi)")
'''
t = t.replace(old, new)
tail = '        out_line(mut r, "}")\n        out_line(mut r, "")\n    }\n    gen_files.push(("site/routes.blood"'
rp = '''    }
    out_line(mut r, "fn page_file(idx: u64) -> str {")
    out_line(mut r, "    match idx {")
    for l in rp_files { out_line(mut r, l) }
    out_line(mut r, "        _ => \\"\\",")
    out_line(mut r, "    }")
    out_line(mut r, "}")
    out_line(mut r, "")
    out_line(mut r, "fn render_page(st: bloodstro.rt.State, mut ctx: bloodstro.rt.Ctx, idx: u64) -> http.Response $NEEDS {")
    out_line(mut r, "    let out = http.HtmlBuf.with_capacity(16384)")
    out_line(mut r, "    try {")
    out_line(mut r, "        match idx {")
    for l in rp_arms { out_line(mut r, l) }
    out_line(mut r, "            _ => {},")
    out_line(mut r, "        }")
    out_line(mut r, "        bloodstro.rt.finish_html(mut ctx, out.finish().into_str())")
    out_line(mut r, "    } catch {")
    out_line(mut r, "        std.sys.IoError { .. } => st.server_error(ctx, \\"I/O error while rendering $${page_file(idx)}\\"),")
    out_line(mut r, "        bloodstro.content.ContentError { path, line, message, .. } => st.server_error(ctx, \\"content error in $$path:$$line: $$message\\"),")
    out_line(mut r, "        std.NotFound { .. } => st.server_error(ctx, \\"not found while rendering $${page_file(idx)}\\"),")
    out_line(mut r, "        std.Malformed { .. } => st.server_error(ctx, \\"malformed data while rendering $${page_file(idx)}\\"),")
    out_line(mut r, "        std.json.Bad { .. } => st.server_error(ctx, \\"bad JSON while rendering $${page_file(idx)}\\"),")
    out_line(mut r, "    }")
    out_line(mut r, "}")
    out_line(mut r, "")
    gen_files.push(("site/routes.blood"'''
idx = t.index(tail)
t = t[:idx] + '        out_line(mut r, "}")\n        out_line(mut r, "")\n' + rp + t[idx + len(tail):]
# declare accumulators before the per-page loop that emits r_N
anchor = '    for pi in 0..pages.len() {\n        let pg = pages[pi]\n        if pg.kind == PK_ENDPOINT {\n            let ns = ""'
assert anchor in t
t = t.replace(anchor, '    let rp_arms: Vec<str> = []\n    let rp_files: Vec<str> = []\n' + anchor)
open(p, "w").write(t)
