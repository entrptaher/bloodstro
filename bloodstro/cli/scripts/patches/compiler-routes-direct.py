#!/usr/bin/env python3
"""compiler-agent: pages whose r_N would only render skip r_N: route() calls render_page(st, ctx, N) directly, and
render_page pushes the page head and clears ctx.minify. Needs compiler-routes-table.py first. Idempotent."""
import sys
p = sys.argv[1]
t = open(p).read()
if "let plain_pg: Vec<bool>" in t:
    sys.exit(0)
assert "render_page(st, mut ctx" in t

def rep(a, b, n=1):
    global t
    assert t.count(a) == n, (a, t.count(a))
    t = t.replace(a, b)

# plain pages, computed before route() is written
rep('''    out_line(mut r, "fn route(st: bloodstro.rt.State, req: http.Request, idx: u64, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {")
    out_line(mut r, "    match idx {")
''', '''    // a page whose r_N would only render (no segment split, 404 status, static-paths guard or method check) is called directly
    let plain_pg: Vec<bool> = []
    for pi in 0..pages.len() {
        let pl = false
        if pages[pi].kind != PK_ENDPOINT && pages[pi].pattern != "/404" && !(ordered && pages[pi].pattern.contains("[")) && seg_plans(pages[pi].pattern).len() == 0 {
            let is_html = false
            for hp in html_pages { if hp.0 == pages[pi].file { is_html = true } }
            if !is_html {
                let u = units[find_unit(units, pages[pi].file).unwrap_or(0)]
                pl = !(u.compiled.has_static_paths && (u.compiled.prerender ?? !cfg.server))
            }
        }
        plain_pg.push(pl)
    }
    out_line(mut r, "fn route(st: bloodstro.rt.State, req: http.Request, idx: u64, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {")
    out_line(mut r, "    match idx {")
''')
rep('out_line(mut r, "        $di => r_$pi(st, mut ctx),")',
    'out_line(mut r, "        $di => ${if plain_pg[pi] { "render_page(st, mut ctx, $pi)" } else { "r_$pi(st, mut ctx)" }},")')
rep('out_line(mut r, "                $pi => r_$pi(st, mut ctx),")',
    'out_line(mut r, "                $pi => ${if plain_pg[pi] { "render_page(st, mut ctx, $pi)" } else { "r_$pi(st, mut ctx)" }},")')
rep('out_line(mut r, "    r_$not_found_page(st, mut ctx)")',
    'out_line(mut r, "    ${if plain_pg[not_found_page.to_u64()] { "render_page(st, mut ctx, $not_found_page)" } else { "r_$not_found_page(st, mut ctx)" }}")')
# skip r_N for plain pages; the head/minify lines move into render_page
rep('''        let ui = find_unit(units, pg.file).unwrap_or(0)
        let ns = units[ui].compiled.ns.clone()
        out_line(mut r, "fn r_$pi(st: bloodstro.rt.State, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {")''',
'''        let ui = find_unit(units, pg.file).unwrap_or(0)
        let ns = units[ui].compiled.ns.clone()
        if !plain_pg[pi] { out_line(mut r, "fn r_$pi(st: bloodstro.rt.State, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {") }''')
rep('''        out_line(mut r, "    ctx.head.push(st.heads[$pi])")
        // template text is compressed at generation (codegen compress_text, like Astro's compressHTML): no per-request minify pass
        out_line(mut r, "    ctx.minify = false")
''', "")
rep('''        out_line(mut r, "    render_page(st, mut ctx, $pi)")
        out_line(mut r, "}")
        out_line(mut r, "")
    }
    out_line(mut r, "fn page_file''', '''        if !plain_pg[pi] {
            out_line(mut r, "    render_page(st, mut ctx, $pi)")
            out_line(mut r, "}")
            out_line(mut r, "")
        }
    }
    out_line(mut r, "fn page_file''')
rep('''    out_line(mut r, "    let out = http.HtmlBuf.with_capacity(16384)")
    out_line(mut r, "    try {")
    out_line(mut r, "        match idx {")''', '''    out_line(mut r, "    ctx.head.push(st.heads[idx])")
    // template text is compressed at generation (codegen compress_text, like Astro's compressHTML): no per-request minify pass
    out_line(mut r, "    ctx.minify = false")
    out_line(mut r, "    let out = http.HtmlBuf.with_capacity(16384)")
    out_line(mut r, "    try {")
    out_line(mut r, "        match idx {")''')
open(p, 'w').write(t)
