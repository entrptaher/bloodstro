#!/usr/bin/env python3
"""compiler-agent (SCOREBOARD #15, dev start): `.bloodstro/dev-subset` (one route pattern per line, written by `bloodstro dev` for
its first generation) makes `generate(.., dev: true)` emit only those pages and the components they import; every other URL
answers 503 "building" (meta refresh) until the full generation replaces it. Idempotent. usage: compiler-dev-subset.py gen.blood"""
import sys
p = sys.argv[1]
t = open(p).read()
if "dev-subset" in t:
    sys.exit(0)

def rep(a, b):
    global t
    assert t.count(a) == 1, a
    t = t.replace(a, b)

rep('''    // imports must resolve
    for u in units {''', '''    // dev first generation (`.bloodstro/dev-subset`): only the listed routes and the components they import are compiled
    let subset: Vec<str> = []
    if dev && std.sys.Fs.exists(cache_path(root, "dev-subset"))? {
        let sub_text = try { std.sys.Fs.read_text(cache_path(root, "dev-subset"))? } catch { std.Malformed { .. } => "", _ => ? }
        for l in sub_text.split("\\n") { if !l.trim().is_empty() { subset.push(l.trim().clone()) } }
    }
    if subset.len() > 0 {
        let sub_pages: Vec<PageFile> = []
        for pg in pages { if subset.contains(pg.pattern) { sub_pages.push(pg.clone()) } }
        pages = sub_pages
        let need: Set<u64> = Set.new()
        for pg in pages {
            if pg.kind == PK_ENDPOINT { continue }
            if find_unit(units, pg.file) is .Some(ui0) {
                let c0: Vec<str> = []
                let j0: Vec<(str, str, bool)> = []
                let i0: Vec<str> = []
                closure(units, ui0, mut need, mut c0, mut j0, mut i0)
            }
        }
        let sub_units: Vec<Unit> = []
        for ui in 0..units.len() { if need.contains(ui) { sub_units.push(units[ui].clone()) } }
        units = sub_units
        let sub_html: Vec<(str, str)> = []
        for h in html_pages { if subset_has_file(pages, h.0) { sub_html.push(h.clone()) } }
        html_pages = sub_html
    }
    // imports must resolve
    for u in units {''')
rep('''    out_line(mut r, "fn miss(st: bloodstro.rt.State, req: http.Request, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {")
    if not_found_page >= 0 {''', '''    out_line(mut r, "fn miss(st: bloodstro.rt.State, req: http.Request, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {")
    if subset.len() > 0 {
        out_line(mut r, "    http.Response { status: 503, content_type: \\"text/html; charset=utf-8\\", headers: \\"Retry-After: 1\\\\r\\\\nCache-Control: no-store\\\\r\\\\n\\", body: .Text(\\"<!doctype html><meta charset=\\\\\\"utf-8\\\\\\"><meta http-equiv=\\\\\\"refresh\\\\\\" content=\\\\\\"1\\\\\\"><title>Building</title><p>Building the rest of the site. This page reloads when it is ready.</p>\\") }")
    } else if not_found_page >= 0 {''')
rep('''fn find_unit(units: Vec<Unit>, file: str) -> Option<u64> {''', '''fn subset_has_file(pages: Vec<PageFile>, file: str) -> bool {
    for pg in pages { if pg.file == file { return true } }
    false
}

fn find_unit(units: Vec<Unit>, file: str) -> Option<u64> {''')
open(p, "w").write(t)
