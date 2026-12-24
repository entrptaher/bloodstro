#!/usr/bin/env python3
"""Reads bench/results/{astro,bloodstro}-{static,ssr}.json and writes src/data/bench.json into both sites
(identical bytes). Both sites render this file at build time; numbers are never typed by hand.
Every row is lower-is-better; bar width = value / larger of the two."""
import json, os, pathlib
root = pathlib.Path(__file__).resolve().parents[2]
R = root / "bench/results"
L = {n: json.load(open(R / f"{n}.json")) for n in ("astro-static", "astro-ssr", "bloodstro-static", "bloodstro-ssr")}
def num(v, unit):
    if unit == "ms" and v < 10: s = f"{v:.2f}"
    elif v >= 100: s = f"{v:.0f}"
    elif v >= 10: s = f"{v:.1f}"
    else: s = f"{v:.2f}".rstrip("0").rstrip(".") if v >= 1 else f"{v:.2f}"
    return f"{s} {unit}"
def verdict(a, b, unit):
    """a = Astro, b = Bloodstro, lower is better. Returns (text, bloodstro_wins)."""
    lo, hi = min(a, b) or 1e-9, max(a, b)
    r = hi / lo
    n = f"{r:.0f}" if r >= 10 else f"{r:.1f}".rstrip("0").rstrip(".")
    word = "faster" if unit in ("s", "ms") else ("fewer" if unit == "files" else "smaller")
    if r < 1.05: return "about equal", True
    return (f"{n}\u00d7 {word}", True) if b < a else (f"Astro {n}\u00d7 {word}", False)
def row(name, a, b, unit):
    m = max(a, b) or 1
    v, win = verdict(a, b, unit)
    return {"name": name, "verdict": v, "win": win, "blood": num(b, unit), "astro": num(a, unit),
            "blood_pct": max(2, round(100 * b / m)), "astro_pct": max(2, round(100 * a / m))}
def g(site, path):
    x = L[site]
    for k in path: x = x[k]
    return x
def pair(path, unit, scale=1.0, sites=("static", "static")):
    return g("astro-" + sites[0], path) * scale, g("bloodstro-" + sites[1], path) * scale
rows = lambda *a: [row(n, *pair(p, u, s, st), u) if False else row(n, *pair(p, u, s, st), u) for n, p, u, s, st in a]
S, V = ("static", "static"), ("ssr", "ssr")
tabs = [
 {"id": "build", "label": "build", "rows": rows(
   ("cold build", ["build","cold","median_s"], "s", 1, S),
   ("rebuild, nothing changed", ["build","warm_nochange","median_s"], "s", 1, S),
   ("rebuild after one post edit", ["build","rebuild_one_post_edit","median_s"], "s", 1, S))},
 {"id": "ssr", "label": "ssr", "rows": rows(
   ("time to ready", ["serve","server","start_to_ready_s"], "s", 1, V),
   ("first byte, median", ["serve","server","ttfb_ms","/","median"], "ms", 1, V),
   ("latency under load, median", ["serve","server","load","/","latency_ms","50"], "ms", 1, V))},
 {"id": "memory", "label": "memory", "rows": rows(
   ("server idle", ["serve","server","rss_mb_after_idle_start"], "MB", 1, V),
   ("server under load", ["serve","server","load","/","rss_peak_mb_during_load"], "MB", 1, V),
   ("cold build peak", ["build","cold_peak_rss_kb"], "MB", 1/1024, S))},
 {"id": "deploy", "label": "deploy", "rows": rows(
   ("static site folder", ["size","deploy_bytes"], "KB", 1/1024, S),
   ("server deploy folder", ["size","deploy_bytes"], "MB", 1/1048576, V),
   ("files to ship, static", ["size","deploy_files"], "files", 1, S))},
]
import datetime
day = datetime.date.fromtimestamp(max((R / f"{n}.json").stat().st_mtime for n in L)).isoformat()
runs = g("bloodstro-static", ["build", "cold", "runs"])
NOTES = {
 "build": f"static build, median of {runs} runs per row, both sites built on this machine with the same disk cache state. Measured {day}.",
 "ssr": f"server start, then one-route requests (median of repeated requests) and a fixed-concurrency load run. Measured {day}.",
 "memory": f"resident set size read from the OS: idle after start, peak during the load run, peak during a cold build. Measured {day}.",
 "deploy": f"bytes and file count of the folder you upload, static and server builds. Measured {day}.",
}
for t in tabs: t["note"] = NOTES[t["id"]]
out = json.dumps({"title": "Bloodstro against Astro 7.5.3 on this same site, lower is better.", "tabs": tabs}, indent=1) + "\n"
for site in ("bloodstro-demo", "astro-compare"):
    p = pathlib.Path(os.environ.get("BENCH_ROOT", root)) / site / "src/data/bench.json"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(out)
print(out)
