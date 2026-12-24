#!/usr/bin/env python3
"""compiler-agent: generated `build_pages` provides bloodstro.rt.Stream.Off itself (prerendering never streams), so user code
calling it (sitemap/feed endpoints) does not declare Stream. Idempotent. usage: compiler-build-pages-off.py gen.blood"""
import sys
p = sys.argv[1]
t = open(p).read()
if "build_pages_needs" in t:
    sys.exit(0)
a = '''    out_line(mut r, "pub fn build_pages(cfg: bloodstro.rt.Config) -> Vec<str> $NEEDS ${FAILS} {")
    out_line(mut r, "    try {")
    out_line(mut r, "        prerender_paths(cfg)?")
'''
b = '''    // Stream.Off is provided here: the row has every effect of NEEDS but `bloodstro.rt.Stream`
    let build_pages_needs = NEEDS.replace(", bloodstro.rt.Stream }", " }")
    out_line(mut r, "pub fn build_pages(cfg: bloodstro.rt.Config) -> Vec<str> $build_pages_needs ${FAILS} {")
    out_line(mut r, "    try {")
    out_line(mut r, "        provide { bloodstro.rt.Stream.Off } { prerender_paths(cfg)? }")
'''
assert a in t
open(p, "w").write(t.replace(a, b))
