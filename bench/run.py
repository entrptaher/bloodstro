#!/usr/bin/env python3
"""Benchmark harness. See README.md. Every number is measured by a command run here; nothing is estimated."""
import argparse, json, os, re, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('--name', required=True)
ap.add_argument('--kind', choices=['static', 'ssr'], required=True)
ap.add_argument('--dir', required=True, help='site project directory (cwd for all commands)')
ap.add_argument('--build', required=True)
ap.add_argument('--clean', default='', help='command removing build output and caches (cold build)')
ap.add_argument('--dev', default='', help='dev server command; must listen on --dev-port')
ap.add_argument('--dev-port', type=int, default=0)
ap.add_argument('--dist', default='', help='static: directory of built files, relative to --dir')
ap.add_argument('--start', default='', help='ssr: server start command (static: optional framework-own static server)')
ap.add_argument('--port', type=int, default=8081)
ap.add_argument('--edit-file', required=True, help='markdown post (relative to --dir) edited for rebuild tests')
ap.add_argument('--edit-url', required=True, help='URL path of that post, e.g. /blog/why-static-first')
ap.add_argument('--pages', default='/:200,/about:200,/blog:200,/blog/page/2:200,/blog/page/3:200,/blog/why-static-first:200,/blog/callouts-in-mdx:200,/blog/mixing-components-and-data:200,/tags/css:200,/rss.xml:200,/sitemap.xml:200,/api/posts.json:200,/search:200,/404:any,/nope:404')
ap.add_argument('--load-pages', default='/,/blog/why-static-first')
ap.add_argument('--weight-pages', default='/,/blog,/blog/why-static-first,/blog/callouts-in-mdx,/about,/search')
ap.add_argument('--lh-pages', default='/,/blog/why-static-first')
ap.add_argument('--duration', type=int, default=30)
ap.add_argument('--conns', type=int, default=64)
ap.add_argument('--threads', type=int, default=4)
ap.add_argument('--build-runs', type=int, default=5)
ap.add_argument('--lh-runs', type=int, default=3)
ap.add_argument('--deploy-paths', default='', help='comma list (relative to --dir) summed for deploy size')
ap.add_argument('--skip', default='', help='comma list of: build,dev,serve,weight,lighthouse,size')
ap.add_argument('--out', required=True)
ap.add_argument('--env', default='', help='extra env for all commands, K=V,K=V')
a = ap.parse_args()
skip = set(filter(None, a.skip.split(',')))
SITE = os.path.abspath(a.dir)
env = dict(os.environ)
env['PATH'] = os.path.expanduser('~/.blood/bin') + ':' + env['PATH']
for kv in filter(None, a.env.split(',')):
    k, v = kv.split('=', 1)
    env[k] = v
cmds = []


def log(*x):
    print('[bench]', *x, file=sys.stderr, flush=True)


def sh(cmd, **kw):
    cmds.append(cmd)
    return subprocess.run(cmd, shell=True, cwd=SITE, env=env, **kw)


def sysinfo():
    def o(c):
        try:
            return subprocess.check_output(c, shell=True, text=True, stderr=subprocess.DEVNULL).strip()
        except Exception:
            return None
    pw = os.path.expanduser('~/.cache/ms-playwright')
    return {'date_utc': o('date -u +%FT%TZ'), 'kernel': o('uname -srm'), 'lscpu': o('lscpu'),
            'meminfo': o('grep -E "MemTotal|SwapTotal" /proc/meminfo'), 'node': o('node -v'), 'npm': o('npm -v'),
            'wrk': o('wrk --version 2>&1 | head -1'), 'hyperfine': o('hyperfine --version'), 'nginx': o('nginx -v 2>&1'),
            'chromium': o(f'{pw}/chromium-*/chrome-linux64/chrome --version 2>/dev/null | head -1'),
            'blood': o('blood --version 2>&1 | head -1'), 'load_avg_at_start': o('cat /proc/loadavg')}


def port_open(p):
    try:
        socket.create_connection(('127.0.0.1', p), 0.2).close()
        return True
    except OSError:
        return False


def get(url, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception:
        return 0, b''


def tree_pids(pid):
    out, todo = [], [pid]
    while todo:
        p = todo.pop()
        out.append(p)
        try:
            todo += [int(x) for x in open(f'/proc/{p}/task/{p}/children').read().split()]
        except Exception:
            pass
    return out


def rss_kb(pid):
    t = 0
    for p in tree_pids(pid):
        try:
            for l in open(f'/proc/{p}/status'):
                if l.startswith('VmRSS:'):
                    t += int(l.split()[1])
        except Exception:
            pass
    return t


def spawn(cmd, logf):
    cmds.append(cmd)
    return subprocess.Popen(cmd, shell=True, cwd=SITE, env=env, stdout=open(logf, 'w'), stderr=subprocess.STDOUT,
                            preexec_fn=os.setsid)


def killg(p):
    try:
        os.killpg(os.getpgid(p.pid), signal.SIGTERM)
    except Exception:
        pass
    try:
        p.wait(5)
    except Exception:
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        except Exception:
            pass


def du(path):
    tot = n = 0
    if os.path.isfile(path):
        return os.path.getsize(path), 1
    for r, _, fs in os.walk(path):
        for f in fs:
            fp = os.path.join(r, f)
            if not os.path.islink(fp):
                tot += os.path.getsize(fp)
                n += 1
    return tot, n


R = {'name': a.name, 'kind': a.kind, 'machine': sysinfo(), 'config': dict(vars(a))}
edit_path = os.path.join(SITE, a.edit_file)
edit_orig = open(edit_path, 'rb').read()


def restore():
    open(edit_path, 'wb').write(edit_orig)


tmp = tempfile.mkdtemp(prefix='bench-')
clean = a.clean or 'true'

try:
    # ---------- builds ----------
    if 'build' not in skip:
        B = {}

        def hf(label, cmd, prepare=None, warmup=0, runs=a.build_runs):
            jf = f'{tmp}/{label}.json'
            args = ['hyperfine', '--runs', str(runs), '--warmup', str(warmup), '--export-json', jf, '--shell', 'bash',
                    '--style=basic']
            if prepare:
                args += ['--prepare', prepare]
            args += [cmd]
            cmds.append(' '.join(args))
            subprocess.run(args, cwd=SITE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
            r = json.load(open(jf))['results'][0]
            return {'mean_s': r['mean'], 'median_s': r['median'], 'min_s': r['min'], 'max_s': r['max'],
                    'stddev_s': r['stddev'], 'runs': len(r['times']), 'times_s': r['times']}

        log('cold build')
        B['cold'] = hf('cold', a.build, prepare=clean)
        sh(clean)
        p = sh(f'/usr/bin/time -f "%M %e" {a.build}', stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        m = re.findall(r'^(\d+) ([\d.]+)$', p.stderr.strip(), re.M)
        if m:
            B['cold_peak_rss_kb'] = int(m[-1][0])
        sh(a.build, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log('warm rebuild (no change, outputs and caches kept)')
        B['warm_nochange'] = hf('warm', a.build, warmup=1)
        log('rebuild after editing one post')
        B['rebuild_one_post_edit'] = hf('edit', a.build, prepare=f'printf "\\nedit-%s\\n" $RANDOM >> {a.edit_file}',
                                        warmup=1)
        restore()
        sh(a.build, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        R['build'] = B

    # ---------- dev server ----------
    if 'dev' not in skip and a.dev:
        D = {'start_to_first_200_s': [], 'first_request_edit_url_s': [], 'second_request_edit_url_s': [],
             'edit_to_visible_s': [], 'rss_idle_mb': []}
        for i in range(3):
            log('dev run', i)
            sh(clean)
            p = spawn(a.dev, f'{tmp}/dev.log')
            t0 = time.perf_counter()
            ok = False
            while time.perf_counter() - t0 < 120:
                if port_open(a.dev_port) and get(f'http://127.0.0.1:{a.dev_port}/', 30)[0] == 200:
                    ok = True
                    break
                time.sleep(0.02)
            if not ok:
                D['error'] = 'dev server did not return 200 for / within 120 s'
                killg(p)
                break
            D['start_to_first_200_s'].append(time.perf_counter() - t0)
            url = f'http://127.0.0.1:{a.dev_port}{a.edit_url}'
            t = time.perf_counter()
            get(url, 60)
            D['first_request_edit_url_s'].append(time.perf_counter() - t)
            t = time.perf_counter()
            get(url)
            D['second_request_edit_url_s'].append(time.perf_counter() - t)
            marker = f'DEVMARKER{int(time.time() * 1000)}'
            with open(edit_path, 'ab') as f:
                f.write(f'\n\n{marker}\n'.encode())
            t = time.perf_counter()
            seen = False
            while time.perf_counter() - t < 30:
                s, body = get(url, 5)
                if s == 200 and marker.encode() in body:
                    seen = True
                    break
                time.sleep(0.01)
            D['edit_to_visible_s'].append(time.perf_counter() - t if seen else None)
            D['rss_idle_mb'].append(rss_kb(p.pid) / 1024)
            restore()
            killg(p)
            time.sleep(0.5)
        R['dev'] = D

    # ---------- serve: routes, TTFB, load, rss, weight, lighthouse ----------
    if 'serve' not in skip:
        log('final build before serving')
        sh(clean)
        sh(a.build, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        variants = []
        if a.kind == 'static':
            variants.append(('nginx', None))
            if a.start:
                variants.append(('own', a.start))
        else:
            variants.append(('server', a.start))
        R['serve'] = {}
        for vname, vcmd in variants:
            S = {}
            log('serve variant', vname)
            if vname == 'nginx':
                root = os.path.join(SITE, a.dist)
                conf = f'{tmp}/nginx.conf'
                open(conf, 'w').write(f"""worker_processes 4; daemon off; pid {tmp}/nginx.pid; error_log {tmp}/err.log;
events {{ worker_connections 4096; }}
http {{ access_log off; sendfile on; tcp_nopush on; keepalive_requests 100000;
  include /etc/nginx/mime.types;
  gzip on; gzip_types text/css application/javascript application/json application/xml image/svg+xml; gzip_min_length 256;
  server {{ listen 127.0.0.1:{a.port}; root {root}; error_page 404 /404.html;
    location / {{ try_files $uri $uri.html $uri/index.html =404; }} }} }}
""")
                S['server_cmd'] = f'nginx -c {conf}'
                p = spawn(S['server_cmd'], f'{tmp}/server.log')
            else:
                S['server_cmd'] = vcmd
                p = spawn(vcmd, f'{tmp}/server.log')
            t0 = time.perf_counter()
            while time.perf_counter() - t0 < 60 and not (
                    port_open(a.port) and get(f'http://127.0.0.1:{a.port}/')[0] in (200, 404)):
                time.sleep(0.02)
            S['start_to_ready_s'] = time.perf_counter() - t0
            base = f'http://127.0.0.1:{a.port}'
            try:
                S['routes'] = {}
                for item in a.pages.split(','):
                    path, want = item.rsplit(':', 1)
                    got = get(base + path)[0]
                    S['routes'][path] = {'expected': want, 'got': got, 'ok': (got in (200, 404)) if want == 'any' else got == int(want)}
                S['routes_all_ok'] = all(r['ok'] for r in S['routes'].values())
                S['ttfb_ms'] = {}
                for path in a.load_pages.split(','):
                    xs = []
                    for _ in range(200):
                        o = subprocess.run(['curl', '-s', '-o', '/dev/null', '-w', '%{time_starttransfer}', base + path],
                                           capture_output=True, text=True).stdout
                        xs.append(float(o) * 1000)
                    xs.sort()
                    S['ttfb_ms'][path] = {'median': xs[len(xs) // 2], 'p95': xs[int(len(xs) * .95)], 'min': xs[0],
                                          'n': len(xs)}
                S['rss_mb_after_idle_start'] = rss_kb(p.pid) / 1024
                S['load'] = {}
                for path in a.load_pages.split(','):
                    subprocess.run(['wrk', '-t2', '-c16', '-d3s', base + path], capture_output=True)
                    cmd = ['wrk', f'-t{a.threads}', f'-c{a.conns}', f'-d{a.duration}s', '--latency', base + path]
                    cmds.append(' '.join(cmd))
                    peak = 0
                    w = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
                    while w.poll() is None:
                        peak = max(peak, rss_kb(p.pid))
                        time.sleep(0.5)
                    txt = w.stdout.read()

                    def grab(rx, d=None):
                        m = re.search(rx, txt)
                        return m.group(1) if m else d

                    def ms(v):
                        m = re.match(r'([\d.]+)(us|ms|s)$', v)
                        if not m:
                            raise RuntimeError(f'cannot parse wrk value {v!r} in output:\n{txt}')
                        x = float(m.group(1))
                        return x / 1000 if m.group(2) == 'us' else x * 1000 if m.group(2) == 's' else x

                    lat = {k: ms(grab(rf'(?m)^\s+{k}%\s+(\S+)')) for k in ('50', '75', '90', '99')}
                    S['load'][path] = {
                        'rps': float(grab(r'Requests/sec:\s+([\d.]+)')), 'transfer_per_s': grab(r'Transfer/sec:\s+(\S+)'),
                        'latency_ms': lat, 'latency_avg_ms': ms(grab(r'Latency\s+(\S+)')),
                        'latency_max_ms': ms(grab(r'Latency\s+\S+\s+\S+\s+(\S+)')),
                        'non2xx': int(grab(r'Non-2xx or 3xx responses:\s+(\d+)', 0)),
                        'socket_errors': grab(r'Socket errors: (.*)'), 'requests': int(grab(r'(\d+) requests in')),
                        'rss_peak_mb_during_load': peak / 1024, 'rss_mb_after_load': rss_kb(p.pid) / 1024,
                        'conns': a.conns, 'duration_s': a.duration}
                if 'weight' not in skip:
                    log('page weight + island checks')
                    cmds.append(f'node weight.mjs {base} {a.weight_pages}')
                    S['weight'] = json.loads(
                        subprocess.check_output(['node', f'{HERE}/weight.mjs', base, a.weight_pages], text=True))
                if 'lighthouse' not in skip:
                    log('lighthouse')
                    cmds.append(f'node lh.mjs {base} {a.lh_pages} {a.lh_runs}')
                    S['lighthouse'] = json.loads(subprocess.check_output(
                        ['node', f'{HERE}/lh.mjs', base, a.lh_pages, str(a.lh_runs)], text=True))
            finally:
                killg(p)
                time.sleep(0.5)
            R['serve'][vname] = S

    # ---------- sizes ----------
    if 'size' not in skip:
        if not os.path.exists(os.path.join(SITE, a.dist or '.')) or (a.dist and du(os.path.join(SITE, a.dist))[1] == 0):
            sh(a.build, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        Z = {}
        if a.dist:
            b, n = du(os.path.join(SITE, a.dist))
            Z['dist_bytes'] = b
            Z['dist_files'] = n
        if a.deploy_paths:
            tot = files = 0
            per = {}
            for pth in a.deploy_paths.split(','):
                b, n = du(os.path.join(SITE, pth))
                per[pth] = b
                tot += b
                files += n
            Z['deploy_bytes'] = tot
            Z['deploy_files'] = files
            Z['deploy_paths'] = per
        R['size'] = Z
finally:
    restore()
    shutil.rmtree(tmp, ignore_errors=True)

R['commands'] = cmds
json.dump(R, open(a.out, 'w'), indent=2)
log('wrote', a.out)
