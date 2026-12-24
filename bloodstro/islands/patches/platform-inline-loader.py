#!/usr/bin/env python3
"""Inlines the islands loader into the pages that have islands (one request less per page), each page keeping only the
ops its islands can emit (cli/src/islandops.blood, islands/src/manifest.blood loader_for). Idempotent.
usage: platform-inline-loader.py <cli/src dir>   (gen.blood: island_manifest())"""
import os, sys
path = os.path.join(sys.argv[1], "gen.blood")
s = open(path).read()
if "loader_parts_lines(root, fw)" in s:
    print("gen.blood already inlines the loader per page"); sys.exit(0)
anchor = '''    out_line(mut r, "    let m = bloodstro.islands.Manifest.new(${blood_str("$abase$loader_url")})")\n'''
assert anchor in s, "anchor not found"
# an earlier version of this patch inlined the whole loader: replace it
old_block_start = "    // the loader (islands/assets/bloodstro-islands.min.js"
if old_block_start in s:
    a = s.index(old_block_start)
    b = s.index("\n", s.index("with_inline_loader", a)) + 1
    s = s[:a] + s[b:]
new = anchor + '''    // the loader goes inline (one request less per page), with only the ops the page's islands can emit
    for l in loader_parts_lines(root, fw) { out_line(mut r, l) }
'''
s = s.replace(anchor, new, 1)
open(path, "w").write(s)
print("gen.blood: loader inlined per page")
