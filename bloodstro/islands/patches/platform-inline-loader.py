#!/usr/bin/env python3
"""Inlines the islands loader into the pages that have islands (one request less per page). Idempotent.
usage: platform-inline-loader.py <cli/src dir>   (gen.blood: island_manifest() calls Manifest.with_inline_loader)"""
import os, sys
path = os.path.join(sys.argv[1], "gen.blood")
s = open(path).read()
if "with_inline_loader" in s:
    print("gen.blood already inlines the loader"); sys.exit(0)
old = '''    out_line(mut r, "    let m = bloodstro.islands.Manifest.new(${blood_str("$abase$loader_url")})")\n'''
assert old in s, "anchor not found"
new = old + '''    // the loader (islands/assets/bloodstro-islands.min.js, about 4 KB raw / 1.8 KB br) goes inline: one request less per page
    let loader_js = try { std.sys.Fs.read_text(std.path.join(fw, "islands/assets/bloodstro-islands.min.js"))? } catch { _ => "" }
    if !loader_js.is_empty() { out_line(mut r, "    m.with_inline_loader(${blood_str(loader_js.trim_end().clone())})") }
'''
s = s.replace(old, new, 1)
open(path, "w").write(s)
print("gen.blood: loader inlined")
