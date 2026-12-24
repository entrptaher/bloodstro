import sys
from PIL import Image, ImageChops
a, b = [Image.open(p).convert("RGB") for p in sys.argv[1:3]]
d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 13 else 0)  # ~5% fuzz
n = sum(1 for v in d.get_flattened_data() if v) if hasattr(d, "get_flattened_data") else sum(1 for v in d.getdata() if v)
print("AE=%d of %d px (%.1f%%)" % (n, a.width * a.height, 100.0 * n / (a.width * a.height)))
if len(sys.argv) > 3:
    import json
    json.dump(dict(ae=n, total=a.width * a.height), open(sys.argv[3], "w"))
