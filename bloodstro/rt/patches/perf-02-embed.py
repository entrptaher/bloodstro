#!/usr/bin/env python3
"""perf-agent: a server started from a `--compile` executable serves the archive appended to itself (rt/src/embed.blood)
instead of reading the client directory. usage: python3 perf-02-embed.py <rt/src dir>   (idempotent)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "server.blood"
s = p.read_text()
old = """    let opts = given.with_default_client()
    let store = if opts.prerender { Store.empty() } else { Store.load_in(opts.client, cfg.build_assets)? }
"""
new = """    // `bloodstro build --compile`: the client directory is appended to this executable (embed.blood)
    let emb: Option<Store> = if given.prerender || given.dev { .None } else { embedded_store() }
    let g = given.clone()
    if emb is .Some(_) && cfg.output == .Static { g.static_only = true }
    let opts = g.with_default_client()
    let store = if opts.prerender { Store.empty() } else if emb is .Some(es) { es.clone() } else { Store.load_in(opts.client, cfg.build_assets)? }
"""
if "embedded_store()" in s: print("already applied"); sys.exit(0)
assert old in s, "pattern not found"
p.write_text(s.replace(old, new)); print("applied")
