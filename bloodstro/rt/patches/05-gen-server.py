#!/usr/bin/env python3
"""rt-agent patch for cli/src/gen.blood (owner: compiler-agent): embedding (@astrojs/node `mode: "middleware"`).
When src/server.blood defines `pub fn handle(st: bloodstro.rt.State, mut req: http.Request, app: (mut http.Request) ->
http.Response) -> http.Response`, the generated SiteApp layer calls it for every request with `app` = the Bloodstro site
handler, so the user's outer server decides what the site answers (e.g. `bloodstro.rt.path_under(req, "/app")` with
`base: "/app"`). An optional `pub fn routes(mut b: http.RouterBuilder) fails { http.RouteConflict }` there registers the
outer routes next to the site's. usage: 05-gen-server.py <path to gen.blood>. Idempotent."""
import sys
p = sys.argv[1]
t = open(p).read()
if "srv_handle" in t:
    print("already applied"); sys.exit(0)

def rep(old, new):
    global t
    assert t.count(old) == 1, "anchor not found once: %r" % old[:80]
    t = t.replace(old, new)

rep('''    let mw_after = false
''', '''    let mw_after = false
    let srv_handle = false
    let srv_routes = false
    let srv_ns = ""
''')
rep('''        if rel == "middleware.blood" {''', '''        if rel == "server.blood" && has_fn(text, "handle") {
            srv_handle = true
            srv_routes = has_fn(text, "routes")
            srv_ns = ub.1.clone()
        }
        if rel == "middleware.blood" {''')
rep('''        st.router.register(mut b)?")
    out_line(mut m, "    }")''', '''        st.router.register(mut b)?")
    if srv_routes { out_line(mut m, "        $srv_ns.routes(mut b)?") }
    out_line(mut m, "    }")''')
rep('''    if cfg.security_headers {
        out_line(mut m, "        bloodstro.rt.add_headers(site.routes.handle(st, mut req), st.sec_headers)")
    } else {
        out_line(mut m, "        site.routes.handle(st, mut req)")
    }''', '''    let site_call: str = if cfg.security_headers { "bloodstro.rt.add_headers(site.routes.handle(st, mut r), st.sec_headers)" } else { "site.routes.handle(st, mut r)" }
    if srv_handle {
        out_line(mut m, "        $srv_ns.handle(st, mut req, { mut r => $site_call })")
    } else if cfg.security_headers {
        out_line(mut m, "        bloodstro.rt.add_headers(site.routes.handle(st, mut req), st.sec_headers)")
    } else {
        out_line(mut m, "        site.routes.handle(st, mut req)")
    }''')
open(p, "w").write(t)
print("applied")
