#!/usr/bin/env python3
"""rt-agent patch for cli/src/gen.blood (owner: compiler-agent): Astro 7 advanced routing (`src/fetch.ts`).
When src/fetch.blood defines `pub fn fetch(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response)
-> http.Response`, the generated `dispatch` calls it with a closure that runs the whole pipeline (Astro's
`astro(state)`: gate, middleware, actions, pages), so the user handler can act before and after every request.
usage: 04-gen-fetch.py <path to gen.blood>. Idempotent."""
import sys
p = sys.argv[1]
t = open(p).read()
if "fetch_hook" in t:
    print("already applied"); sys.exit(0)

def rep(old, new):
    global t
    assert t.count(old) == 1, "anchor not found once: %r" % old[:80]
    t = t.replace(old, new)

rep('''    let mw_after = false
''', '''    let mw_after = false
    let fetch_hook = false
    let fetch_ns = ""
''')
rep('''        if rel == "middleware.blood" {''', '''        if rel == "fetch.blood" && has_fn(text, "fetch") {
            fetch_hook = true
            fetch_ns = ub.1.clone()
        }
        if rel == "middleware.blood" {''')
rep('''    out_line(mut r, "    let res = dispatch_ctx(st, req, idx, mut ctx)")
''', '''    if fetch_hook {
        out_line(mut r, "    let res = $fetch_ns.fetch(mut ctx, { mut c => dispatch_ctx(st, req, idx, mut c) })")
    } else {
        out_line(mut r, "    let res = dispatch_ctx(st, req, idx, mut ctx)")
    }
''')
open(p, "w").write(t)
print("applied")
