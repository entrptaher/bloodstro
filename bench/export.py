#!/usr/bin/env python3
"""results/final.json -> results/bench.json (the demo's home bench and the home benchmark card, same schema as
design/site/gen-bench.py writes: {"title", "tabs": [{"id", "label", "rows": [{name, verdict, win, blood, astro,
blood_pct, astro_pct}], "note"}]}) and results/bench.md (one table, every number with its unit and the run count).
Every row is lower-is-better. A row whose measurement is missing is left out and listed under "missing".
TRACK=tuned (env) reads results/final-tuned.json (Bloodstro against the tuned Astro deployments of astro_tuned.py, serving rows only) and writes
results/bench-tuned.json + results/bench-tuned.md; the default track 'stock' is Bloodstro against Astro on Node and every competitor variant.
In each track the Astro column is the best Astro per row.
usage: export.py [--write-demo]   (--write-demo also copies bench.json to both sites' src/data/bench.json)"""
import datetime, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TRACK = os.environ.get('TRACK', 'stock')
SUF = '-tuned' if TRACK == 'tuned' else ''
R = json.load(open(f'{HERE}/results/final{SUF}.json'))
S = R.get('sites', {})
MISSING = []


def g(site, *path):
    x = S.get(site)
    for k in path:
        if not isinstance(x, dict) or k not in x:
            return None
        x = x[k]
    return x


ASTROS = [k for k in S if k.startswith('astro-tuned')] if TRACK == 'tuned' else [k for k in S if k == 'astro' or k.startswith('astro-')]
VARIANT_OF = {}


def best_astro(path_alts, lower=True):
    """Best value over every Astro variant (A1 'astro' plus astro-bun-*); each alt is a path tried per variant (the static rows
    use the variant's own serving names). Returns (value, variant key) and remembers the variant for the row."""
    best = (None, None)
    for k in ASTROS:
        for path in path_alts:
            v = g(k, *path)
            if isinstance(v, dict):
                v = v.get('median')
            if isinstance(v, (int, float)) and (best[0] is None or (v < best[0] if lower else v > best[0])):
                best = (v, k)
    return best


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


def row(name, a, b, unit, scale=1.0, higher=False, variant=None):
    if a is None or b is None:
        MISSING.append(name)
        return None
    a, b = a * scale, b * scale
    m = max(a, b) or 1
    if higher:  # requests per second: the bigger number wins
        r = max(a, b) / (min(a, b) or 1e-9)
        n = f"{r:.0f}" if r >= 10 else f"{r:.1f}".rstrip("0").rstrip(".")
        v, win = ("about equal", True) if r < 1.05 else ((f"{n}\u00d7 more", True) if b > a else (f"Astro {n}\u00d7 more", False))
    else:
        v, win = verdict(a, b, unit)
    out = {"name": name, "verdict": v, "win": win, "blood": num(b, unit), "astro": num(a, unit),
           "blood_pct": max(2, round(100 * b / m)), "astro_pct": max(2, round(100 * a / m))}
    if variant:
        out["astro_variant"] = variant
    return out


def brow(name, alts, blood_path_alts, unit, scale=1.0, lower=True):
    """Row against the BEST Astro variant: Bloodstro's value is the best of its own alternatives too (nginx vs own preview)."""
    a, var = best_astro(alts, lower)
    b = None
    for path in blood_path_alts:
        v = g('bloodstro', *path)
        v = v.get('median') if isinstance(v, dict) else v
        if isinstance(v, (int, float)) and (b is None or (v < b if lower else v > b)):
            b = v
    return row(name, a, b, unit, scale, higher=not lower, variant=var)


def both(*path):
    return g('astro', *path), g('bloodstro', *path)


def med(x, k='median'):
    return x.get(k) if isinstance(x, dict) else None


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
day = datetime.date.fromtimestamp(os.path.getmtime(f'{HERE}/results/final{SUF}.json')).isoformat()
pages = sorted({p for site in ('astro', 'bloodstro') for p in (g(site, *NGINX, 'weight', 'pages') or {})})
def B(kind, field):
    p = ('build', 'static', kind, field)
    return [p]


def LOAD(path_after, scen='single:/', tool='wrk'):
    return [SSR + ('load', scen, tool) + path_after]


STATIC_SERVE = [('static', 'variants', v, 'load', 'single:/', 'wrk', 'rps') for v in ('nginx', 'own-preview', 'bun-static', 'bun-static-routes', 'bun-static-routes-3', 'tuned-static')]
STATIC_SERVE_B = [p for p in STATIC_SERVE if p[2] in ('nginx', 'own-preview')]
tabs = [
    tab("build", "build", [
        brow("cold build", B('cold', 's'), B('cold', 's'), "s"),
        brow("cold build, CPU", B('cold', 'cpu_s'), B('cold', 'cpu_s'), "s"),
        brow("rebuild, nothing changed", B('warm', 's'), B('warm', 's'), "s"),
        brow("rebuild after one post edit", B('edit_one_post', 's'), B('edit_one_post', 's'), "s"),
        brow("rebuild after one post edit, CPU", B('edit_one_post', 'cpu_s'), B('edit_one_post', 'cpu_s'), "s"),
    ], f"static build, median of {runs} runs per row (wall and user+sys CPU), both sites built from the same clean checkout on this machine; Astro column = the best of Astro on Node and Astro built with Bun (variant named per row). Measured {day}."),
    tab("ssr", "ssr", [
        brow("requests per second, / (3 cores)", LOAD(('rps',)), LOAD(('rps',)), "req/s", lower=False),
        brow("requests per second, / (1 core)", [('ssr', 'variants', 'ssr-1core', 'load', 'single:/', 'wrk', 'rps')], [('ssr', 'variants', 'ssr-1core', 'load', 'single:/', 'wrk', 'rps')], "req/s", lower=False),
        brow("time to ready", [SSR + ('start_to_ready_s',)], [SSR + ('start_to_ready_s',)], "s"),
        brow("first byte, median", [SSR + ('ttfb_ms', 'p50')], [SSR + ('ttfb_ms', 'p50')], "ms"),
        brow("first byte, p95", [SSR + ('ttfb_ms', 'p95')], [SSR + ('ttfb_ms', 'p95')], "ms"),
        brow("latency under load, median", LOAD(('p50_ms',)), LOAD(('p50_ms',)), "ms"),
        brow("latency under load, p99", LOAD(('p99_ms',)), LOAD(('p99_ms',)), "ms"),
    ], f"server start, then 100 one-route requests (first byte) and {loadruns} fixed-concurrency load runs (wrk, 64 connections, server on 3 cores). Astro column = the best of Astro on Node, the node adapter on Bun, the community Bun adapter, Bun-compiled servers and the --aot builds (variant named per row). Measured {day}."),
    tab("static", "static serving", [
        brow("requests per second, static page", STATIC_SERVE, STATIC_SERVE_B, "req/s", lower=False),
        brow("static latency under load, p99", [p[:-1] + ('p99_ms',) for p in STATIC_SERVE],
             [p[:-1] + ('p99_ms',) for p in STATIC_SERVE_B], "ms"),
    ], f"the static build served by nginx, by each framework's own server and by Bun.serve; for each side the fastest server counts. Measured {day}."),
    tab("memory", "memory", [
        brow("server idle", [SSR + ('rss_idle_mb',)], [SSR + ('rss_idle_mb',)], "MB"),
        brow("server under load", LOAD(('rss_peak_mb',)), LOAD(('rss_peak_mb',)), "MB"),
        brow("cold build peak", B('cold', 'peak_rss_mb'), B('cold', 'peak_rss_mb'), "MB"),
    ], f"resident set size read from the OS: idle after start, peak during the load run, peak during a cold build. Measured {day}."),
    tab("deploy", "deploy", [
        brow("static site folder", [('static', 'size', 'bytes')], [('static', 'size', 'bytes')], "KB", 1 / 1024),
        brow("static site folder, no precompressed copies", [('static', 'size', 'bytes_without_precompressed')], [('static', 'size', 'bytes_without_precompressed')], "KB", 1 / 1024),
        brow("server deploy folder", [('ssr', 'size', 'bytes')], [('ssr', 'size', 'bytes')], "MB", 1 / 1048576),
        brow("files to ship, static", [('static', 'size', 'files')], [('static', 'size', 'files')], "files"),
    ], f"bytes and file count of the folder you upload; Bloodstro also writes .gz and .br copies of each text file, the second row leaves them out. For a Bun-compiled Astro server the binary counts with its client folder. Measured {day}."),
    tab("weight", "page weight", [r for p in pages for r in (
        row(f"{p}: total transferred", *weight(p, 'total'), "KB", 1 / 1024),
        row(f"{p}: HTML", *weight(p, 'html'), "KB", 1 / 1024),
        row(f"{p}: CSS", *weight(p, 'css'), "KB", 1 / 1024),
        row(f"{p}: JS", *weight(p, 'js'), "KB", 1 / 1024),
        row(f"{p}: wasm", *weight(p, 'wasm'), "KB", 1 / 1024),
    ) if not (r and r["blood"].startswith("0 ") and r["astro"].startswith("0 "))], f"bytes transferred by headless Chromium per page (nginx serving each static build with the same config, compression on). Measured {day}."),
]
if TRACK == 'tuned':  # serving rows only: no build, no page weight
    tabs = [t for t in tabs if t and t['id'] in ('ssr', 'static', 'memory', 'deploy')]
    for t in tabs:
        t['rows'] = [r for r in t['rows'] if 'cold build' not in r['name'] and 'files to ship' not in r['name']]
    MISSING[:] = [m for m in MISSING if not m.startswith(('cold build', 'rebuild', 'files to ship')) and ': ' not in m]
out = {"title": "Bloodstro against " + ("the tuned Astro deployment" if TRACK == 'tuned' else "Astro 7.5.3") + " on this same site, lower is better.", "track": TRACK, "tabs": [t for t in tabs if t],
       "measured": day, "failures": R.get('failures', []), "missing": MISSING}
json.dump(out, open(f'{HERE}/results/bench{SUF}.json', 'w'), indent=1)

VNAME = {k: (S.get(k) or {}).get('label', k) for k in ASTROS}
VNAME['astro'] = 'Astro on Node (A1)'
if TRACK == 'tuned':
    VNAME.update({k: (S.get(k) or {}).get('label', k) for k in ASTROS})
M = R.get('machine', {})
md = [f"# Benchmark results, {TRACK} track ({day})", "", f"Machine: {M.get('cpu_model', '?')}, {M.get('cpus', '?')} vCPU, {M.get('os', '')}; "
      f"Bloodstro {M.get('bloodstro_git', '?')}, Astro {M.get('astro', '?')}; load at start {M.get('loadavg_at_start', '?').split(' ')[0]}", ""]
if R.get('failures'):
    md += ["**Correctness failures:** " + "; ".join(R['failures']), ""]
for t in out['tabs']:
    md += [f"## {t['label']}", "", "| row | Bloodstro | best Astro | best Astro (variant) | verdict |", "|---|---|---|---|---|"]
    md += [f"| {r['name']} | {r['blood']} | {r['astro']} | {VNAME.get(r.get('astro_variant'), r.get('astro_variant') or 'Astro on Node')} | {r['verdict']} |" for r in t['rows']]
    md += ["", t['note'], ""]
if MISSING:
    md += ["Missing (not measured in this run): " + ", ".join(MISSING), ""]
open(f'{HERE}/results/bench{SUF}.md', 'w').write("\n".join(md))
print(f"wrote results/bench{SUF}.json ({sum(len(t['rows']) for t in out['tabs'])} rows) and results/bench{SUF}.md; missing: {len(MISSING)}")
if '--write-demo' in sys.argv and TRACK == 'stock':
    for d in ('bloodstro-demo', 'astro-compare'):
        shutil.copy2(f'{HERE}/results/bench.json', f'{ROOT}/{d}/src/data/bench.json')
    print("copied to bloodstro-demo/src/data/bench.json and astro-compare/src/data/bench.json")
