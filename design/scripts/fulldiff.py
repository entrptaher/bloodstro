#!/usr/bin/env python3
# usage: fulldiff.py <tagA> <tagB> <w>: per page pixel diff (fuzz 13) between two fullset.py runs
import sys, os
from PIL import Image, ImageChops
a, b, w = sys.argv[1:4]; A = os.path.expanduser(f"~/.cache/bs-design/full/{a}/{w}"); B = os.path.expanduser(f"~/.cache/bs-design/full/{b}/{w}")
worst = 0
for f in sorted(os.listdir(A)):
    x = Image.open(f"{A}/{f}").convert("RGB"); y = Image.open(f"{B}/{f}").convert("RGB")
    if x.size != y.size: print(f"{f:34s} SIZE {x.size} vs {y.size}"); worst = 100; continue
    d = ImageChops.difference(x, y).convert("L").point(lambda v: 255 if v > 13 else 0)
    n = sum(1 for v in d.get_flattened_data() if v) if hasattr(d, "get_flattened_data") else sum(1 for v in d.getdata() if v)
    pct = 100 * n / (x.width * x.height); worst = max(worst, pct)
    if pct > 0: print(f"{f:34s} {pct:.3f}% {d.getbbox()}")
print("worst %.3f%%" % worst)
