#!/usr/bin/env python3
"""rt-agent patch for cli/src/gen.blood (owner: compiler-agent): static redirect pages like Astro's.
Prerendering calls `bloodstro.rt.prerender_all_with(cfg, ...)`, so redirect pages carry Astro's absolute canonical
(`site`), 302 delay, directory-form "from" path and compressHTML form (rt/src/prerender.blood redirect_page).
usage: 06-gen-redirect-pages.py <path to gen.blood>. Idempotent."""
import sys
p = sys.argv[1]
t = open(p).read()
if "prerender_all_with" in t:
    print("already applied"); sys.exit(0)

def rep(old, new):
    global t
    assert t.count(old) == 1, "anchor not found once: %r" % old[:80]
    t = t.replace(old, new)

rep('''bloodstro.rt.prerender_all(cfg.base, opts.out, paths)?''', '''bloodstro.rt.prerender_all_with(cfg, opts.out, paths)?''')
open(p, "w").write(t)
print("applied")
