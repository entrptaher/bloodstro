#!/usr/bin/env python3
"""perf-agent: zero runtime minify for generated pages. The template text of a .bstro page is already compressed when the page is
generated (codegen.blood `compress_text`, Astro's compressHTML: whitespace runs become one space, whitespace-only text with a newline
disappears, <pre>/<textarea> kept), so the generated route sets `ctx.minify = false` and `finish_html` no longer minifies the whole
document per request. Expression output (rendered Markdown, set:html) and <script>/<style> bodies stay as rendered, like Astro.
Patches cli/src/gen.blood (fast lane, RESUME.md). usage: python3 perf-08-no-runtime-minify.py <bloodstro dir>   (idempotent)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "cli/src/gen.blood"
s = p.read_text()
mark = "ctx.minify = false"
if mark in s: print("already applied"); sys.exit(0)
old = '''        out_line(mut r, "    ctx.head.push(st.heads[$pi])")\n'''
new = old + '''        // template text is compressed at generation (codegen compress_text, like Astro's compressHTML): no per-request minify pass
        out_line(mut r, "    ctx.minify = false")\n'''
assert s.count(old) == 1, "gen.blood pattern not found or ambiguous"
p.write_text(s.replace(old, new)); print("applied")
