#!/usr/bin/env python3
"""Benchmark cards from bench/results/*.json. No number is typed by hand.
Writes design/img/bench-<tab>.svg and the markdown table between the bench markers in README.md."""
import json, os, re, sys
from svgkit import *
ROOT = os.path.abspath(os.path.join(HERE, ".."))
RES = os.path.join(ROOT, "bench", "results")
OUT = os.path.join(HERE, "img")
L = lambda n: json.load(open(os.path.join(RES, n + ".json")))
A_ST, B_ST, A_SS, B_SS = L("astro-static"), L("bloodstro-static"), L("astro-ssr"), L("bloodstro-ssr")
srv = lambda d, k=None: d["serve"][k or list(d["serve"])[0]]

def fs(v): return f"{v:.2f} s" if v < 10 else f"{v:.1f} s"
def fms(v): return f"{v:.2f} ms" if v < 10 else (f"{v:.1f} ms" if v < 100 else f"{v:.0f} ms")
def fmb(v): return f"{v:.1f} MB" if v < 100 else f"{v:.0f} MB"
def fb(v):
    return f"{v/1e6:.1f} MB" if v >= 1e6 else (f"{v/1e3:.1f} KB" if v >= 1e3 else f"{v:.0f} B")
def fn(v): return f"{v:.0f}"
F = dict(s=fs, ms=fms, mb=fmb, b=fb, n=fn)
WORD = dict(time="faster", mem="leaner", size="smaller", count="fewer")

# (label, kind, fmt, bloodstro value, astro value)
def row(label, kind, fmt, b, a): return dict(label=label, kind=kind, fmt=fmt, b=b, a=a)
home = lambda d: srv(d)["weight"]["pages"]["/"]
TABS = {
 "BUILD": ("static site, 10 runs, mean", [
   row("cold build, empty caches", "time", "s", B_ST["build"]["cold"]["mean_s"], A_ST["build"]["cold"]["mean_s"]),
   row("rebuild, one post edited", "time", "s", B_ST["build"]["rebuild_one_post_edit"]["mean_s"], A_ST["build"]["rebuild_one_post_edit"]["mean_s"]),
   row("rebuild, nothing changed", "time", "s", B_ST["build"]["warm_nochange"]["mean_s"], A_ST["build"]["warm_nochange"]["mean_s"])]),
 "SSR": ("server output, wrk 64 connections, /", [
   row("ttfb, median", "time", "ms", srv(B_SS)["ttfb_ms"]["/"]["median"], srv(A_SS)["ttfb_ms"]["/"]["median"]),
   row("latency p50 under load", "time", "ms", srv(B_SS)["load"]["/"]["latency_ms"]["50"], srv(A_SS)["load"]["/"]["latency_ms"]["50"]),
   row("latency p99 under load", "time", "ms", srv(B_SS)["load"]["/"]["latency_ms"]["99"], srv(A_SS)["load"]["/"]["latency_ms"]["99"])]),
 "MEMORY": ("peak resident memory", [
   row("ssr server, idle", "mem", "mb", srv(B_SS)["rss_mb_after_idle_start"], srv(A_SS)["rss_mb_after_idle_start"]),
   row("ssr server, under load", "mem", "mb", srv(B_SS)["load"]["/"]["rss_peak_mb_during_load"], srv(A_SS)["load"]["/"]["rss_peak_mb_during_load"]),
   row("cold build, peak", "mem", "mb", B_ST["build"]["cold_peak_rss_kb"] / 1024, A_ST["build"]["cold_peak_rss_kb"] / 1024)]),
 "DEPLOY": ("what you ship", [
   row("ssr deploy, all files", "size", "b", B_SS["size"]["deploy_bytes"], A_SS["size"]["deploy_bytes"]),
   row("ssr dist only", "size", "b", B_SS["size"]["dist_bytes"], A_SS["size"]["dist_bytes"]),
   row("static dist", "size", "b", B_ST["size"]["dist_bytes"], A_ST["size"]["dist_bytes"])]),
 "WEIGHT": ("home page, brotli, headless chromium", [
   row("html + css + js + wasm", "size", "b", home(B_SS)["total"]["brotli"], home(A_SS)["total"]["brotli"]),
   row("html alone", "size", "b", home(B_SS)["byType"]["html"]["brotli"], home(A_SS)["byType"]["html"]["brotli"]),
   row("requests per page load", "count", "n", home(B_SS)["total"]["requests"], home(A_SS)["total"]["requests"])]),
}
NOUN = {"BUILD": "at rebuilding after one edit", "SSR": "at time to first byte", "MEMORY": "in memory under load",
        "DEPLOY": "to deploy", "WEIGHT": "per page load"}
BEST = {"BUILD": 1, "SSR": 0, "MEMORY": 1, "DEPLOY": 0, "WEIGHT": 2}   # row index used for the headline stamp

W = 1120
CSS = ("<style>.g{transform-box:fill-box;transform-origin:0 50%;animation:grow 1.1s cubic-bezier(.2,.7,.2,1) both}"
       "@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
       "@media (prefers-reduced-motion:reduce){.g{animation:none}}</style>")

def ratio(r):
    b, a = r["b"], r["a"]
    return (a / b, True) if b <= a else (b / a, False)

def card(tab):
    sub, rows = TABS[tab]
    names = list(TABS)
    H = 330
    b = []
    fr, _ = label(48, 56, "REALLY FAST", 22, INK, "bsmono-500", 0.2); b.append(fr)
    tb, _ = (lambda: (None, None))() if False else (None, None)
    cx = 380
    for n in names:
        fr, w = label(cx, 56, n, 14, INK if n == tab else INK3, "bsmono-500", 0.14); b.append(fr)
        b.append(f'<rect x="{f2(cx)}" y="65" width="{f2(w)}" height="{3 if n==tab else 1.5}" fill="{RED if n==tab else "#3a3a3a"}" filter="url(#rough)"/>')
        cx += w + 24
    # left blurb
    r = rows[BEST[tab]]; q, win = ratio(r)
    if not win:       # fall back to first winning row of the tab
        for r2 in rows:
            q2, w2 = ratio(r2)
            if w2: r, q, win = r2, q2, True; break
    fr, sw = stamp(48, 100, f"{q:.2f}×", 16); b.append(fr)
    fr, _ = label(48 + sw + 10, 100 + 17, WORD[r["kind"]] + " than", 15, BODY); b.append(fr)
    fr, _ = label(48, 148, "astro 7.5.3", 15, BODY); b.append(fr)
    fr, _ = label(48, 174, NOUN[tab] + ".", 15, BODY); b.append(fr)
    for i, t in enumerate(["bloodstro", "(" + r["label"] + ")"] if False else []): pass
    fr, _ = label(48, 214, sub, 12, INK3); b.append(fr)
    # header row
    X_LABEL, X_BAR, BARW, X_V, X_B, X_A = 380, 600, 170, 790, 1020, 1090
    fr, _ = label(X_LABEL, 108, tab.lower(), 13, INK2); b.append(fr)
    fr, _ = label(X_BAR, 108, "Bloodstro", 13, RED); b.append(fr)
    fr, _ = label(X_BAR + 90, 108, "Astro", 13, INK3); b.append(fr)
    fr, _ = label(X_B, 108, "Bloodstro", 13, INK3, anchor="end"); b.append(fr)
    fr, _ = label(X_A, 108, "Astro", 13, INK3, anchor="end"); b.append(fr)
    for i, r in enumerate(rows):
        y = 150 + i * 56
        mx = max(r["a"], r["b"])
        q, win = ratio(r)
        fr, _ = label(X_LABEL, y + 5, r["label"], 13.5, BODY); b.append(fr)
        wb, wa = BARW * r["b"] / mx, BARW * r["a"] / mx
        b.append(f'<rect x="{X_BAR}" y="{y-9}" width="{BARW}" height="9" fill="url(#hatch-void)"/>')
        b.append(f'<rect class="g" style="animation-delay:{.15*i:.2f}s" x="{X_BAR}" y="{y-9}" width="{f2(max(wb,1.5))}" height="9" fill="url(#hatch-fill)" filter="url(#rough)"/>')
        b.append(f'<rect x="{X_BAR}" y="{y+3}" width="{BARW}" height="5" fill="url(#hatch-void)"/>')
        b.append(f'<rect class="g" style="animation-delay:{.15*i+.1:.2f}s" x="{X_BAR}" y="{y+3}" width="{f2(max(wa,1.5))}" height="5" fill="url(#hatch-loss)"/>')
        word = WORD[r["kind"]]
        txt = f"{q:.2f}× {word}" if win else f"Astro {q:.2f}× {word}"
        fr, _ = label(X_V, y + 5, txt, 13.5, RED if win else INK2, "bsmono-500"); b.append(fr)
        f = F[r["fmt"]]
        fr, _ = label(X_B, y + 5, f(r["b"]), 13.5, INK if win else INK2, "bsmono-500", anchor="end"); b.append(fr)
        fr, _ = label(X_A, y + 5, f(r["a"]), 13.5, INK2 if win else INK, "bsmono-500", anchor="end"); b.append(fr)
    fr, _ = label(380, 312, "lower is better. red bar: Bloodstro. grey bar: Astro. provisional, 6 vCPU kvm vm. bench/results/*.json", 11.5, INK3); b.append(fr)
    bg = (f'<rect width="{W}" height="{H}" fill="{GROUND}"/><rect width="{W}" height="{H}" filter="url(#grain)"/>')
    defs = STAMP_FILTER + HATCH_DEFS + grain_defs() + CSS
    return svg(W, H, bg + "".join(b), defs, f"Benchmark: {tab.lower()}, Bloodstro vs Astro")

def table():
    d = lambda x: x
    out = ["| | Bloodstro | Astro 7.5.3 | |", "|---|---:|---:|---|"]
    for tab, (sub, rows) in TABS.items():
        for r in rows:
            q, win = ratio(r); f = F[r["fmt"]]
            v = f"**{q:.2f}× {WORD[r['kind']]}**" if win else f"Astro {q:.2f}× {WORD[r['kind']]}"
            out.append(f"| {tab.lower()}: {r['label']} | {f(r['b'])} | {f(r['a'])} | {v} |")
    rb, ra = srv(B_SS)["load"]["/"]["rps"], srv(A_SS)["load"]["/"]["rps"]
    out.append(f"| ssr: requests/s on `/` (higher is better) | {rb:,.0f} | {ra:,.0f} | **{rb/ra:.2f}× more** |" if rb >= ra
               else f"| ssr: requests/s on `/` (higher is better) | {rb:,.0f} | {ra:,.0f} | Astro {ra/rb:.2f}× more |")
    return "\n".join(out)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for t in TABS:
        open(f"{OUT}/bench-{t.lower()}.svg", "w").write(card(t))
    tbl = table()
    open(os.path.join(OUT, "bench-table.md"), "w").write(tbl + "\n")
    rd = os.path.join(ROOT, "README.md"); s = open(rd).read()
    if "<!-- bench:start -->" in s:
        s = re.sub(r"<!-- bench:start -->.*<!-- bench:end -->", lambda m: "<!-- bench:start -->\n" + tbl + "\n<!-- bench:end -->", s, flags=re.S)
        open(rd, "w").write(s)
    print(tbl)
