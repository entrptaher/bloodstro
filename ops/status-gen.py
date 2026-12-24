#!/usr/bin/env python3
"""Lead status board: PARITY_PLAN.md counts, recent commits, agent progress -> status.html (Blood design system)."""
import re, subprocess, html, datetime, pathlib
R = pathlib.Path('/home/ubuntu/dev')
sec = None; rows = {}
for l in (R/'PARITY_PLAN.md').read_text().splitlines():
    if l.startswith('## '): sec = l[3:].split('(')[0].strip()
    m = re.match(r'- \[(.)\] (.*)', l)
    if m and sec:
        d = rows.setdefault(sec, {'x': 0, ' ': 0, '~': 0}); d[m.group(1) if m.group(1) in d else ' '] += 1
log = subprocess.run(['git', '-C', str(R), 'log', '--since=12 hours ago', '--pretty=%h\t%ar\t%s', '-14'], capture_output=True, text=True).stdout.splitlines()
agents = ['rt', 'compiler', 'content', 'build', 'demo']
prog = {}
for a in agents:
    f = R/'_work'/f'progress-{a}.md'
    prog[a] = f.read_text().strip().splitlines()[-1] if f.exists() and f.read_text().strip() else 'working (no progress line yet)'
load = open('/proc/loadavg').read().split()[0]
mem = {l.split(':')[0]: int(l.split()[1]) // 1024 for l in open('/proc/meminfo')}
def bar(d):
    t = sum(d.values()) or 1
    return f'<div class="bs-bar"><i style="--bs-v:{d["x"]/t:.3f}"></i></div>'
sec_html = ''.join(f'<tr><td class="k">{html.escape(s)}</td><td>{bar(d)}</td><td class="n">{d["x"]}/{sum(d.values())}</td><td class="n dim">{d["~"] or ""}</td></tr>' for s, d in rows.items())
log_html = ''.join(f'<li><code>{html.escape(h)}</code> <span class="dim">{html.escape(t)}</span> {html.escape(s[:120])}</li>' for h, t, s in (x.split('\t', 2) for x in log))
ag_html = ''.join(f'<div class="ag"><span class="bs-stamp">{a}</span><p>{html.escape(prog[a][:260])}</p></div>' for a in agents)
now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
out = f'''<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="../../design/components.css">
<style>body{{margin:0}} .wrap{{padding:36px 44px;max-width:1180px}} table{{border-collapse:collapse;width:100%}} td{{padding:5px 10px 5px 0;vertical-align:middle}}
td.k{{width:220px;text-transform:uppercase;letter-spacing:.12em;font-size:.8rem}} td.n{{width:60px;text-align:right;font-variant-numeric:tabular-nums}}
.dim{{color:var(--bs-ink-3)}} ul{{list-style:none;padding:0;margin:0}} li{{padding:3px 0;font-size:.85rem}} li code{{color:var(--bs-red)}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:36px}} .ag{{margin:0 0 12px}} .ag p{{margin:4px 0 0;font-size:.82rem;color:var(--bs-ink-2,#bbb)}}
.meta{{font-size:.8rem;color:var(--bs-ink-3);letter-spacing:.1em;text-transform:uppercase}}</style></head>
<body class="bs-page"><div class="wrap"><div class="bs-display">Bloodstro</div>
<p class="meta">lead status · {now} · load {load} · ram free {mem["MemAvailable"]} MB · swap used {(mem["SwapTotal"]-mem["SwapFree"])} MB</p>
<div class="grid"><section><h2 class="bs-h">Parity plan (ticked / total, ~ = not expressible)</h2><table>{sec_html}</table></section>
<section><h2 class="bs-h">Agents</h2>{ag_html}</section></div>
<section><h2 class="bs-h" style="margin-top:28px">Commits, last 12 h</h2><ul>{log_html}</ul></section></div></body></html>'''
(R/'_work'/'status'/'status.html').write_text(out)
print(R/'_work'/'status'/'status.html')
