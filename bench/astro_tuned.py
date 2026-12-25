"""The 'tuned Astro' track (ZERO-GAPS #45): the strongest honest Astro deployment a skilled user would ship on this machine,
measured against Bloodstro on the same cores with the same wrk settings. Every tuning and its reason: bench/astro-tuned/README.md.

Same site, same bytes: every tuned server must answer the bench URLs exactly like the Node build (astro_identity.py) before it is
measured; a tuned variant that changes the output is not a tuning, it is a different site.

SSR variants (one worker per core, all on one port; 'ssr-3cores' = 3 workers, 'ssr-1core' = 1 worker):
  astro-tuned-node       Node 24 + node:cluster          bench/astro-tuned/cluster.mjs around the @astrojs/node entry
  astro-tuned-bun        Bun 1.5 runtime + node:cluster  the same launcher (Bun listens with SO_REUSEPORT)
  astro-tuned-bun-aot    Bun 1.5 `--compile --aot --trim --minify` of the launcher + entry, profile-guided layout (--aot-order)
Static variants (the prerendered build, precompressed .br/.gz, Bun.serve reusePort, 3 workers):
  astro-tuned-static-bun        bench/astro-tuned/static-server.js on the Bun runtime
  astro-tuned-static-bun-aot    the same file compiled with --aot
Results go to results/final-tuned.json under these keys (export.py TRACK=tuned takes the best per row)."""
import hashlib, os, re, shutil, subprocess, time

import astro_variants as V
import astro_identity

HERE = os.path.dirname(os.path.abspath(__file__))
TUNED = f'{HERE}/astro-tuned'
BASE = 4520   # 4520-4529: tuned variants (ref/identity probes use +8, +9)
NODE24 = os.environ.get('NODE24') or os.path.expanduser('~/.cache/bs-perf/node24/node_modules/.bin/node')
KEYS = {
    'astro-tuned-node': 'Astro tuned: Node 24 cluster, one worker per core',
    'astro-tuned-bun': 'Astro tuned: Bun 1.5 runtime cluster, SO_REUSEPORT per core',
    'astro-tuned-bun-aot': 'Astro tuned: Bun 1.5 --compile --aot cluster, SO_REUSEPORT per core',
    'astro-tuned-static-bun': 'Astro tuned static: prerendered, precompressed br/gz, Bun.serve reusePort x cores',
    'astro-tuned-static-bun-aot': 'Astro tuned static: the same server compiled with --aot',
}

V.LABELS.update(KEYS)


def n_cores(spec):
    n = 0
    for part in spec.split(','):
        a, _, b = part.partition('-')
        n += int(b or a) - int(a) + 1
    return n


def node_cmd():
    if os.access(NODE24, os.X_OK):
        return NODE24
    return 'node'


def tune_site(astro, key, base):
    s = V.derive(astro, key, base)
    s['env'] = dict(s['env'], NODE_ENV='production')
    s['label'] = KEYS[key]
    return s


def static_gate(F, s, port, root, aux_port=None):
    """Static answers must equal the files on disk (identity encoding), and br / gzip answers must decode to the same bytes."""
    import gzip, zlib
    bad = []
    base = f'http://127.0.0.1:{port}'

    def disk(path):
        for c in (path, path + '.html', path.rstrip('/') + '/index.html'):
            p = f'{root}/{c.lstrip("/")}'
            if os.path.isfile(p):
                return open(p, 'rb').read()
        return None
    urls = [u for u, _ in F.ROUTES]
    urls += astro_identity.client_urls(root)[:400:7]
    for u in urls:
        want = disk(u.split('?')[0])
        if want is None and u == '/nope':
            want = disk('/404.html')
        st, body, hd = F.get(base + u, headers={'Accept-Encoding': 'identity'})
        if want is not None and hashlib.md5(body).digest() != hashlib.md5(want).digest():
            bad.append(f'{u}: identity body differs from the file ({len(body)} vs {len(want)} B)')
        if want is not None and len(want) >= 256 and u in ('/', '/about', '/blog'):
            for enc in ('br', 'gzip'):
                st2, b2, h2 = F.get(base + u, headers={'Accept-Encoding': enc})
                h2 = {k.lower(): v for k, v in h2.items()}
                if h2.get('content-encoding') != enc:
                    bad.append(f'{u}: Accept-Encoding {enc} answered with content-encoding {h2.get("content-encoding")}')
                    continue
                try:
                    dec = gzip.decompress(b2) if enc == 'gzip' else subprocess.run(['brotli', '-d', '-c'], input=b2, capture_output=True).stdout
                except Exception as e:
                    bad.append(f'{u}: cannot decode {enc}: {e}')
                    continue
                if dec != want:
                    bad.append(f'{u}: {enc} body decodes to different bytes')
    st, body, hd = F.get(base + '/nope')
    if st != 404:
        bad.append(f'/nope: status {st}, want 404')
    return bad


def cluster_order(F, s, d):
    """Order file for the AOT cluster build: record with one worker, stop the primary with SIGTERM, and use the worker's file first
    (the code that serves requests), then the primary's. Returns 'a,b' for --aot-order, or None."""
    import signal
    rec = f'{d}/dist-ssr/server-tuned-rec'
    ok, secs, size, info = V.aot_compile(F, s, d, 'dist-ssr/server/cluster-aot.mjs', rec, '--aot --trim --minify --aot-record-order')
    if not ok:
        F.fail(f'tuned AOT: recording build failed: {info["text"][-400:] if isinstance(info, dict) else info}')
        return None
    base = f'{F.WORK}/tuned-cluster.order'
    for f in (base, base + '.w0'):
        try:
            os.remove(f)
        except OSError:
            pass
    port = BASE + 7
    env = dict(s['env'], BUN_AOT_ORDER_OUT=base, WORKERS='1', HOST='127.0.0.1', PORT=str(port))
    p = F.spawn('./dist-ssr/server-tuned-rec', d, env, f'{F.WORK}/tuned-rec.log', F.SRV_CORES)
    try:
        if F.wait_ready(port, 60) is None:
            F.fail('tuned AOT: the recording executable did not start')
            return None
        astro_identity.snapshot(port, [u for u, _ in F.ROUTES], f'{d}/dist-ssr/client')  # the bench URL mix, once
    finally:
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGTERM)
        except Exception:
            pass
        try:
            p.wait(10)
        except Exception:
            F.killg(p)
    for _ in range(50):
        if os.path.exists(base + '.w0') and os.path.getsize(base + '.w0') > 0 and os.path.exists(base):
            break
        time.sleep(0.1)
    try:
        os.remove(rec)
    except OSError:
        pass
    files = [f for f in (base + '.w0', base) if os.path.exists(f) and os.path.getsize(f) > 0]
    if not files:
        F.fail('tuned AOT: no order file was written')
        return None
    return ','.join(files)


def run(F, astro, SR, SKIP):
    bun_v = V.bun_version()
    if not bun_v or V.bun_major_minor() < (1, 5):
        F.fail(f'tuned track needs bun >= 1.5, found {bun_v} at {V.BUN}')
        return
    node_v = subprocess.run([node_cmd(), '--version'], capture_output=True, text=True).stdout.strip()
    cores = F.SRV_CORES
    W = n_cores(cores)
    F.NOTES.append(f'tuned track: bun {bun_v} ({V.BUN}); server node {node_v} ({node_cmd()}); build node {subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip()}; '
                   f'{W} workers on cores {cores}, load generator on {F.LOAD_CORES}; bench/astro-tuned/README.md lists every tuning')
    if not node_v.startswith('v24'):
        F.NOTES.append(f'tuned track: Node 24 not found at {NODE24} (npm install node@24 --prefix ~/.cache/bs-perf/node24); the Node variant ran on {node_v}')
    for k in KEYS:
        SR[k] = {'label': KEYS[k]}
    done = []

    def step(name, fn):
        try:
            fn()
            done.append(name)
        except SystemExit:
            raise
        except Exception as e:
            F.fail(f'tuned: {name} failed: {type(e).__name__}: {e}')

    # ------------------------------------------------------------ SSR
    def ssr():
        V.install_proof(F, astro)
        try:
            F.rebuild(astro, 'ssr')
        finally:
            pass
        ref = V.reference_snapshot(F, dict(astro, ssr_start=lambda p: f'NODE_ENV=production HOST=127.0.0.1 PORT={p} node dist-ssr/server/entry.mjs'), BASE + 9)
        if not ref:
            return
        d = astro['dir']
        client = f'{d}/dist-ssr/client'
        shutil.copy2(f'{TUNED}/cluster-aot.mjs', f'{d}/dist-ssr/server/cluster-aot.mjs')
        entry_url = f'file://{d}/dist-ssr/server/entry.mjs'

        def serve(key, cmd_for, size_paths, extra=None):
            s = tune_site(astro, key, BASE)
            ok, bad = V.identity_gate(F, s, cmd_for(BASE + 8, W), BASE + 8, ref, client)
            SR[key]['identical_to_node'] = ok
            SR[key]['urls_checked'] = len(ref)
            if not ok:
                SR[key]['status'] = f'differs from the Node build on {len(bad)} urls: {bad[0]}'
                return
            s2 = dict(s, deploy_ssr=size_paths)
            SR[key]['ssr'] = {'size': F.dist_size(s2, size_paths), 'variants': {}}
            F.serve_group([s2], 'ssr-3cores', 'ssr', SR, lambda site: dict(
                start_cmd=cmd_for(site['base'] + 2, W), port=site['base'] + 2, cores=cores))
            F.serve_group([s2], 'ssr-1core', 'ssr', SR, lambda site: dict(
                start_cmd=cmd_for(site['base'] + 3, 1), port=site['base'] + 3, cores=cores.split('-')[0]))
            if extra:
                extra(SR[key])

        def node_cmd_for(port, w):
            return f'NODE_ENV=production WORKERS={w} HOST=127.0.0.1 PORT={port} {node_cmd()} {TUNED}/cluster.mjs dist-ssr/server/entry.mjs'

        def bun_cmd_for(port, w):
            return f'NODE_ENV=production WORKERS={w} HOST=127.0.0.1 PORT={port} {V.BUN} {TUNED}/cluster.mjs dist-ssr/server/entry.mjs'
        step('tuned SSR Node cluster', lambda: serve('astro-tuned-node', node_cmd_for, ['dist-ssr', 'node_modules']))
        step('tuned SSR Bun cluster', lambda: serve('astro-tuned-bun', bun_cmd_for, ['dist-ssr', 'node_modules']))

        def aot():
            key = 'astro-tuned-bun-aot'
            s = tune_site(astro, key, BASE)
            order = cluster_order(F, s, d)
            out = f'{d}/dist-ssr/server-{key}'
            flags = '--aot --trim --minify'
            extra = f'--aot-order={order}' if order else ''
            ok, secs, size, info = V.aot_compile(F, s, d, 'dist-ssr/server/cluster-aot.mjs', out, flags, extra)
            rec = {'bun': bun_v, 'flags': f'--compile {flags} --compile-autoload-package-json {extra}'.strip(), 'build_s': round(secs, 2)}
            SR[key]['aot'] = rec
            if not ok:
                F.fail(f'{key}: bun build --compile failed: {info["text"][-400:] if isinstance(info, dict) else info}')
                return
            rec.update(binary_bytes=size, warning_codes=info['codes'], allow_code_from_disk=False)
            serve(key, lambda port, w: f'NODE_ENV=production WORKERS={w} HOST=127.0.0.1 PORT={port} ./dist-ssr/server-{key}', ['dist-ssr/client'],
                  extra=lambda r: (r['ssr'].update(compiled_server_bytes=size), r['ssr']['size'].update(bytes=r['ssr']['size']['bytes'] + size, files=r['ssr']['size']['files'] + 1)))
        step('tuned SSR Bun AOT cluster', aot)
        V.remove_proof(astro)
    if 'ssr' not in SKIP:
        step('tuned SSR', ssr)

    # ------------------------------------------------------------ static
    def static():
        F.rebuild(astro, 'static')
        d = astro['dir']
        src, dst = f'{d}/{astro["dist_static"]}', f'{d}/dist-static-tuned'
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(src, dst)
        r = subprocess.run([node_cmd(), f'{TUNED}/precompress.mjs', dst], capture_output=True, text=True)
        F.NOTES.append('tuned static: ' + (r.stdout.strip() or r.stderr.strip()))
        port = BASE + 8
        server = f'{TUNED}/static-server.js'

        def serve(key, cmd_for):
            s = tune_site(astro, key, BASE)
            s['dist_static'] = 'dist-static-tuned'
            p = F.spawn(cmd_for(port, W), d, s['env'], f'{F.WORK}/{key}-identity.log', cores)
            try:
                if F.wait_ready(port, 30) is None:
                    F.fail(f'{key}: did not start')
                    return
                bad = static_gate(F, s, port, dst)
            finally:
                F.killg(p)
            SR[key]['identical_to_build'] = not bad
            if bad:
                SR[key]['status'] = f'differs from the build output: {bad[0]}'
                F.fail(f'{key}: {len(bad)} static checks failed, first: {bad[0]}')
                return
            SR[key]['static'] = {'size': F.dist_size(s, ['dist-static-tuned']), 'variants': {}}
            F.serve_group([s], 'tuned-static', 'static', SR, lambda site: dict(
                start_cmd=cmd_for(site['base'] + 1, W), port=site['base'] + 1, cores=cores))
        step('tuned static Bun', lambda: serve('astro-tuned-static-bun', lambda pt, w: f'NODE_ENV=production WORKERS={w} {V.BUN} {server} {dst} {pt}'))

        def aot():
            out = f'{F.WORK}/static-server-aot'
            ok, secs, size, info = V.aot_compile(F, tune_site(astro, 'astro-tuned-static-bun-aot', BASE), HERE + '/astro-tuned', 'static-server.js', out, '--aot --trim --minify')
            SR['astro-tuned-static-bun-aot']['aot'] = {'bun': bun_v, 'flags': '--compile --aot --trim --minify --compile-autoload-package-json', 'build_s': round(secs, 2), 'binary_bytes': size if ok else 0}
            if not ok:
                F.fail(f'static server AOT build failed: {info["text"][-400:] if isinstance(info, dict) else info}')
                return
            serve('astro-tuned-static-bun-aot', lambda pt, w: f'NODE_ENV=production WORKERS={w} {out} {dst} {pt}')
        step('tuned static Bun AOT', aot)
    if 'static' not in SKIP:
        step('tuned static', static)
    F.log('tuned variants done:', ', '.join(done))
