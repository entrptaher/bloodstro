#!/usr/bin/env python3
"""rt 08 (streamed pages, Astro streams on-demand pages): the server runs on rt.serve_streaming.
- routes gains `quick(st, req)`: answers that render nothing (router answers, files, prerendered pages) on the reactor
- main gains `SiteSvc(st): bloodstro.rt.Site` next to SiteApp; serving provides SiteSvc + Stream.Live, prerendering
  SiteApp + Stream.Off; run() needs std.tasks.Tasks and main provides PoolTasks (the render task).
Idempotent. Usage: 08-gen-stream.py cli/src/gen.blood (with 08-codegen-stream.py applied to codegen.blood)"""
import sys
p = sys.argv[1]
s = open(p).read()
if "layer SiteSvc(" in s:
    print("08-gen: already applied"); sys.exit(0)

def rep(old, new):
    global s
    assert old in s, "not found: " + old[:80]
    s = s.replace(old, new, 1)

# 1. routes.quick, emitted before handle
rep('''    out_line(mut r, "pub fn handle(st: bloodstro.rt.State, mut req: http.Request) -> http.Response $NEEDS {")''',
'''    out_line(mut r, "/// What `handle` answers without rendering (router answers, files, prerendered pages), for the reactor; `None` otherwise.")
    out_line(mut r, "pub fn quick(st: bloodstro.rt.State, req: http.Request) -> Option<http.Response> $NEEDS {")
    if has_deferred { out_line(mut r, "    if st.server_island_path(req) { return .None }") }
    out_line(mut r, "    let resolved = st.router.resolve(req)")
    out_line(mut r, "    match resolved { .Answer { response } => { if response.status != 308 { return .Some(response.clone()) } }, _ => {} }")
    out_line(mut r, "    if st.fast(req) is .Some(r) { return .Some(r) }")
    out_line(mut r, "    match resolved { .Answer { response } => .Some(response), _ => .None }")
    out_line(mut r, "}")
    out_line(mut r, "")
    out_line(mut r, "pub fn handle(st: bloodstro.rt.State, mut req: http.Request) -> http.Response $NEEDS {")''')

# 2. SiteSvc layer after SiteApp
rep('''    out_line(mut m, "    }")
    out_line(mut m, "}")
    out_line(mut m, "")
    out_line(mut m, "fn run() needs {''',
'''    out_line(mut m, "    }")
    out_line(mut m, "}")
    out_line(mut m, "")
    out_line(mut m, "/// The site for the streaming server (rt/src/stream.blood): quick answers on the reactor, pages on the render task.")
    out_line(mut m, "layer SiteSvc(move st: bloodstro.rt.State): bloodstro.rt.Site $NEEDS {")
    out_line(mut m, "    fn routes(mut b: http.RouterBuilder) fails { http.RouteConflict } {")
    out_line(mut m, "        st.router.register(mut b)?")
    if srv_routes { out_line(mut m, "        $srv_ns.routes(mut b)?") }
    out_line(mut m, "    }")
    if srv_handle {
        out_line(mut m, "    fn quick(_req: http.Request) -> Option<http.Response> { .None }")
    } else if cfg.security_headers {
        out_line(mut m, "    fn quick(req: http.Request) -> Option<http.Response> { if site.routes.quick(st, req) is .Some(r) { .Some(bloodstro.rt.add_headers(r, st.sec_headers)) } else { .None } }")
    } else {
        out_line(mut m, "    fn quick(req: http.Request) -> Option<http.Response> { site.routes.quick(st, req) }")
    }
    out_line(mut m, "    fn handle(mut req: http.Request) -> http.Response {")
    if srv_handle {
        out_line(mut m, "        $srv_ns.handle(st, mut req, { mut r => $site_call })")
    } else if cfg.security_headers {
        out_line(mut m, "        bloodstro.rt.add_headers(site.routes.handle(st, mut req), st.sec_headers)")
    } else {
        out_line(mut m, "        site.routes.handle(st, mut req)")
    }
    out_line(mut m, "    }")
    out_line(mut m, "    fn late_headers() -> str { \\"$${st.server_header_lines()}$${st.sec_headers}\\" }")
    let may_stream: bool = !(mw_before || mw_after || mw_on_request || fetch_hook || srv_handle)
    out_line(mut m, "    fn can_stream() -> bool { $may_stream }")
    out_line(mut m, "    fn streams(req: http.Request) -> bool { st.streams(req) }")
    out_line(mut m, "}")
    out_line(mut m, "")
    out_line(mut m, "fn run() needs {''')

# 3. run() needs Tasks
rep('''"fn run() needs { std.sys.Net, ''', '''"fn run() needs { std.tasks.Tasks, std.sys.Net, ''')

# 4. serve vs prerender providers
rep('''    out_line(mut m, "    provide { SiteApp(st) } {")
    out_line(mut m, "        if opts.prerender {")''',
'''    out_line(mut m, "    if opts.prerender {")
    out_line(mut m, "      provide { SiteApp(st), bloodstro.rt.Stream.Off } {")''')
rep('''    out_line(mut m, "            std.sys.Stdio.eprintln(\\"prerendered $$n files into $${opts.out}\\")")
    out_line(mut m, "        } else {")
    out_line(mut m, "            let l = bloodstro.rt.inherited_listener(opts)")
    out_line(mut m, "            defer { std.sys.Net.close(move l) ?? () }")
    out_line(mut m, "            if opts.dev { std.sys.Stdio.eprintln(\\"bloodstro dev worker ready $${opts.build_id}\\") }")
    out_line(mut m, "            http.serve_on(l, bloodstro.rt.serve_options(cfg, addr), { _ => if bloodstro.rt.should_stop(opts) { .Stop } else { .Continue } })?")
    out_line(mut m, "        }")
    out_line(mut m, "    }")''',
'''    out_line(mut m, "            std.sys.Stdio.eprintln(\\"prerendered $$n files into $${opts.out}\\")")
    out_line(mut m, "      }")
    out_line(mut m, "    } else {")
    // pages run on a render task: a worker may not reach libc getenv, so the server reads the environment snapshot
    out_line(mut m, "      provide { std.sys.Env = std.sys.Env.Snapshot } {")
    out_line(mut m, "      provide { SiteSvc(st), bloodstro.rt.Stream.Live } {")
    out_line(mut m, "            let l = bloodstro.rt.inherited_listener(opts)")
    out_line(mut m, "            if opts.dev { std.sys.Stdio.eprintln(\\"bloodstro dev worker ready $${opts.build_id}\\") }")
    out_line(mut m, "            bloodstro.rt.serve_streaming(move l, cfg, addr, port, opts)")
    out_line(mut m, "      }")
    out_line(mut m, "      }")
    out_line(mut m, "    }")''')

# 5. main provides the thread pool for the render task
rep('''    out_line(mut m, "    provide { std.sys.Host, std.os.Libc } {")
    out_line(mut m, "        try {")
    out_line(mut m, "            run()?")''',
'''    out_line(mut m, "    provide { std.sys.Host, std.os.Libc, std.tasks.Tasks = std.tasks.PoolTasks } {")
    out_line(mut m, "        try {")
    out_line(mut m, "            run()?")''')
open(p, "w").write(s)
print("08-gen: applied")
