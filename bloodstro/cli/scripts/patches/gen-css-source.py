#!/usr/bin/env python3
"""gen.blood hook for Tailwind (round 5 build): stylesheet imports go through `css_source` (cli/src/tailwind.blood),
which compiles a file containing `@import "tailwindcss"` with the standalone binary and returns other CSS unchanged.
Idempotent. usage: gen-css-source.py <cli/src dir>"""
import os, sys
p = os.path.join(sys.argv[1], "gen.blood")
s = open(p).read()
if "css_source(root" in s:
    print("gen.blood already uses css_source"); sys.exit(0)
old = '        if target.ends_with(".css") { css.push(minify_css(text)) } \n'
if old not in s:
    old = old.replace(" \n", "\n")
if old not in s:
    sys.exit("gen.blood: side_effect_imports css line not found")
new = '''        if target.ends_with(".css") {
            // Tailwind (`@import "tailwindcss"`) is compiled by the standalone binary first (cli/src/tailwind.blood)
            let cs = css_source(root, target, phys(root, target), text)
            if !cs.1.is_empty() { errors.push(CompileError { file: target.clone(), line: 1, col: 1, message: cs.1.clone() }) }
            css.push(minify_css(cs.0))
        }
'''
s = s.replace(old, new, 1)
# css_source needs Env and Process: widen side_effect_imports' needs
sig = "fn side_effect_imports(root: str, u: Unit, mut css: Vec<str>, mut js: Vec<str>, mut errors: Vec<CompileError>) needs { std.sys.Fs }"
if sig in s:
    s = s.replace(sig, sig.replace("needs { std.sys.Fs }", "needs { std.sys.Fs, std.sys.Env, std.sys.Process }"))
open(p, "w").write(s)
print("gen.blood: css_source hook applied")
