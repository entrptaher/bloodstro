#!/usr/bin/env python3
"""rt-agent patch for cli/src/gen.blood (owner: compiler-agent): Astro actions. Needs 02-gen-on-request.py first
(run_route). When src/actions.blood defines `pub fn server(mut ctx: bloodstro.rt.Ctx, name: str) -> bloodstro.rt.ActionResult`:
- a route `<base>/_actions/[...__a]` (endpoint, all methods) is registered so RPC posts reach dispatch;
- on-demand pages also accept POST (a form with `action={bloodstro.rt.action_url("x")}` posts to its page, as in Astro);
- run_route starts with `st.handle_action(mut ctx, { mut c, n => <ns>.server(mut c, n) })` (inside the middleware
  chain, like Astro's handleAction), which answers RPC calls and records form results for `ctx.action_result`.
usage: 03-gen-actions.py <path to gen.blood>. Idempotent."""
import sys
p = sys.argv[1]
t = open(p).read()
if "act_server" in t:
    print("already applied"); sys.exit(0)
if "fn run_route(" not in t:
    print("needs 02-gen-on-request.py first"); sys.exit(1)

def rep(old, new):
    global t
    assert t.count(old) == 1, "anchor not found once: %r" % old[:80]
    t = t.replace(old, new)

rep('''    let mw_on_request = false
''', '''    let mw_on_request = false
    let act_server = false
    let act_ns = ""
''')
rep('''        if rel == "middleware.blood" {''', '''        if rel == "actions.blood" && has_fn(text, "server") {
            act_server = true
            act_ns = ub.1.clone()
        }
        if rel == "middleware.blood" {''')
# pages accept POST when the site has actions
rep('''        let kind: u8 = if pg.kind == PK_ENDPOINT { 1 } else { 0 }
''', '''        let kind: u8 = if pg.kind == PK_ENDPOINT { 1 } else { 0 }
        if act_server && kind == 0 && !pre { methods = methods | 2 }
''')
open(p, "w").write(t)

# the actions route goes after the page routes (its index is past every page arm, so route() sends it to miss)
t = open(p).read()
anchor = '''    out_line(mut r, "    d")
    out_line(mut r, "}")
    out_line(mut r, "")
    // heads: one per page
'''
assert t.count(anchor) == 1, "route anchor"
t = t.replace(anchor, '''    if act_server { out_line(mut r, "    d.push(bloodstro.rt.RouteDef { pattern: ${blood_str(page_pattern_with_base(base, "/_actions/[...__a]"))}, kind: 1, methods: 128, prerender: false, has_paths: false })") }
''' + anchor)
old = '''    out_line(mut r, "fn run_route(st: bloodstro.rt.State, req: http.Request, idx: u64, mut ctx: bloodstro.rt.Ctx) -> http.Response $NEEDS {")
'''
assert t.count(old) == 1
t = t.replace(old, old + '''    if act_server { out_line(mut r, "    if st.handle_action(mut ctx, { mut c, n => $act_ns.server(mut c, n) }) is .Some(answer) { return answer }") }
''')
open(p, "w").write(t)
print("applied")
