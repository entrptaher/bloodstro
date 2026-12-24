#!/usr/bin/env python3
"""perf-agent harness: one server command, same method as final.py (server pinned to cores 0-2, wrk on 3-5, keep-alive).

Rows per target: req/s and p50/p99 at c=64 and c=256 for each path, idle and peak RSS (sum over the process group),
cold start to first 200 (median of COLD runs, each on a fresh port), and the size of the executable.

  bench/perf.py --label compiled --cwd /srv --cmd './app --shards 3' --path / --path /_bs/x.css [--out results/perf.json]
Env: DUR (s, default 10), WARM (default 3), COLD (default 7), SRV_CORES, LOAD_CORES, BASE_PORT (default 4500).
Run under `_work/bin/bsrun` on the shared dev machine and label the numbers "profiling, shared machine"; the lead runs
the final numbers on an idle machine."""
import argparse, json, os, re, shlex, signal, statistics, subprocess, sys, time, urllib.request

DUR = int(os.environ.get('DUR', 10))
WARM = int(os.environ.get('WARM', 3))
COLD = int(os.environ.get('COLD', 7))
SRV = os.environ.get('SRV_CORES', '0-2')
LOAD = os.environ.get('LOAD_CORES', '3-5')
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def start(cmd, cwd, port):
    full = f'exec taskset -c {SRV} {cmd} --port {port}'
    return subprocess.Popen(['/bin/bash', '-c', full], cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=os.setsid)


def stop(p):
    try:
        os.killpg(p.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    p.wait()
    time.sleep(0.4)


def first_200(port, path, limit=15):
    t = time.perf_counter()
    while time.perf_counter() - t < limit:
        try:
            r = OPENER.open(f'http://127.0.0.1:{port}{path}', timeout=1)
            r.read()
            return (time.perf_counter() - t) * 1000
        except Exception:
            time.sleep(0.0003)
    raise SystemExit(f'no 200 from port {port}{path}')


def group_rss_kb(pgid):
    out = subprocess.run(['ps', '-o', 'rss=', '-g', str(pgid)], capture_output=True, text=True).stdout.split()
    return sum(int(x) for x in out)


def to_ms(v, unit):
    return float(v) * {'us': 0.001, 'ms': 1.0, 's': 1000.0}[unit]


def wrk(port, path, conns):
    cmd = ['taskset', '-c', LOAD, 'wrk', '-t3', f'-c{conns}', f'-d{DUR}s', '--latency', f'http://127.0.0.1:{port}{path}']
    txt = subprocess.run(cmd, capture_output=True, text=True).stdout
    rps = float(re.search(r'Requests/sec:\s+([\d.]+)', txt).group(1))
    lat = {}
    for q in ('50', '99'):
        m = re.search(rf'\s{q}%\s+([\d.]+)(us|ms|s)', txt)
        lat['p' + q] = to_ms(m.group(1), m.group(2)) if m else None
    non2xx = re.search(r'Non-2xx or 3xx responses:\s+(\d+)', txt)
    err = re.search(r'Socket errors:(.*)', txt)
    return {'rps': rps, 'p50_ms': lat['p50'], 'p99_ms': lat['p99'], 'non2xx': int(non2xx.group(1)) if non2xx else 0, 'socket_errors': err.group(1).strip() if err else ''}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--label', required=True)
    ap.add_argument('--cmd', required=True, help="server command without --port, relative to --cwd")
    ap.add_argument('--cwd', default='.')
    ap.add_argument('--path', action='append', default=[])
    ap.add_argument('--exe', help='file whose size is reported (default: first word of --cmd under --cwd)')
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results', 'perf.json'))
    a = ap.parse_args()
    paths = a.path or ['/']
    port = int(os.environ.get('BASE_PORT', 4500))
    exe = a.exe or os.path.join(a.cwd, shlex.split(a.cmd)[0])
    res = {'label': a.label, 'cmd': a.cmd, 'note': 'profiling, shared machine' if os.environ.get('SHARED', '1') == '1' else 'idle machine',
           'exe_bytes': os.path.getsize(exe), 'server_cores': SRV, 'load_cores': LOAD, 'dur_s': DUR, 'paths': {}}
    colds = []
    for i in range(COLD):
        p = start(a.cmd, a.cwd, port + 1 + i)
        colds.append(first_200(port + 1 + i, paths[0]))
        stop(p)
    res['cold_start_ms'] = {'median': statistics.median(colds), 'min': min(colds), 'runs': colds}
    p = start(a.cmd, a.cwd, port)
    try:
        first_200(port, paths[0])
        time.sleep(0.5)
        res['rss_idle_kb'] = group_rss_kb(p.pid)
        peak = res['rss_idle_kb']
        for path in paths:
            res['paths'][path] = {}
            subprocess.run(['taskset', '-c', LOAD, 'wrk', '-t2', '-c32', f'-d{WARM}s', f'http://127.0.0.1:{port}{path}'], capture_output=True)
            for c in (64, 256):
                r = wrk(port, path, c)
                peak = max(peak, group_rss_kb(p.pid))
                res['paths'][path][f'c{c}'] = r
                print(f"{a.label} {path} c={c}: {r['rps']:.0f} req/s p50 {r['p50_ms']:.2f} ms p99 {r['p99_ms']:.2f} ms non2xx {r['non2xx']} {r['socket_errors']}", flush=True)
        res['rss_peak_kb'] = peak
    finally:
        stop(p)
    print(f"{a.label}: exe {res['exe_bytes']} B, cold start median {res['cold_start_ms']['median']:.1f} ms, RSS idle {res['rss_idle_kb']} KB peak {res['rss_peak_kb']} KB (all processes)")
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    try:
        allr = json.load(open(a.out))
    except Exception:
        allr = []
    allr = [r for r in allr if r.get('label') != a.label] + [res]
    json.dump(allr, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
