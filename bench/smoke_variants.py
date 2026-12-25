#!/usr/bin/env python3
"""Head-to-head Bun 1.5 AOT / non-AOT / tuned-Astro / Bloodstro smoke benchmark.

Measures, per variant, on cores 0-2 (server) and 3-5 (wrk, 64 connections, keep-alive):
  - build seconds and binary / deploy sizes (bytes, files)
  - byte-identity vs the Node build (A1) over every bench route, every client file and /gallery,/fonts,/hooks + /_image URLs
  - cold start to first HTTP 200 on `/` (5 runs, median ms), idle RSS (MB, summed over the process tree), loaded peak RSS
  - 10 s wrk on the 15-route SSR mix, one CSS bundle and one .woff2 font
Bloodstro's own server is measured in the same window (before and after the Astro variants) for a head-to-head reference.

Not an idle-machine benchmark: loadavg and foreign CPU cores (from /proc/stat minus our server and load processes) are recorded
per variant and per load run. Full idle benchmark remains `bench/final.sh` run by the lead.

Usage:
  BENCH_WORK=$HOME/.cache/bs-perfkmodel/work python3 bench/smoke_variants.py [--only node,bunad,tuned,blood] [--out bench/results/<name>.json]
Env: BUN (~/.bun/bin/bun), NODE24, BENCH_DUR (default 10 s), BENCH_COLD_RUNS (default 5).
Ports used: strictly 4512 (load/cold start), 4516 (identity), 4518 (AOT order recording), 4519 (Node reference), 4527 (tuned order).
Every server runs in its own session/process group and is stopped by its own PGID (SIGTERM, then SIGKILL) before the next step.
"""
import argparse, hashlib, json, os, re, shutil, signal, statistics, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault('BENCH_DRY', '1')
os.environ.setdefault('BUN', os.path.expanduser('~/.bun/bin/bun'))
os.environ['BENCH_WORK'] = os.environ.get('BENCH_WORK') or os.path.expanduser('~/.cache/bs-perfkmodel/work')
os.environ['PATH'] = '/usr/sbin:' + os.path.dirname(os.environ['BUN']) + ':' + os.environ.get('PATH', '')

import final as F
import astro_identity
import astro_variants as V
import astro_tuned as T

BUN = os.environ['BUN']
NODE24 = os.environ.get('NODE24') or os.path.expanduser('~/.cache/bs-perfkmodel/node24/node_modules/.bin/node')
DUR = float(os.environ.get('BENCH_DUR', '10'))
COLD_RUNS = int(os.environ.get('BENCH_COLD_RUNS', '5'))
PORT_LOAD, PORT_IDENT, PORT_REC, PORT_REF = 4512, 4516, 4518, 4519
TUNED_DIR = f'{HERE}/astro-tuned'

for p in (PORT_LOAD, PORT_IDENT, PORT_REC, PORT_REF, T.BASE + 7):
    assert 4500 <= p <= 4529, f'port {p} outside 4500-4529'


def log(*a):
    print(f'[{time.strftime("%H:%M:%S")}]', *a, flush=True)


def assert_free(port):
    if F.port_open(port):
        raise RuntimeError(f'port {port} is already in use; refusing to touch another process')


def stop_group(p, port):
    try:
        os.killpg(p.pid, signal.SIGTERM)
    except Exception:
        pass
    t0 = time.time()
    while time.time() - t0 < 2.5:
        if not F.port_open(port):
            break
        time.sleep(0.05)
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        p.wait(timeout=5)
    except Exception:
        pass
    for _ in range(60):
        if not F.port_open(port):
            return
        time.sleep(0.05)
    log(f'WARNING: port {port} still open after stopping pgid {p.pid}')


def start(s, cwd, cmd, port, logname):
    assert 4500 <= port <= 4529
    assert_free(port)
    return F.spawn(cmd, cwd, s['env'], f'{F.WORK}/{logname}.log', F.SRV_CORES)


def cold_start_runs(s, cwd, cmd_for, n=COLD_RUNS, port=PORT_LOAD):
    times = []
    for i in range(n):
        p = start(s, cwd, cmd_for(port), port, f'cold-{port}')
        t0 = time.perf_counter()
        ok = False
        while time.perf_counter() - t0 < 60:
            if p.poll() is not None:
                break
            st, _, _ = F.get(f'http://127.0.0.1:{port}/', timeout=5)
            if st == 200:
                ok = True
                break
            time.sleep(0.005)
        dt_ms = (time.perf_counter() - t0) * 1000 if ok else None
        if ok and i == n - 1:
            return times + [round(dt_ms, 1)], p  # keep the last server up for RSS and load
        times.append(round(dt_ms, 1) if ok else None)
        stop_group(p, port)
        time.sleep(0.2)
    return times, None


def wrk_once(port, paths, dur, server_pid):
    env = dict(os.environ, BENCH_PATHS=','.join(paths))
    cmd = ['taskset', '-c', F.LOAD_CORES, 'wrk', '-t3', f'-c{F.CONNS}', f'-d{int(dur)}s', '--latency',
           '-s', f'{HERE}/lua/load.lua', f'http://127.0.0.1:{port}/']
    peak = F.rss_mb(server_pid)
    with F.Meter(server_pid) as m:
        w = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        while w.poll() is None:
            peak = max(peak, F.rss_mb(server_pid))
            time.sleep(0.5)
        txt = w.stdout.read()
    mj = re.search(r'BENCHJSON (\{.*\})', txt)
    if not mj:
        return {'error': txt[-300:]}
    j = json.loads(mj.group(1))
    secs = j['duration_us'] / 1e6
    n = max(1, j['requests'])
    return {'rps': round(j['requests'] / secs, 1), 'p50_ms': round(j['p50'] / 1000, 2), 'p99_ms': round(j['p99'] / 1000, 2),
            'bytes_per_resp': round(j['bytes'] / n), 'c2xx': j['c2xx'], 'c4xx': j['c4xx'], 'c5xx': j['c5xx'],
            'socket_errors': j['err_connect'] + j['err_read'] + j['err_write'] + j['err_timeout'],
            'rss_peak_mb': round(peak, 1), 'foreign_cores': round(m.foreign_cores, 2)}


def largest_css(client_dir, prefix=''):
    best, bz = None, -1
    for r, _, fs in os.walk(client_dir):
        for f in fs:
            if f.endswith('.css') and not f.endswith(('.br', '.gz')):
                sz = os.path.getsize(os.path.join(r, f))
                if sz > bz:
                    best, bz = '/' + os.path.relpath(os.path.join(r, f), client_dir), sz
    return best


def measure(key, label, group, kind, cwd, env, cmd_for, loads_client_dir, ref=None, size_dirs=None,
            binary=None, static_root=None, build_info=None, meta_extra=None):
    """Identity/static gate -> 5 cold starts + idle RSS -> 3 wrk loads on the last server. Returns the result record."""
    rec = {'key': key, 'label': label, 'group': group, 'kind': kind, 'bun': V.bun_version(),
           'cmd_template': cmd_for(PORT_LOAD), 'server_cores': F.SRV_CORES, 'load_cores': F.LOAD_CORES, 'conns': F.CONNS,
           'dur_s': DUR, 'load1_start': round(os.getloadavg()[0], 2)}
    if build_info:
        rec.update(build_info)
    if binary:
        rec['binary_bytes'] = os.path.getsize(binary)
    if size_dirs:
        tot, n = 0, 0
        for sd in size_dirs:
            for r, _, fs in os.walk(sd):
                for f in fs:
                    if not os.path.islink(os.path.join(r, f)):
                        tot += os.path.getsize(os.path.join(r, f))
                        n += 1
        rec['client_dir_bytes'], rec['client_files'] = tot, n
        rec['deploy_bytes'] = (rec.get('binary_bytes') or 0) + tot if binary else tot
        rec['deploy_files'] = n + (1 if binary else 0)
    s = {'env': env, 'dir': cwd, 'key': key}
    try:
        if ref is not None:
            assert_free(PORT_IDENT)
            p = start(s, cwd, cmd_for(PORT_IDENT), PORT_IDENT, f'ident-{key}')
            try:
                if F.wait_ready(PORT_IDENT, 30) is None:
                    rec['identical_to_node'] = False
                    rec['status'] = f'did not start on port {PORT_IDENT}: ' + open(f'{F.WORK}/ident-{key}.log').read()[-300:]
                    return rec
                got = astro_identity.snapshot(PORT_IDENT, [u for u in ref], None)
                bad = astro_identity.diff(ref, got)
                rec['urls_checked'] = len(ref)
                rec['identical_to_node'] = not bad
                if bad:
                    rec['identity_diffs_first5'] = bad[:5]
                    rec['status'] = f'byte-identity failed on {len(bad)}/{len(ref)} urls'
                    log(f'  {key}: IDENTITY FAIL ({len(bad)} urls) e.g. {bad[0]}')
                    return rec
            finally:
                stop_group(p, PORT_IDENT)
        elif static_root is not None:
            assert_free(PORT_IDENT)
            p = start(s, cwd, cmd_for(PORT_IDENT), PORT_IDENT, f'ident-{key}')
            try:
                if F.wait_ready(PORT_IDENT, 30) is None:
                    rec['identical_to_build'] = False
                    rec['status'] = 'static server did not start: ' + open(f'{F.WORK}/ident-{key}.log').read()[-300:]
                    return rec
                bad = T.static_gate(F, s, PORT_IDENT, static_root)
                rec['identical_to_build'] = not bad
                if bad:
                    rec['status'] = f'static gate failed: {bad[:3]}'
                    return rec
            finally:
                stop_group(p, PORT_IDENT)

        times, p = cold_start_runs(s, cwd, cmd_for)
        rec['cold_start_ms'] = {'median': statistics.median([t for t in times if t is not None]) if all(times) else None,
                                'runs_ms': times, 'n': len(times)}
        if p is None:
            rec['status'] = 'cold start failed (no HTTP 200 within 60s)'
            return rec
        try:
            time.sleep(0.3)
            rec['rss_idle_mb'] = round(F.rss_mb(p.pid), 1)
            rec['processes'] = len(F.tree_pids(p.pid))
            mixed = [u for u, _ in F.ROUTES]
            css = largest_css(loads_client_dir) if loads_client_dir else None
            woff = '/fonts/bsmono-400.woff2' if os.path.exists(f'{loads_client_dir}/fonts/bsmono-400.woff2') else None
            loads = {'ssr-mixed-15': mixed}
            if css:
                loads['static-css'] = [css]
            if woff:
                loads['static-woff2'] = [woff]
            rec['loads'] = {}
            for scen, paths in loads.items():
                wrk_once(PORT_LOAD, paths, 1.5, p.pid)  # warmup
                r = wrk_once(PORT_LOAD, paths, DUR, p.pid)
                r['paths'] = paths
                rec['loads'][scen] = r
        finally:
            stop_group(p, PORT_LOAD)
        rec['status'] = 'measured'
        rec['load1_end'] = round(os.getloadavg()[0], 2)
        if meta_extra:
            rec.update(meta_extra)
    except Exception as e:
        rec['status'] = f'exception: {type(e).__name__}: {e}'
    log(f"{key}: status={rec['status']} cold={rec.get('cold_start_ms', {}).get('median')}ms "
        f"idleRSS={rec.get('rss_idle_mb')}MB ssr_rps={rec.get('loads', {}).get('ssr-mixed-15', {}).get('rps')} "
        f"css_rps={rec.get('loads', {}).get('static-css', {}).get('rps')} woff_rps={rec.get('loads', {}).get('static-woff2', {}).get('rps')}")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='node,bunad,tuned,blood')
    ap.add_argument('--out', default='')
    ap.add_argument('--resume', action='store_true')
    args = ap.parse_args()
    groups = set(args.only.split(','))
    stamp = time.strftime('%Y%m%d-%H%M%S', time.gmtime())
    out = args.out or f'{HERE}/results/kmodel-smoke-{stamp}.json'

    astro = F.sites()[0]
    ad = astro['dir']
    env_a = dict(astro['env'], NODE_ENV='production', PATH=f'{os.path.dirname(BUN)}:' + astro['env'].get('PATH', ''),
                 ASTRO_TELEMETRY_DISABLED='1')

    # restore the known SSR build (built by node with ASTRO_OUTPUT=server) into astro-compare/dist-ssr
    base_ssr = f'{F.WORK}/dist-ssr-base'
    if os.path.isdir(base_ssr) and not os.path.exists(f'{ad}/dist-ssr/server/entry.mjs'):
        shutil.copytree(base_ssr, f'{ad}/dist-ssr', dirs_exist_ok=True)
    if not os.path.isdir(f'{ad}/dist-static/index.html'):
        pass
    client_a = f'{ad}/dist-ssr/client'

    R = {'meta': {
        'date_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'bun_version': V.bun_version(), 'bun_path': BUN,
        'node_version': subprocess.run(['node', '-v'], capture_output=True, text=True).stdout.strip(),
        'node24_version': subprocess.run([NODE24, '-v'], capture_output=True, text=True).stdout.strip() if os.path.exists(NODE24) else None,
        'idle_machine': False, 'note': 'smoke benchmark while other agents work on the machine; see load1 and foreign_cores per entry',
        'cores': {'server': F.SRV_CORES, 'load': F.LOAD_CORES}, 'conns': F.CONNS, 'dur_s': DUR, 'cold_runs': COLD_RUNS,
        'identity_rule': 'status exact; media type exact (charset/spacing ignored, image/x-icon == image/vnd.microsoft.icon); '
                         'body md5 exact after nonce="..." -> nonce="" (CSP nonces are random per request); URLs = 15 bench routes '
                         '+ all dist-ssr/client files + /gallery,/fonts,/hooks and all /_image URLs in /gallery',
        'compress_html_default_true': 'compressHTML' in open(f'{ad}/node_modules/astro/dist/core/config/schemas/base.js').read(),
        'bloodstro_rev': '8b8a458 (33de9c7^; HEAD 4aa5da4 fails demo SSR codegen - see ops/results/perf.md)',
        'bloodstro_binary_bytes': os.path.getsize(os.path.expanduser('~/.cache/bs-perfkmodel/bs-demo-ssr-dist/server')),
    }, 'variants': [], 'bloodstro': []}

    if args.resume and os.path.exists(out):
        prev = json.load(open(out))
        prev_meta = prev.get('meta', {})
        prev_meta.update(R['meta'])
        R = prev
        R['meta'] = prev_meta
    R['meta']['compile_common_flags'] = '--compile-autoload-package-json --define import.meta.url="file://<abs build entry>"'
    R['meta']['bytecode_default_blocker'] = '--bytecode without --format=esm defaults to cjs and fails at build time: "Top-level await is currently not supported with the cjs output format" (chunks/_astro_content_*.mjs); all --bytecode rows use --format=esm'
    done_keys = {v['key'] for v in R['variants'] + R['bloodstro'] if v.get('status') == 'measured'}

    def save():
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(R, open(out, 'w'), indent=1)

    def add_v(rec):
        R['variants'][:] = [v for v in R['variants'] if v.get('key') != rec.get('key')]
        R['variants'].append(rec)
        save()

    # ---- Bloodstro reference measurement (same window)
    bs_cwd = os.path.expanduser('~/.cache/bs-perfkmodel/bs-src/bloodstro-demo/.ssr')
    bs_client = f'{bs_cwd}/dist/client'
    bs_env = dict(os.environ, NODE_ENV='production')
    bs_assets = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(bs_client) for f in fs
                    if not f.endswith(('.br', '.gz')) and not os.path.islink(os.path.join(r, f)))
    R['meta']['bloodstro_client_bytes_no_br_gz'] = bs_assets

    def run_blood(tag):
        out_b = []
        already = {(b.get('key'), b.get('round')) for b in R['bloodstro'] if b.get('status') == 'measured'}
        for key, extra, note in (('bloodstro-ssr-default', '', 'as final.py runs it: default shards (=16) pinned to 3 cores'),
                                 ('bloodstro-ssr-shards3', '--shards 3', '3 shards on 3 cores')):
            if (key, tag) in already:
                continue
            cmd_for = lambda port, e=extra: f'./dist/server --port {port} {e}'.strip()
            s_env = dict(bs_env)
            r = measure(key, note, 'bloodstro', 'bloodstro', bs_cwd, s_env, cmd_for, bs_client,
                        ref=None, size_dirs=[bs_client], binary=f'{bs_cwd}/dist/server',
                        meta_extra={'bloodstro_note': note, 'round': tag})
            # Bloodstro is not byte-identical to Astro by design (different framework twin); correctness here is its own build contract
            r['framework_self_check'] = '200 on all bench URLs, see loads'
            out_b.append(r)
        R['bloodstro'].extend(out_b)
        done_keys.update(v['key'] for v in out_b)
        save()

    log('reference snapshot of Node build (A1) on port', PORT_REF)
    assert_free(PORT_REF)
    ref_env = dict(env_a)
    p_ref = start({'env': ref_env}, ad, f'HOST=127.0.0.1 PORT={PORT_REF} node dist-ssr/server/entry.mjs', PORT_REF, 'ref-a1')
    ref = None
    try:
        if F.wait_ready(PORT_REF, 60) is None:
            raise RuntimeError('Node reference server did not start')
        ref = astro_identity.snapshot(PORT_REF, [u for u, _ in F.ROUTES], client_a)
        ref.update(astro_identity.snapshot(PORT_REF, astro_identity.extra_urls(PORT_REF), None))
        R['meta']['urls_checked'] = len(ref)
        R['meta']['node_ref_cold_check'] = 'ok'
    finally:
        stop_group(p_ref, PORT_REF)
    log(f'Node reference captured: {len(ref)} URLs')

    if 'blood' in groups:
        log('=== Bloodstro head-to-head round 1 ===')
        run_blood('round-1-before-astro')

    base_env = dict(env_a, HOST='127.0.0.1')
    if 'node' in groups or 'tuned' in groups:
        V.SRV_CORES = F.SRV_CORES

        if 'node' in groups:
            log('=== Node adapter variants ===')
            non_aot = [
                ('node-runtime-a1', 'Astro node adapter on Node (A1 baseline)', 'node', None, None, f'node dist-ssr/server/entry.mjs'),
                ('bun-runtime-a3', 'Astro node adapter on Bun 1.5 runtime (A3)', 'bun-runtime', None, None, f'{BUN} dist-ssr/server/entry.mjs'),
                ('bun-compile-a4', 'bun build --compile (plain, no AOT)', 'compile', '', None, None),
                ('bun-compile-minify', 'bun build --compile --minify (no AOT)', 'compile', '--minify', None, None),
                ('bun-compile-bytecode', 'bun build --compile --bytecode --format=esm (no AOT)', 'compile', '--bytecode --format=esm', None, None),
                ('bun-compile-minify-bytecode', 'bun build --compile --minify --bytecode --format=esm (no AOT)', 'compile', '--minify --bytecode --format=esm', None, None),
            ]
            for key, label, kind, flags, extra, rt_cmd in non_aot:
                if key in done_keys:
                    continue
                binary = None
                binfo = {'group': 'node-adapter', 'common_flags': '--compile-autoload-package-json'}
                if flags is not None:
                    out_b = f'{ad}/dist-ssr/server-{key}'
                    if os.path.exists(out_b):
                        os.remove(out_b)
                    ok, secs, size, info = V.aot_compile(F, {'env': env_a}, ad, 'dist-ssr/server/entry.mjs', out_b, flags)
                    binfo.update(compile_flags=f'--compile {flags} --compile-autoload-package-json'.strip(), build_s=round(secs, 2),
                                 compile_stderr_tail=info['text'][-600:] if not ok else '')
                    binary = out_b
                    if not ok:
                        add_v({'key': key, 'label': label, 'status': 'build failed', 'detail': info['text'][:800], **binfo})
                        done_keys.add(key)
                        continue
                    cmd_for = lambda port, b=out_b: f'HOST=127.0.0.1 PORT={port} {b}'
                else:
                    cmd_for = lambda port, c=rt_cmd: f'HOST=127.0.0.1 PORT={port} {c}'
                add_v(measure(key, label, 'node-adapter', kind, ad, base_env, cmd_for, client_a,
                              ref=ref, size_dirs=[client_a], binary=binary, build_info=binfo))
                done_keys.add(key)

            aot_specs = [
                ('a6a-node-aot', 'A6a --compile --aot', '--aot', ''),
                ('a6-node-aot-minify', '--compile --minify --aot (AOT + minify, no trim)', '--aot --minify', ''),
                ('a6b-node-aot-trim-minify', 'A6b --compile --aot --trim --minify', '--aot --trim --minify', ''),
                ('a6b-node-restruct', '--compile --aot --trim --minify --minify-restructure', '--aot --trim --minify --minify-restructure', ''),
                ('a6c-node-aot-order', 'A6c --compile --aot --trim --minify --aot-order (PGO)', '--aot --trim --minify', 'order'),
            ]
            order_path = None
            for key, label, flags, extra in aot_specs:
                if key in done_keys:
                    continue
                ex = ''
                binfo = {'group': 'node-adapter', 'compile_flags': f'--compile {flags} --compile-autoload-package-json'}
                if extra == 'order':
                    log('recording AOT order file for node adapter...')
                    order_path = V.order_file_for(F, {'env': base_env}, ad, 'dist-ssr/server/entry.mjs', ref, 'kmodel-a6-node')
                    if not order_path:
                        add_v({'key': key, 'label': label, 'group': 'node-adapter', 'status': 'order recording failed'})
                        done_keys.add(key)
                        continue
                    ex = f'--aot-order={order_path}'
                    binfo['compile_flags'] += f' --aot-order={os.path.basename(order_path)}'
                    binfo['order_file_bytes'] = os.path.getsize(order_path)
                out_b = f'{ad}/dist-ssr/server-{key}'
                if os.path.exists(out_b):
                    os.remove(out_b)
                ok, secs, size, info = V.aot_compile(F, {'env': env_a}, ad, 'dist-ssr/server/entry.mjs', out_b, flags, ex)
                binfo.update(build_s=round(secs, 2))
                if not ok:
                    add_v({'key': key, 'label': label, 'group': 'node-adapter', 'status': 'build failed', 'detail': info['text'][:800], **binfo})
                    done_keys.add(key)
                    continue
                binfo['aot_codes'] = info['codes']
                add_v(measure(key, label, 'node-adapter', 'aot', ad, base_env,
                              lambda port, b=out_b: f'HOST=127.0.0.1 PORT={port} {b}', client_a,
                              ref=ref, size_dirs=[client_a], binary=out_b, build_info=binfo))
                done_keys.add(key)

        if 'tuned' in groups:
            log('=== Tuned Astro track variants ===')
            shutil.copy2(f'{TUNED_DIR}/cluster-aot.mjs', f'{ad}/dist-ssr/server/cluster-aot.mjs')
            node_bin = T.node_cmd()
            tuned_specs = [
                ('astro-tuned-node', T.KEYS['astro-tuned-node'], 'tuned-ssr',
                 lambda port, w=3: f'NODE_ENV=production WORKERS={w} HOST=127.0.0.1 PORT={port} {node_bin} {TUNED_DIR}/cluster.mjs dist-ssr/server/entry.mjs'),
                ('astro-tuned-bun', T.KEYS['astro-tuned-bun'], 'tuned-ssr',
                 lambda port, w=3: f'NODE_ENV=production WORKERS={w} HOST=127.0.0.1 PORT={port} {BUN} {TUNED_DIR}/cluster.mjs dist-ssr/server/entry.mjs'),
            ]
            for key, label, kind, cmd_for in tuned_specs:
                if key in done_keys:
                    continue
                add_v(measure(key, label, 'tuned', kind, ad, dict(base_env, NODE_ENV='production'), cmd_for,
                              client_a, ref=ref, size_dirs=[client_a],
                              build_info={'tunings': 'NODE_ENV=production, 3 cluster workers on cores 0-2, compressHTML default true'}))
                done_keys.add(key)

            # tuned AOT cluster with recorded order
            if 'astro-tuned-bun-aot' not in done_keys:
                sa = T.tune_site(astro, 'astro-tuned-bun-aot', T.BASE)
                sa['env'] = dict(base_env)
                order = T.cluster_order(F, sa, ad)
                out_b = f'{ad}/dist-ssr/server-astro-tuned-bun-aot'
                flags = '--aot --trim --minify' + (f' --aot-order={order}' if order else '')
                ok, secs, size, info = V.aot_compile(F, sa, ad, 'dist-ssr/server/cluster-aot.mjs', out_b, flags)
                if ok:
                    add_v(measure('astro-tuned-bun-aot', T.KEYS['astro-tuned-bun-aot'], 'tuned', 'tuned-aot', ad, base_env,
                                  lambda port: f'NODE_ENV=production WORKERS=3 HOST=127.0.0.1 PORT={port} {out_b}',
                                  client_a, ref=ref, size_dirs=[client_a], binary=out_b,
                                  build_info={'compile_flags': f'--compile {flags} --compile-autoload-package-json', 'build_s': round(secs, 2),
                                              'tunings': 'cluster SO_REUSEPORT per worker (WORKERS=3), --aot --trim --minify + recorded order'}))
                else:
                    add_v({'key': 'astro-tuned-bun-aot', 'label': T.KEYS['astro-tuned-bun-aot'], 'group': 'tuned', 'status': f'build failed: {info["text"][:600]}'})
                done_keys.add('astro-tuned-bun-aot')

            # prerendered static, precompressed br/gz, Bun.serve reusePort x 3
            src_static, dst_static = f'{ad}/dist-static', f'{ad}/dist-static-tuned'
            shutil.rmtree(dst_static, ignore_errors=True)
            shutil.copytree(src_static, dst_static)
            node_for_pre = node_bin if os.path.exists(node_bin) else 'node'
            pr = subprocess.run([node_for_pre, f'{TUNED_DIR}/precompress.mjs', dst_static], capture_output=True, text=True)
            log('precompress:', pr.stdout.strip()[:200] or pr.stderr.strip()[:200])
            static_env = dict(base_env, NODE_ENV='production')
            if 'astro-tuned-static-bun' not in done_keys:
                add_v(measure('astro-tuned-static-bun', T.KEYS['astro-tuned-static-bun'], 'tuned', 'tuned-static', ad, static_env,
                              lambda port: f'WORKERS=3 {BUN} {TUNED_DIR}/static-server.js {dst_static} {port}',
                              dst_static, static_root=dst_static, size_dirs=[dst_static],
                              build_info={'tunings': 'prerendered, .br/.gz precompressed, in-memory map, SO_REUSEPORT x 3, identity/br/gzip gate'}))
                done_keys.add('astro-tuned-static-bun')
            if 'astro-tuned-static-bun-aot' not in done_keys:
                out_sb = f'{F.WORK}/static-server-aot-kmodel'
                ok, secs, size, info = V.aot_compile(F, {'env': base_env}, TUNED_DIR, 'static-server.js', out_sb, '--aot --trim --minify')
                if ok:
                    add_v(measure('astro-tuned-static-bun-aot', T.KEYS['astro-tuned-static-bun-aot'], 'tuned', 'tuned-static-aot', ad, static_env,
                                  lambda port: f'WORKERS=3 {out_sb} {dst_static} {port}',
                                  dst_static, static_root=dst_static, size_dirs=[dst_static], binary=out_sb,
                                  build_info={'compile_flags': '--compile --aot --trim --minify --compile-autoload-package-json', 'build_s': round(secs, 2),
                                              'tunings': 'same static server compiled to an AOT binary (re-running itself per worker)'}))
                else:
                    add_v({'key': 'astro-tuned-static-bun-aot', 'label': T.KEYS['astro-tuned-static-bun-aot'], 'group': 'tuned', 'status': f'build failed: {info["text"][:600]}'})
                done_keys.add('astro-tuned-static-bun-aot')

    if 'bunad' in groups:
        log('=== Community adapter @nurodev/astro-bun variants ===')
        d = V.community_adapter_site(F, astro)
        s_c = dict(astro, dir=d, clean_paths=[f'{d}/dist-static', f'{d}/dist-ssr', f'{d}/.astro'], env=dict(env_a, ASTRO_OUTPUT='server'),
                   build_ssr='./node_modules/.bin/astro build')
        F.clean(s_c)
        r_build = subprocess.run(f'{d}/node_modules/.bin/astro build', shell=True, cwd=d, env=s_c['env'], capture_output=True, text=True)
        R['meta']['bunad_astro_build'] = {'rc': r_build.returncode, 'tail': (r_build.stdout + r_build.stderr)[-500:]}
        if r_build.returncode != 0:
            log('community adapter astro build failed:', r_build.stderr[-300:])
        else:
            entry = 'dist-ssr/server/entry.mjs'
            V.patch_bunad_entry(F, f'{d}/{entry}')
            client_c = f'{d}/dist-ssr/client'
            # community build's client files should equal the Node build's client files (identity gate checks ref URLs)
            b_env = dict(base_env, NODE_ENV='production')
            bunad_specs = [
                ('bunad-bun-runtime', '@nurodev/astro-bun on Bun 1.5 runtime', 'bun-runtime', None, None, f'{BUN} {entry}'),
                ('bunad-compile', '@nurodev/astro-bun bun build --compile (plain)', 'compile', '', None, None),
                ('bunad-compile-bytecode', '@nurodev/astro-bun --compile --bytecode --format=esm', 'compile', '--bytecode --format=esm', None, None),
                ('bunad-compile-minify-bytecode', '@nurodev/astro-bun --compile --minify --bytecode --format=esm', 'compile', '--minify --bytecode --format=esm', None, None),
                ('a6a-bunad-aot', '@nurodev/astro-bun A6a --compile --aot', 'aot', '--aot', '', None),
                ('a6b-bunad-aot-trim-minify', '@nurodev/astro-bun A6b --compile --aot --trim --minify', 'aot', '--aot --trim --minify', '', None),
                ('a6b-bunad-restruct', '@nurodev/astro-bun --aot --trim --minify --minify-restructure', 'aot', '--aot --trim --minify --minify-restructure', '', None),
                ('a6c-bunad-aot-order', '@nurodev/astro-bun A6c --aot --trim --minify --aot-order', 'aot', '--aot --trim --minify', 'order', None),
            ]
            for key, label, kind, flags, extra, rt_cmd in bunad_specs:
                if key in done_keys:
                    continue
                binfo = {}
                binary = None
                if flags is not None:
                    ex = ''
                    if extra == 'order':
                        order = V.order_file_for(F, {'env': b_env}, d, entry, ref, f'kmodel-a6-{key}')
                        if not order:
                            add_v({'key': key, 'label': label, 'group': 'bunad', 'status': 'order recording failed'})
                            done_keys.add(key)
                            continue
                        ex = f'--aot-order={order}'
                    binfo['compile_flags'] = f'--compile {flags} --compile-autoload-package-json {ex}'.strip()
                    out_b = f'{d}/dist-ssr/server-{key}'
                    if os.path.exists(out_b):
                        os.remove(out_b)
                    ok, secs, size, info = V.aot_compile(F, {'env': b_env}, d, entry, out_b, flags, ex)
                    binfo['build_s'] = round(secs, 2)
                    if not ok:
                        add_v({'key': key, 'label': label, 'group': 'bunad', 'status': 'build failed', 'detail': info['text'][:800], **binfo})
                        done_keys.add(key)
                        continue
                    binfo['aot_codes'] = info['codes']
                    binary = out_b
                    cmd_for = lambda port, b=out_b: f'HOST=127.0.0.1 PORT={port} {b}'
                else:
                    cmd_for = lambda port, c=rt_cmd: f'HOST=127.0.0.1 PORT={port} {c}'
                add_v(measure(key, label, 'bunad', kind, d, b_env, cmd_for, client_c,
                              ref=ref, size_dirs=[client_c], binary=binary, build_info=binfo))
                done_keys.add(key)

    if 'blood' in groups:
        log('=== Bloodstro head-to-head round 2 (after Astro variants) ===')
        run_blood('round-2-after-astro')

    R['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    R['loadavg_end'] = os.getloadavg()[0]
    save()
    log('DONE ->', out)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(143))
    main()
