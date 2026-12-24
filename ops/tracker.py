#!/usr/bin/env python3
"""ops/tracker.py: regenerate ops/TRACKER.md, the single place to see where Bloodstro stands.
Reads PARITY_PLAN.md, _work/score.json, _work/progress-*.md, REQUESTS.md, git log and machine stats."""
import re, json, subprocess, pathlib, datetime, shutil, os
R = pathlib.Path(__file__).resolve().parent.parent
def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True, cwd=R).stdout.strip()
out = [f"# Bloodstro tracker\n\nGenerated {datetime.datetime.now(datetime.UTC):%Y-%m-%d %H:%M} UTC at {sh('git rev-parse --short HEAD')}. Regenerate: `python3 ops/tracker.py`.\n"]
# plan
sec=None; rows={}; T={'x':0,'~':0,' ':0}
for l in (R/'PARITY_PLAN.md').read_text().splitlines():
    if l.startswith('## '): sec=l[3:].split('(')[0].strip()
    m=re.match(r'- \[(.)\]',l)
    if m and sec:
        k=m.group(1) if m.group(1) in T else ' '; T[k]+=1; rows.setdefault(sec,{'x':0,'~':0,' ':0})[k]+=1
out.append(f"## Plan: {T['x']} done, {T['~']} partial, {T[' ']} open of {sum(T.values())}\n\n| section | done | partial | open |\n|---|---|---|---|")
out += [f"| {s} | {d['x']} | {d['~']} | {d[' ']} |" for s,d in rows.items()]
# score
sp=R/'_work/score.json'
if sp.exists():
    try:
        d=json.loads(sp.read_text()); rs=d.get('rows',d if isinstance(d,list) else [])
        out.append("\n## Scoreboard (live referee: /compare/score)\n\n| # | metric | Astro | Bloodstro | result |\n|---|---|---|---|---|")
        for r in rs:
            g=lambda *k: next((str(r[x]) for x in k if x in r), '')
            out.append(f"| {g('n','id','row')} | {g('metric','name')} | {g('astro','astro_value')} | {g('bloodstro','bs','bloodstro_value')} | {g('winner','result','verdict')} |")
    except Exception as e: out.append(f"\n(score.json unreadable: {e})")
# agents
out.append("\n## Agents: last progress line\n")
for f in sorted((R/'_work').glob('progress-*.md')):
    t=f.read_text().strip().splitlines()
    out.append(f"- **{f.stem[9:]}**: {t[-1][:220] if t else '(empty)'}")
# requests
pend={}
for l in (R/'REQUESTS.md').read_text().splitlines():
    m=re.match(r'- \[to:([^\]]+)\]',l)
    if m and 'DONE' not in l[:12]:
        for a in m.group(1).split(','): pend[a.strip()]=pend.get(a.strip(),0)+1
out.append("\n## Open requests by recipient (REQUESTS.md lines without DONE)\n\n"+", ".join(f"{k}: {v}" for k,v in sorted(pend.items(), key=lambda x:-x[1])))
# machine
la=open('/proc/loadavg').read().split()[:3]; mi={l.split(':')[0]:int(l.split()[1])//1024 for l in open('/proc/meminfo')}
du=shutil.disk_usage('/')
cache=sh("du -sh ~/.cache/bloodstro/store ~/.cache/blood 2>/dev/null | awk '{print $2\": \"$1}' | tr '\\n' ' '")
ws=sh("du -sh ~/.cache/bs-* ~/.cache/rt-agent 2>/dev/null | sort -h | tail -6 | awk '{print $2\": \"$1}' | tr '\\n' ' '")
out.append(f"\n## Machine\n\n- load {' '.join(la)} on {os.cpu_count()} cores; RAM available {mi['MemAvailable']} MB; swap used {mi['SwapTotal']-mi['SwapFree']} MB\n- disk {du.used//2**30} GB used of {du.total//2**30} GB ({du.used*100//du.total}%)\n- caches: {cache}\n- largest agent workspaces: {ws}")
out.append("\n## Recent commits\n\n```\n"+sh("git log --oneline -15")+"\n```")
(R/'ops/TRACKER.md').write_text("\n".join(out)+"\n"); print(R/'ops/TRACKER.md')
