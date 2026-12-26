#!/usr/bin/env python3
"""dripstats.py <name> <frames-dir>: counts falling-drop events in frames f000..f039 (250 ms apart), writes design-<name>.webp + -still.png.
A drop = a blood-red blob 6-30 px wide, 6-40 px tall; an event = one blob tracked down >= 80 px."""
import sys, os, shutil, subprocess
from PIL import Image
name, tmp = sys.argv[1], sys.argv[2]
N = len([f for f in os.listdir(tmp) if f.endswith(".png")])
def blobs(path):
    im = Image.open(path).convert("RGB"); W, H = im.size; px = im.load()
    m = bytearray(W * H)
    for y in range(H):
        for x in range(W):
            r, g, b = px[x, y]
            if 55 < r < 215 and r > 2.2 * g + 10 and r > 2.2 * b + 10: m[y * W + x] = 1
    out = []
    for i0 in range(W * H):
        if m[i0] != 1: continue
        st = [i0]; m[i0] = 2; x1 = x2 = i0 % W; y1 = y2 = i0 // W
        while st:
            i = st.pop(); x, y = i % W, i // W
            x1 = min(x1, x); x2 = max(x2, x); y1 = min(y1, y); y2 = max(y2, y)
            for j in (i - W, i + W, i - 1 if x else -1, i + 1 if x < W - 1 else -1):
                if 0 <= j < W * H and m[j] == 1: m[j] = 2; st.append(j)
        w, h = x2 - x1 + 1, y2 - y1 + 1
        if 6 <= w <= 30 and 6 <= h <= 40: out.append(((x1 + x2) / 2, (y1 + y2) / 2, w))
    return out
tracks, prev = [], []
for k in range(N):
    cur = []
    for (x, y, w) in blobs(f"{tmp}/f{k:03d}.png"):
        best = next((t for t in prev if abs(t["p"][-1][0] - x) < 8 and 0 < y - t["p"][-1][1] < 70), None)
        if best and best not in cur: best["p"].append((x, y)); best["w"] = max(best["w"], w); cur.append(best)
        else: t = {"p": [(x, y)], "w": w, "f0": k}; tracks.append(t); cur.append(t)
    prev = cur
ev = [t for t in tracks if t["p"][-1][1] - t["p"][0][1] >= 80 and t["w"] >= 6]
print(f"{name}: falling-drop events={len(ev)} in {N/4:.0f} s", [(round(t['f0']/4, 2), int(t["p"][0][0]), int(t["p"][-1][1] - t["p"][0][1])) for t in ev])
outdir = __import__("os").path.expanduser("~/.cache/bloodstro-design/shots"); __import__("os").makedirs(outdir, exist_ok=True); out = f"{outdir}/design-{name}.webp"
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "8", "-i", f"{tmp}/f%03d.png", "-c:v", "libwebp", "-loop", "0", "-q:v", "70", out], check=True)
still = (ev[0]["f0"] + 1) if ev else 0
shutil.copy(f"{tmp}/f{still:03d}.png", f"{outdir}/design-{name}-still.png")
print(out)
