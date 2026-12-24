#!/usr/bin/env python3
"""compiler-agent: a dev-subset that names no existing page is ignored (full generation). Idempotent."""
import sys
p = sys.argv[1]
t = open(p).read()
if "subset_hit" in t:
    sys.exit(0)
a = "    if subset.len() > 0 {\n        let sub_pages: Vec<PageFile> = []"
assert t.count(a) == 1
t = t.replace(a, '''    let subset_hit = false
    for pg in pages { if subset.contains(pg.pattern) { subset_hit = true } }
    if !subset_hit { subset = [] }
''' + a)
open(p, "w").write(t)
