#!/usr/bin/env python3
"""rt-agent patch for cli/src/gen.blood (owner: compiler-agent): Astro-style middleware.
When src/middleware.blood defines `pub fn on_request(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response)
-> http.Response`, the generated `dispatch_ctx` calls it with a closure that runs the route (with rewrites), so the
handler can change ctx, call next, change or replace the response, or answer without next. `before`/`after` keep working
(they run around on_request when both exist). usage: 02-gen-on-request.py <path to gen.blood>. Idempotent."""
import sys
p = sys.argv[1]
t = open(p).read()
if "mw_on_request" in t:
    print("already applied"); sys.exit(0)

def rep(old, new):
    global t
    assert t.count(old) == 1, "anchor not found once: %r" % old[:80]
    t = t.replace(old, new)

rep('''    let mw_after = false
''', '''    let mw_after = false
    let mw_on_request = false
''')
rep('''            mw_after = has_fn(text, "after")
''', '''            mw_after = has_fn(text, "after")
            mw_on_request = has_fn(text, "on_request")
''')
# the route part of dispatch_ctx moves into run_route, which on_request's next closure calls
rep('''    // `ctx.rewrite(path)` (middleware or page) serves another route under the same URL
    out_line(mut r, "    let ridx = if ctx.rewrite_to.is_empty() { idx } else { st.apply_rewrite(mut ctx) }")
    out_line(mut r, "    let res = route(st, req, ridx, mut ctx)")
    out_line(mut r, "    let hops: u64 = 0")
    out_line(mut r, "    while !ctx.rewrite_to.is_empty() && hops < 8 {")
    out_line(mut r, "        ridx = st.apply_rewrite(mut ctx)")
    out_line(mut r, "        res = route(st, req, ridx, mut ctx)")
    out_line(mut r, "        hops += 1")
    out_line(mut r, "    }")
    if mw_after {''', '''    // `ctx.rewrite(path)` (middleware or page) serves another route under the same URL
    if mw_on_request {
        // Astro onRequest(context, next): next runs the route (and any rewrite) with the context the handler passes
        out_line(mut r, "    let res = $mw_ns.on_request(mut ctx, { mut c => run_route(st, req, idx, mut c) })")
    } else {
        out_line(mut r, "    let res = run_route(st, req, idx, mut ctx)")
    }
    if mw_after {''')
rep('''    out_line(mut r, "fn route(st: bloodstro.rt.State, req: http.Request, idx: u64, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {")''', '''    out_line(mut r, "fn run_route(st: bloodstro.rt.State, req: http.Request, idx: u64, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {")
    out_line(mut r, "    let ridx = if ctx.rewrite_to.is_empty() { idx } else { st.apply_rewrite(mut ctx) }")
    out_line(mut r, "    let res = route(st, req, ridx, mut ctx)")
    out_line(mut r, "    let hops: u64 = 0")
    out_line(mut r, "    while !ctx.rewrite_to.is_empty() && hops < 8 {")
    out_line(mut r, "        ridx = st.apply_rewrite(mut ctx)")
    out_line(mut r, "        res = route(st, req, ridx, mut ctx)")
    out_line(mut r, "        hops += 1")
    out_line(mut r, "    }")
    out_line(mut r, "    res")
    out_line(mut r, "}")
    out_line(mut r, "")
    out_line(mut r, "fn route(st: bloodstro.rt.State, req: http.Request, idx: u64, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {")''')
open(p, "w").write(t)
print("applied")
