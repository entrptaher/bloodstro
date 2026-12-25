#!/usr/bin/env python3
"""results/bench.json (stock track) + results/bench-tuned.json (tuned track) -> results/SCOREBOARD.md and the same text on stdout.
One section per track, one table per section: every row with Bloodstro, the best Astro of that track (and which variant it was), the
verdict, and a win count. A track whose JSON is missing is listed as not run. usage: scoreboard.py [--quick-note TEXT]"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
note = ''
if '--quick-note' in sys.argv:
    note = sys.argv[sys.argv.index('--quick-note') + 1]
TRACKS = [('stock', 'final.json', 'bench.json', 'Bloodstro against stock Astro (A1 Node) and every Astro competitor variant: A2 Bun build, A3 Bun runtime, A3c community adapter, A4 bun --compile, A5 Bun static, A6 --compile --aot'),
          ('tuned', 'final-tuned.json', 'bench-tuned.json', 'Bloodstro against the tuned Astro deployment (astro-tuned/README.md): Node 24 / Bun 1.5 / Bun AOT clusters, one worker per core, precompressed static, serving rows only')]
out = []
if note:
    out += [f'> {note}', '']
for name, fin, bench, desc in TRACKS:
    out += [f'## SCOREBOARD: {name} track', '', desc, '']
    path = f'{HERE}/results/{bench}'
    if not os.path.exists(path):
        out += ['_not run_', '']
        continue
    B = json.load(open(path))
    F = json.load(open(f'{HERE}/results/{fin}'))
    S = F.get('sites', {})
    label = {k: v.get('label', k) for k, v in S.items()}
    m = F.get('machine', {})
    out += [f"Measured {B.get('measured')}; bun {m.get('bun', '?')}, node {m.get('node', '?')}, {m.get('cpus', '?')} cpus, params {json.dumps(m.get('params', {}))}", '']
    out += ['| row | Bloodstro | best Astro | best Astro is | verdict |', '|---|---|---|---|---|']
    won = n = 0
    for t in B['tabs']:
        for r in t['rows']:
            n += 1
            won += 1 if r['win'] else 0
            v = r.get('astro_variant')
            out.append(f"| {t['label']}: {r['name']} | {r['blood']} | {r['astro']} | {label.get(v, v or 'Astro on Node (A1)')} | {'**' if r['win'] else ''}{r['verdict']}{'**' if r['win'] else ''} |")
    out += ['', f'Bloodstro wins or ties {won} of {n} rows in this track.' + (f" Failures: {len(F.get('failures', []))}." if F.get('failures') else ''), '']
    if B.get('missing'):
        out += ['Not measured in this run: ' + ', '.join(B['missing']), '']
text = '\n'.join(out)
open(f'{HERE}/results/SCOREBOARD.md', 'w').write(text)
print(text)
