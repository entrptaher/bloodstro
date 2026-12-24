#!/usr/bin/env python3
"""results/final.json -> results/bench.json (the demo's home bench and the lead's card, same schema as
design/site/gen-bench.py writes: {"title", "tabs": [{"id", "label", "rows": [{name, verdict, win, blood, astro,
blood_pct, astro_pct}], "note"}]}) and results/bench.md (one table, every number with its unit and the run count).
Every row is lower-is-better. A row whose measurement is missing is left out and listed under "missing".
usage: export.py [--write-demo]   (--write-demo also copies bench.json to both sites' src/data/bench.json)"""
import datetime, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
R = json.load(open(f'{HERE}/results/final.json'))
S = R.get('sites', {})
MISSING = []


def g(site, *path):
    x = S.get(site)
    for k in path:
        if not isinstance(x, dict) or k not in x:
            return None
        x = x[k]
    return x


def num(v, unit):
    if unit == "ms" and v < 10:
        s = f"{v:.2f}"
    elif v >= 100:
        s = f"{v:.0f}"
    elif v >= 10:
        s = f"{v:.1f}"
    else:
        s = f"{v:.2f}".rstrip("0").rstrip(".") if v >= 1 else f"{v:.2f}"
    return f"{s} {unit}"


def verdict(a, b, unit):
    lo, hi = min(a, b) or 1e-9, max(a, b)
    r = hi / lo
    n = f"{r:.0f}" if r >= 10 else f"{r:.1f}".rstrip("0").rstrip(".")
    word = "faster" if unit in ("s", "ms") else ("fewer" if unit == "files" else "smaller")
    if r < 1.05:
        return "about equal", True
    return (f"{n}\u00d7 {word}", True) if b < a else (f"Astro {n}\u00d7 {word}", False)


def row(name, a, b, unit, scale=1.0):
    if a is None or b is None:
        MISSING.append(name)
        return None
    a, b = a * scale, b * scale
    m = max(a, b) or 1
    v, win = verdict(a, b, unit)
    return {"name": name, "verdict": v, "win": win, "blood": num(b, unit), "astro": num(a, unit),
            "blood_pct": max(2, round(100 * b / m)), "astro_pct": max(2, round(100 * a / m))}


def both(*path):
    return g('astro', *path), g('bloodstro', *path)


def med(x, k='median'):
    return x.get(k) if isinstance(x, dict) else None


def bstat(kind, field, k='median'):
    return med(g('astro', 'build', 'static', kind, field), k), med(g('bloodstro', 'build', 'static', kind, field), k)


SSR = ('ssr', 'variants', 'ssr-3cores')
NGINX = ('static', 'variants', 'nginx')


def weight(page, typ):
    out = []
    for site in ('astro', 'bloodstro'):
        p = g(site, *NGINX, 'weight', 'pages', page)
        if not p:
            out.append(None)
        elif typ == 'total':
            out.append(sum(t.get('transfer', 0) for t in p.get('byType', {}).values()))
        else:
            out.append(p.get('byType', {}).get(typ, {}).get('transfer', 0))
    return out


def tab(id_, label, rows, note):
    rows = [r for r in rows if r]
    return {"id": id_, "label": label, "rows": rows, "note": note} if rows else None


runs = len(g('bloodstro', 'build', 'static', 'cold', 'runs') or [])
loadruns = len((g('bloodstro', *SSR, 'load', 'single:/', 'wrk') or {}).get('runs', []))
day = datetime.date.fromtimestamp(os.path.getmtime(f'{HERE}/results/final.json')).isoformat()
pages = sorted({p for site in ('astro', 'bloodstro') for p in (g(site, *NGINX, 'weight', 'pages') or {})})
tabs = [
    tab("build", "build", [
        row("cold build", *bstat('cold', 's'), "s"),
        row("cold build, CPU", *bstat('cold', 'cpu_s'), "s"),
        row("rebuild, nothing changed", *bstat('warm', 's'), "s"),
        row("rebuild after one post edit", *bstat('edit_one_post', 's'), "s"),
        row("rebuild after one post edit, CPU", *bstat('edit_one_post', 'cpu_s'), "s"),
    ], f"static build, median of {runs} runs per row (wall and user+sys CPU), both sites built from the same clean checkout on this machine. Measured {day}."),
    tab("ssr", "ssr", [
        row("time to ready", *both(*SSR, 'start_to_ready_s'), "s"),
        row("first byte, median", med(g('astro', *SSR, 'ttfb_ms'), 'p50'), med(g('bloodstro', *SSR, 'ttfb_ms'), 'p50'), "ms"),
        row("first byte, p95", med(g('astro', *SSR, 'ttfb_ms'), 'p95'), med(g('bloodstro', *SSR, 'ttfb_ms'), 'p95'), "ms"),
        row("latency under load, median", med(g('astro', *SSR, 'load', 'single:/', 'wrk', 'p50_ms')), med(g('bloodstro', *SSR, 'load', 'single:/', 'wrk', 'p50_ms')), "ms"),
        row("latency under load, p99", med(g('astro', *SSR, 'load', 'single:/', 'wrk', 'p99_ms')), med(g('bloodstro', *SSR, 'load', 'single:/', 'wrk', 'p99_ms')), "ms"),
    ], f"server start, then 100 one-route requests (first byte) and {loadruns} fixed-concurrency load runs (wrk, 64 connections, server on 3 cores). Measured {day}."),
    tab("memory", "memory", [
        row("server idle", *both(*SSR, 'rss_idle_mb'), "MB"),
        row("server under load", med(g('astro', *SSR, 'load', 'single:/', 'wrk', 'rss_peak_mb')), med(g('bloodstro', *SSR, 'load', 'single:/', 'wrk', 'rss_peak_mb')), "MB"),
        row("cold build peak", *bstat('cold', 'peak_rss_mb'), "MB"),
    ], f"resident set size read from the OS: idle after start, peak during the load run, peak during a cold build. Measured {day}."),
    tab("deploy", "deploy", [
        row("static site folder", *both('static', 'size', 'bytes'), "KB", 1 / 1024),
        row("static site folder, no precompressed copies", *both('static', 'size', 'bytes_without_precompressed'), "KB", 1 / 1024),
        row("server deploy folder", *both('ssr', 'size', 'bytes'), "MB", 1 / 1048576),
        row("files to ship, static", *both('static', 'size', 'files'), "files"),
    ], f"bytes and file count of the folder you upload; Bloodstro also writes .gz and .br copies of each text file, the second row leaves them out. Measured {day}."),
    tab("weight", "page weight", [r for p in pages for r in (
        row(f"{p}: total transferred", *weight(p, 'total'), "KB", 1 / 1024),
        row(f"{p}: HTML", *weight(p, 'html'), "KB", 1 / 1024),
        row(f"{p}: CSS", *weight(p, 'css'), "KB", 1 / 1024),
        row(f"{p}: JS", *weight(p, 'js'), "KB", 1 / 1024),
        row(f"{p}: wasm", *weight(p, 'wasm'), "KB", 1 / 1024),
    ) if not (r and r["blood"].startswith("0 ") and r["astro"].startswith("0 "))], f"bytes transferred by headless Chromium per page (nginx serving each static build with the same config, compression on). Measured {day}."),
]
out = {"title": "Bloodstro against Astro 7.5.3 on this same site, lower is better.", "tabs": [t for t in tabs if t],
       "measured": day, "failures": R.get('failures', []), "missing": MISSING}
json.dump(out, open(f'{HERE}/results/bench.json', 'w'), indent=1)

M = R.get('machine', {})
md = [f"# Benchmark results ({day})", "", f"Machine: {M.get('cpu_model', '?')}, {M.get('cpus', '?')} vCPU, {M.get('os', '')}; "
      f"Bloodstro {M.get('bloodstro_git', '?')}, Astro {M.get('astro', '?')}; load at start {M.get('loadavg_at_start', '?').split(' ')[0]}", ""]
if R.get('failures'):
    md += ["**Correctness failures:** " + "; ".join(R['failures']), ""]
for t in out['tabs']:
    md += [f"## {t['label']}", "", "| row | Bloodstro | Astro | verdict |", "|---|---|---|---|"]
    md += [f"| {r['name']} | {r['blood']} | {r['astro']} | {r['verdict']} |" for r in t['rows']]
    md += ["", t['note'], ""]
if MISSING:
    md += ["Missing (not measured in this run): " + ", ".join(MISSING), ""]
open(f'{HERE}/results/bench.md', 'w').write("\n".join(md))
print(f"wrote results/bench.json ({sum(len(t['rows']) for t in out['tabs'])} rows) and results/bench.md; missing: {len(MISSING)}")
if '--write-demo' in sys.argv:
    for d in ('bloodstro-demo', 'astro-compare'):
        shutil.copy2(f'{HERE}/results/bench.json', f'{ROOT}/{d}/src/data/bench.json')
    print("copied to bloodstro-demo/src/data/bench.json and astro-compare/src/data/bench.json")
