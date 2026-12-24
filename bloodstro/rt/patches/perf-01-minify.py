#!/usr/bin/env python3
"""perf-agent: finish_html minifies every on-demand page with the byte-scanning minifier (same bytes as minify_with;
rt/src/fastpath_tests.blood proves it). usage: python3 perf-01-minify.py <rt/src dir>   (idempotent)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "server.blood"
s = p.read_text()
old = "bloodstro.rt.minify.minify_with(doc, bloodstro.rt.minify.Options { remove_comments: false })"
new = "bloodstro.rt.fastpath.minify_fast(doc, false)"
if new in s: print("already applied"); sys.exit(0)
assert old in s, "pattern not found"
p.write_text(s.replace(old, new)); print("applied")
