#!/usr/bin/env python3
"""rt-agent patch for cli/src/post.blood (owner: build-agent): Astro writes redirect pages from redirectTemplate with only
the newlines removed (compressHTML) and never runs its HTML minifier over them, so `minify_html_dir` must leave them
alone (today it collapses the `<body>\\t<a` whitespace Astro keeps). usage: 07-post-skip-redirects.py <path to post.blood>."""
import sys
p = sys.argv[1]
t = open(p).read()
if "Redirecting to: " in t:
    print("already applied"); sys.exit(0)
old = '''        let m = minify_keeping_comments(text.clone())
'''
assert t.count(old) == 1, "anchor"
t = t.replace(old, '''        // redirect pages are written as Astro's redirectTemplate (compressHTML applied already)
        if text.starts_with("<!doctype html><title>Redirecting to: ") || text.starts_with("<!doctype html>\\n<title>Redirecting to: ") { continue }
        let m = minify_keeping_comments(text.clone())
''')
open(p, "w").write(t)
print("applied")
