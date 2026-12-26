import os
#!/usr/bin/env python3
"""cssneeds.py <usage.json>: which split buckets (design/split_css.py) each page needs, grouped."""
import json, sys, collections
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "split_css.py")).read().replace("\nmain()\n", "\n")
ns = {"__file__": os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "split_css.py")}; exec(compile(src, "split_css", "exec"), ns)
d = json.load(open(sys.argv[1]))
by = collections.defaultdict(list)
for u, sels in d["pages"].items():
    bs = sorted({ns["bucket"](x.split("|", 1)[1]) for x in sels} - {"global"})
    by[str(bs)].append(u)
for k, v in sorted(by.items()): print(k, len(v), v)
