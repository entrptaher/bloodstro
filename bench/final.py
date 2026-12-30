#!/usr/bin/env python3
"""Final benchmark harness: Astro twin vs Bloodstro demo, same commands, same nginx config, pinned cores.
Writes results/final.json. Exit code 1 when any correctness check fails (the JSON is still written).
Env: QUICK=1 (tiny smoke run), RUNS (serve repeats, default 5), BUILD_RUNS (default 10), DUR (seconds per load run, default 10),
WARM (warmup seconds, default 5), DEV_RUNS (default 5), ONLY=astro|bloodstro, SKIP=comma list of build,dev,static,ssr,weight,lighthouse,variants
(ONLY_VARIANTS=1 runs only those; variants = the Astro-at-its-best competitors A2..A6 of astro_variants.py: Bun build, Bun runtime, community Bun adapter, bun build --compile, Bun static server, bun build --compile --aot)."""
import hashlib, json, shlex, math, os, re, resource, shutil, signal, socket, statistics, subprocess, sys, time, urllib.error, urllib.request, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = os.environ.get('BENCH_WORK') or f'{HERE}/work'
Q = os.environ.get('QUICK') == '1'
RUNS = int(os.environ.get('RUNS', 2 if Q else 5))
BUILD_RUNS = int(os.environ.get('BUILD_RUNS', 2 if Q else 10))
DUR = int(os.environ.get('DUR', 2 if Q else 10))
WARM = int(os.environ.get('WARM', 1 if Q else 5))
DEV_RUNS = int(os.environ.get('DEV_RUNS', 2 if Q else 5))
SKIP = set(filter(None, os.environ.get('SKIP', '').split(',')))
# browser measurements (page weight in Chromium, Lighthouse, dev reload in Playwright) belong to the visual phase
VISUAL = os.environ.get('BS_VISUAL') == '1'
if not VISUAL:
    SKIP |= {'weight', 'lighthouse', 'devreload'}
# TRACK=stock: Bloodstro against stock Astro (A1) and every Astro competitor variant (astro_variants.py: A2..A6).
# TRACK=tuned: Bloodstro against the tuned Astro deployments (astro_tuned.py); serving rows only (no build, no dev).
TRACK = os.environ.get('TRACK', 'stock')
if TRACK == 'tuned':
    SKIP |= {'build', 'dev'}
RESULT = f'{HERE}/results/final{"-tuned" if TRACK == "tuned" else ""}.json'
VSKIP = set(SKIP)  # what the competitor variants (astro_variants.py) skip
if os.environ.get('ONLY_VARIANTS') == '1':  # dry runs of the competitors only: leave the baseline rows of the main sites out
    SKIP |= {'build', 'static', 'ssr', 'dev'}
ONLY = os.environ.get('ONLY', '')
SRV_CORES, LOAD_CORES = '0-2', '3-5'
CONNS = 64
PORTS = {'astro': int(os.environ.get('BENCH_PORT_ASTRO', 4460)), 'bloodstro': int(os.environ.get('BENCH_PORT_BLOOD', 4465))}  # base ports; each uses base+0..4
EDIT_REL = 'src/content/blog/why-static-first.md'
EDIT_URL = '/blog/why-static-first'
ROUTES = [('/', 200), ('/about', 200), ('/blog', 200), ('/blog/page/2', 200), ('/blog/page/3', 200),
          ('/blog/why-static-first', 200), ('/blog/callouts-in-mdx', 200), ('/blog/mixing-components-and-data', 200),
          ('/tags/css', 200), ('/rss.xml', 200), ('/sitemap.xml', 200), ('/api/posts.json', 200), ('/search', 200),
          ('/404', 'any'), ('/nope', 404)]
# BENCH_SRC: root of the checkout the sites are taken from (final.sh: a clean `git archive HEAD`); default the repo.
# BENCH_FIXTURE: a dir with astro/, bloodstro/ and fixture.json (routes, edit file, weight pages) instead of the demo twins
# (final.sh --quick uses bench/fixture/tiny). BENCH_DRY=1: gates record the load but never wait or fail (dry runs).
SRC = os.environ.get('BENCH_SRC', ROOT)
FIXTURE = os.environ.get('BENCH_FIXTURE', '')
DRY = os.environ.get('BENCH_DRY') == '1'
WEIGHT_PAGES = ['/', '/blog', '/blog/why-static-first', '/blog/callouts-in-mdx', '/about', '/search']
ISLAND_CHECKS = True
REQUEST_ID_CHECK = True
POSTS_DIR = 'src/content/blog'
if FIXTURE:
    _fx = json.load(open(os.path.join(FIXTURE, 'fixture.json')))
    ROUTES = [(r[0], r[1]) for r in _fx['routes']]
    EDIT_REL, EDIT_URL = _fx['edit_rel'], _fx['edit_url']
    WEIGHT_PAGES = _fx['weight_pages']
    ISLAND_CHECKS = _fx.get('island_checks', False)
    POSTS_DIR = _fx.get('posts_dir', POSTS_DIR)
    REQUEST_ID_CHECK = _fx.get('request_id_check', False)


def edit_rel(site):
    """The post file the edit builds change; a fixture may write `.EXT` for the per-framework page extension."""
    return EDIT_REL.replace('.EXT', '.astro' if site['key'].startswith('astro') else '.bstro')


FAILS = []
NOTES = []
PREFIX = os.path.expanduser('~/.blood/bin')
os.environ['PATH'] = PREFIX + ':' + os.environ['PATH']


def log(*a):
    print('[final]', *a, file=sys.stderr, flush=True)


def fail(msg):
    FAILS.append(msg)
    log('CHECK FAILED:', msg)


def pct(xs, q):
    """q-th percentile (0..100) with linear interpolation."""
    ys = sorted(xs)
    if len(ys) == 1:
        return ys[0]
    k = (len(ys) - 1) * q / 100
    f = math.floor(k)
    c = min(f + 1, len(ys) - 1)
    return ys[f] + (ys[c] - ys[f]) * (k - f)


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return {'n': len(xs), 'median': statistics.median(xs), 'p50': pct(xs, 50), 'p95': pct(xs, 95), 'min': min(xs), 'max': max(xs),
            'mean': statistics.fmean(xs), 'stddev': statistics.stdev(xs) if len(xs) > 1 else 0.0, 'values': xs}


# ---------------------------------------------------------------- noise accounting
def cpu_busy_jiffies():
    f = open('/proc/stat').readline().split()
    u, n, s = int(f[1]), int(f[2]), int(f[3])
    return u + n + s


def tree_pids(pid):
    out, todo = [], [pid]
    while todo:
        p = todo.pop()
        out.append(p)
        try:
            for t in os.listdir(f'/proc/{p}/task'):
                todo += [int(x) for x in open(f'/proc/{p}/task/{t}/children').read().split()]
        except Exception:
            pass
    return list(dict.fromkeys(out))


def proc_jiffies(pids):
    t = 0
    for p in pids:
        try:
            f = open(f'/proc/{p}/stat').read().rsplit(')', 1)[1].split()
            t += int(f[11]) + int(f[12])
        except Exception:
            pass
    return t


def rss_mb(pid):
    t = 0
    for p in tree_pids(pid):
        try:
            for l in open(f'/proc/{p}/status'):
                if l.startswith('VmRSS:'):
                    t += int(l.split()[1])
        except Exception:
            pass
    return t / 1024


HZ = os.sysconf('SC_CLK_TCK')


class Meter:
    """Foreign CPU = machine busy (user+nice+system) minus what our server tree and waited children used. Unit: cores."""

    def __init__(self, server_pid=None):
        self.spid = server_pid

    def __enter__(self):
        self.t0 = time.perf_counter()
        self.b0 = cpu_busy_jiffies()
        self.r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
        self.sp = tree_pids(self.spid) if self.spid else []
        self.s0 = proc_jiffies(self.sp)
        return self

    def __exit__(self, *a):
        dt = time.perf_counter() - self.t0
        r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        ours_children = ((r1.ru_utime + r1.ru_stime) - (self.r0.ru_utime + self.r0.ru_stime)) * HZ
        ours_server = proc_jiffies(self.sp) - self.s0
        total = cpu_busy_jiffies() - self.b0
        self.foreign_cores = max(0.0, (total - ours_children - ours_server) / HZ / dt)
        self.wall = dt


QUIET_S = float(os.environ.get('QUIET_S', 3 if Q else 30))
GATE_WAIT = float(os.environ.get('GATE_WAIT', 20 if Q else 900))
FOREIGN_MAX = 0.5


def quiet_gate(label, thresh=0.3):
    if DRY:
        return {'quiet': None, 'waited_s': 0, 'load1': os.getloadavg()[0], 'dry_run': True}
    return _quiet_gate(label, thresh)


def _quiet_gate(label, thresh=0.3):
    """Block until the rest of the machine (other processes) has used < thresh cores for QUIET_S seconds, up to GATE_WAIT.
    Returns what it saw. /proc/loadavg is recorded too, but it includes our own previous runs, so it cannot be the criterion."""
    t0 = time.time()
    streak = None
    while True:
        b0 = cpu_busy_jiffies()
        time.sleep(1.0)
        fc = (cpu_busy_jiffies() - b0) / HZ / 1.0
        now = time.time()
        if fc < thresh:
            streak = streak or now
            if now - streak >= QUIET_S:
                return {'quiet': True, 'waited_s': round(now - t0, 1), 'load1': os.getloadavg()[0]}
        else:
            streak = None
        if now - t0 > GATE_WAIT:
            NOTES.append(f'gate timeout before {label}: machine not quiet for {GATE_WAIT:.0f}s (load1 {os.getloadavg()[0]:.1f})')
            return {'quiet': False, 'waited_s': round(now - t0, 1), 'load1': os.getloadavg()[0]}


PHASES = []


def phase_gate(label):
    if DRY:
        PHASES.append({'phase': label, 'load1_at_start': os.getloadavg()[0], 'waited_s': 0, 'ok': None, 'dry_run': True,
                       'time': time.strftime('%H:%M:%S')})
        return
    _phase_gate(label)


def _phase_gate(label):
    """Start of a measured phase: wait until the 1-minute load average is < 1.0 for QUIET_S seconds (quiet-window rule); record it.
    Inside a phase our own runs raise loadavg, so quiet_gate (foreign CPU from /proc/stat) is used there."""
    t0, streak = time.time(), None
    ok = False
    while True:
        now = time.time()
        if os.getloadavg()[0] < 1.0:
            streak = streak or now
            if now - streak >= QUIET_S:
                ok = True
                break
        else:
            streak = None
        if now - t0 > GATE_WAIT:
            fail(f'phase {label}: load1 stayed >= 1.0 for {GATE_WAIT:.0f}s (now {os.getloadavg()[0]:.2f}); timings not trustworthy')
            break
        time.sleep(1)
    PHASES.append({'phase': label, 'load1_at_start': os.getloadavg()[0], 'waited_s': round(time.time() - t0, 1), 'ok': ok,
                   'time': time.strftime('%H:%M:%S')})


def redo_if_noisy(fn):
    """Re-run a measurement (max 2 extra times) when other processes used > FOREIGN_MAX cores during it.
    Rejected attempts are kept in the result under `rejected_attempts`; nothing is dropped silently."""
    def wrap(*a, **k):
        rejected = []
        for attempt in range(3):
            r = fn(*a, **k)
            if r is None or r.get('foreign_cores', 0) <= FOREIGN_MAX or attempt == 2:
                if r is not None:
                    r['rejected_attempts'] = rejected
                    r['attempts'] = attempt + 1
                return r
            rejected.append({kk: vv for kk, vv in r.items() if kk in ('rps', 's', 'foreign_cores')})
            quiet_gate('redo')
    return wrap


# ---------------------------------------------------------------- process helpers
def sh(cmd, cwd, env, **kw):
    return subprocess.run(cmd, shell=True, cwd=cwd, env=env, executable='/bin/bash', **kw)


def spawn(cmd, cwd, env, logf, cores=None):
    full = f'exec taskset -c {cores} /bin/bash -c {shlex.quote(cmd)}' if cores else cmd
    return subprocess.Popen(['/bin/bash', '-c', full], cwd=cwd, env=env, stdout=open(logf, 'w'), stderr=subprocess.STDOUT,
                            preexec_fn=os.setsid)


def killg(p):
    try:
        os.killpg(os.getpgid(p.pid), signal.SIGTERM)
    except Exception:
        pass
    try:
        p.wait(8)
    except Exception:
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        except Exception:
            pass
        try:
            p.wait(5)
        except Exception:
            pass


def port_open(port):
    try:
        socket.create_connection(('127.0.0.1', port), 0.2).close()
        return True
    except OSError:
        return False


def get(url, timeout=10, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)
    except Exception:
        return 0, b'', {}


def wait_ready(port, limit=120, path='/'):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < limit:
        if port_open(port) and get(f'http://127.0.0.1:{port}{path}', 30)[0] in (200, 404):
            return time.perf_counter() - t0
        time.sleep(0.02)
    return None


# ---------------------------------------------------------------- sites
def sites():
    astro_dir = f'{WORK}/astro-compare'
    blood_dir = f'{WORK}/bloodstro-demo'
    bs = f'{WORK}/bin/bloodstro'
    store = f'{WORK}/store'
    xdg = f'{WORK}/xdg'
    # Keep one-off dev/preview servers attached to the measured process group.
    # Astro auto-backgrounds under coding agents unless --ignore-lock is set.
    aenv = dict(os.environ)
    benv = dict(os.environ, BLOODSTRO=bs, BLOODSTRO_STORE=store, XDG_CACHE_HOME=xdg)
    astro = dict(
        key='astro', label='Astro', dir=astro_dir, env=aenv, base=PORTS['astro'],
        build_static=f'./node_modules/.bin/astro build', build_ssr='./node_modules/.bin/astro build',
        clean_paths=[f'{astro_dir}/dist-static', f'{astro_dir}/dist-ssr', f'{astro_dir}/.astro',
                     f'{astro_dir}/node_modules/.astro', f'{astro_dir}/node_modules/.vite'],
        dist_static='dist-static', dist_ssr='dist-ssr', ssr_client='dist-ssr/client', deploy_ssr=['dist-ssr', 'node_modules'],
        preview=lambda port: f'./node_modules/.bin/astro preview --ignore-lock --host 127.0.0.1 --port {port}',
        ssr_start=lambda port: f'HOST=127.0.0.1 PORT={port} node dist-ssr/server/entry.mjs',
        dev=lambda port: f'./node_modules/.bin/astro dev --ignore-lock --host 127.0.0.1 --port {port}',
        proof_src=f'{HERE}/proof/astro-ssrproof.ts', proof_dst=f'{astro_dir}/src/pages/api/ssrproof.ts',
        ssr_env={'ASTRO_OUTPUT': 'server'})
    blood = dict(
        key='bloodstro', label='Bloodstro', dir=blood_dir, env=benv, base=PORTS['bloodstro'],
        build_static='scripts/build.sh static', build_ssr='scripts/build.sh server',
        clean_paths=[f'{blood_dir}/dist', f'{blood_dir}/.bloodstro', f'{blood_dir}/.ssr', store, xdg],
        dist_static='dist', dist_ssr='dist', ssr_client='dist/client', deploy_ssr=['dist/server', 'dist/client'],
        preview=lambda port: f'{bs} preview --ignore-lock --port {port}',
        ssr_start=lambda port: f'./dist/server --port {port}',
        dev=lambda port: f'{bs} dev --ignore-lock --port {port}',
        proof_src=f'{HERE}/proof/bloodstro-ssrproof.blood', proof_dst=f'{blood_dir}/src/pages/api/ssrproof.blood',
        ssr_env={})
    out = [astro, blood]
    return [s for s in out if not ONLY or s['key'] == ONLY]


def clean(site):
    for p in site['clean_paths']:
        shutil.rmtree(p, ignore_errors=True)
    if site['key'] == 'bloodstro':
        # keep downloaded dependencies (the analog of node_modules); everything compiled is rebuilt
        os.makedirs(f'{WORK}/xdg/blood', exist_ok=True)
        subprocess.run(['rsync', '-a', '--exclude', '.*blood-tmp-*', os.path.expanduser('~/.cache/blood/pkgs'),
                        f'{WORK}/xdg/blood/'], capture_output=True)
    left = [p for p in site['clean_paths'] if os.path.exists(p) and not p.endswith('/xdg')]
    if left:
        fail(f'{site["key"]}: clean left {left}')


def cold_state(site):
    """Evidence that a cold build starts from nothing: every clean path absent."""
    ev = {p: os.path.exists(p) for p in site['clean_paths']}
    if site['key'] == 'bloodstro':
        ev['xdg/blood (contents)'] = sorted(os.listdir(f'{WORK}/xdg/blood')) if os.path.isdir(f'{WORK}/xdg/blood') else []
    return ev


# ---------------------------------------------------------------- builds
def timed_build(site, cmd, env_extra=None):
    env = dict(site['env'], **(env_extra or {}))
    with Meter() as m:
        t0 = time.perf_counter()
        p = sh(f'/usr/bin/time -f "BENCHTIME %M %U %S" {cmd}', site['dir'], env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        dt = time.perf_counter() - t0
    if p.returncode != 0:
        fail(f'{site["key"]}: build failed ({cmd}): {p.stderr[-400:]}')
    rss = cpu = None
    m_ = re.findall(r'^BENCHTIME (\d+) ([\d.]+) ([\d.]+)$', p.stderr.strip(), re.M)
    if m_:
        rss = int(m_[-1][0]) / 1024
        cpu = float(m_[-1][1]) + float(m_[-1][2])
    return {'s': dt, 'cpu_s': cpu, 'peak_rss_mb': rss, 'rc': p.returncode, 'foreign_cores': round(m.foreign_cores, 2)}


def build_measured(site, cmd, env_extra, pre=None):
    rejected = []
    for attempt in range(3):
        if pre:
            pre()
        quiet_gate('build')
        r = timed_build(site, cmd, env_extra)
        if r['foreign_cores'] <= FOREIGN_MAX or attempt == 2:
            r['attempts'], r['rejected_attempts'] = attempt + 1, rejected
            return r
        rejected.append({'s': r['s'], 'foreign_cores': r['foreign_cores']})


def build_suite(site, kind, with_edit):
    phase_gate(f"{site['key']} {kind} builds")
    cmd = site['build_static'] if kind == 'static' else site['build_ssr']
    env_extra = site['ssr_env'] if kind == 'ssr' else {}
    out = {'command': cmd + (f' (env {env_extra})' if env_extra else '')}
    edit_path = f'{site["dir"]}/{edit_rel(site)}'
    orig = open(edit_path, 'rb').read()
    try:
        log(site['key'], kind, 'cold builds', BUILD_RUNS)
        cold = []
        cold_evidence = None
        for i in range(BUILD_RUNS):
            def pre_cold(i=i):
                nonlocal cold_evidence
                clean(site)
                if i == 0:
                    cold_evidence = cold_state(site)
            cold.append(build_measured(site, cmd, env_extra, pre_cold))
        out['cold'] = {'runs': cold, 'cleaned_paths_exist_before_build': cold_evidence}
        log(site['key'], kind, 'warm builds')
        warm = []
        for i in range(BUILD_RUNS):
            warm.append(build_measured(site, cmd, env_extra))
        out['warm'] = {'runs': warm}
        if with_edit:
            log(site['key'], kind, 'edit-one-post builds')
            ed = []
            for i in range(BUILD_RUNS):
                def pre_edit():
                    open(edit_path, 'wb').write(orig)
                    with open(edit_path, 'ab') as f:
                        f.write(f'\n\nedit-{uuid.uuid4().hex}\n'.encode())
                ed.append(build_measured(site, cmd, env_extra, pre_edit))
            out['edit_one_post'] = {'runs': ed}
    finally:
        open(edit_path, 'wb').write(orig)
    for k in ('cold', 'warm', 'edit_one_post'):
        if k in out:
            out[k]['s'] = stats([r['s'] for r in out[k]['runs']])
            out[k]['peak_rss_mb'] = stats([r['peak_rss_mb'] for r in out[k]['runs']])
            out[k]['cpu_s'] = stats([r.get('cpu_s') for r in out[k]['runs']])
    # final build so the served output is current
    r = timed_build(site, cmd, env_extra)
    return out


# ---------------------------------------------------------------- nginx (ONE config for both frameworks)
NGINX_TMPL = """worker_processes 3; daemon off; pid @TMP@/nginx.pid; error_log @TMP@/err.log;
events { worker_connections 4096; }
http {
  access_log off; sendfile on; tcp_nopush on; tcp_nodelay on; keepalive_timeout 65; keepalive_requests 1000000;
  open_file_cache max=2000 inactive=60s; open_file_cache_valid 60s; open_file_cache_min_uses 1; open_file_cache_errors on;
  include /etc/nginx/mime.types;
  gzip on; gzip_comp_level 5; gzip_min_length 256; gzip_types text/css application/javascript application/json application/xml image/svg+xml;
  gzip_static on;
  server {
    listen 127.0.0.1:@PORT@; root @ROOT@; error_page 404 /404.html;
    location / { try_files $uri $uri.html $uri/index.html =404; }
  }
}
"""
NGINX_SHA = hashlib.sha256(NGINX_TMPL.encode()).hexdigest()[:16]


def start_nginx(root, port, tmp, cores=SRV_CORES):
    os.makedirs(tmp, exist_ok=True)
    conf = NGINX_TMPL.replace('@TMP@', tmp).replace('@PORT@', str(port)).replace('@ROOT@', root)
    open(f'{tmp}/nginx.conf', 'w').write(conf)
    return spawn(f'nginx -e {tmp}/err.log -c {tmp}/nginx.conf', tmp, os.environ, f'{tmp}/out.log', cores)


# ---------------------------------------------------------------- load generators
def paths_url(base, paths):
    return [f'{base}{p}' for p in paths]


@redo_if_noisy
def run_wrk(base_port, paths, dur, server_pid, conns=CONNS):
    env = dict(os.environ, BENCH_PATHS=','.join(paths))
    cmd = ['taskset', '-c', LOAD_CORES, 'wrk', '-t3', f'-c{conns}', f'-d{dur}s', '--latency', '-s', f'{HERE}/lua/load.lua',
           f'http://127.0.0.1:{base_port}/']
    peak = rss_mb(server_pid)
    with Meter(server_pid) as m:
        w = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        while w.poll() is None:
            peak = max(peak, rss_mb(server_pid))
            time.sleep(0.5)
        txt = w.stdout.read()
    # wrk was reaped by Popen.poll(), so RUSAGE_CHILDREN includes it
    mj = re.search(r'BENCHJSON (\{.*\})', txt)
    if not mj:
        fail(f'wrk produced no result: {txt[-300:]}')
        return None
    j = json.loads(mj.group(1))
    secs = j['duration_us'] / 1e6
    n = j['requests']
    return {'tool': 'wrk', 'rps': n / secs, 'bytes_per_s': j['bytes'] / secs, 'bytes_per_response': j['bytes'] / n if n else 0,
            'requests': n, 'c2xx': j['c2xx'], 'c3xx': j['c3xx'], 'c4xx': j['c4xx'], 'c5xx': j['c5xx'],
            'socket_errors': j['err_connect'] + j['err_read'] + j['err_write'] + j['err_timeout'],
            'lat_ms': {'mean': j['lat_mean'] / 1000, 'p50': j['p50'] / 1000, 'p75': j['p75'] / 1000, 'p90': j['p90'] / 1000,
                       'p99': j['p99'] / 1000, 'p999': j['p999'] / 1000, 'max': j['lat_max'] / 1000},
            'rss_peak_mb': peak, 'foreign_cores': round(m.foreign_cores, 2), 'duration_s': secs, 'conns': conns}


OHA = f'{HERE}/tools/oha'


@redo_if_noisy
def run_oha(base_port, paths, dur, server_pid, conns=CONNS):
    urlfile = f'{WORK}/oha-urls.txt'
    open(urlfile, 'w').write('\n'.join(f'http://127.0.0.1:{base_port}{p}' for p in paths) + '\n')
    cmd = ['taskset', '-c', LOAD_CORES, OHA, '-z', f'{dur}s', '-c', str(conns), '--no-tui', '--output-format', 'json']
    cmd += ['--urls-from-file', urlfile] if len(paths) > 1 else [f'http://127.0.0.1:{base_port}{paths[0]}']
    with Meter(server_pid) as m:
        o = subprocess.run(cmd, capture_output=True, text=True)
    try:
        d = json.loads(o.stdout)
    except Exception:
        fail(f'oha produced no JSON: {o.stderr[-300:]}')
        return None
    s = d['summary']
    sc = d['statusCodeDistribution']
    ok = sum(v for k, v in sc.items() if k.startswith('2'))
    tot = sum(sc.values())
    lp = d['latencyPercentiles']
    return {'tool': 'oha', 'rps': s['requestsPerSec'], 'bytes_per_s': s['sizePerSec'], 'bytes_per_response': s['sizePerRequest'],
            'requests': tot, 'c2xx': ok, 'c4xx': sum(v for k, v in sc.items() if k.startswith('4')),
            'c5xx': sum(v for k, v in sc.items() if k.startswith('5')), 'c3xx': sum(v for k, v in sc.items() if k.startswith('3')),
            'socket_errors': sum(v for k, v in d['errorDistribution'].items() if 'deadline' not in k),
            'lat_ms': {'mean': s['average'] * 1000, 'p50': lp['p50'] * 1000, 'p75': lp['p75'] * 1000, 'p90': lp['p90'] * 1000,
                       'p99': lp['p99'] * 1000, 'p999': lp['p99.9'] * 1000, 'max': s['slowest'] * 1000},
            'foreign_cores': round(m.foreign_cores, 2), 'duration_s': s['total'], 'conns': conns}


def check_load(vname, scen, r, expected_404_share):
    if r is None:
        return
    if r['socket_errors']:
        fail(f'{vname} {scen}: {r["socket_errors"]} socket errors')
    if r['c5xx']:
        fail(f'{vname} {scen}: {r["c5xx"]} 5xx responses')
    bad = r['c4xx'] + r['c3xx']
    share = bad / max(1, r['requests'])
    if abs(share - expected_404_share) > 0.02:
        fail(f'{vname} {scen}: non-2xx share {share:.3f}, expected {expected_404_share:.3f}')


def load_suite(srvs):
    """Interleaved A/B: for each scenario and tool, runs alternate between the sites (A,B,B,A,...) so drifting background load
    from other processes hits both equally. All servers of the group are up (idle ones use no CPU)."""
    mixed = [p for p, _ in ROUTES]
    for sv in srvs:
        sv.S['load'] = {}
    if os.environ.get('NO_LOAD') == '1':  # dry runs of the pipeline: start, route checks, proof and first-byte rows only
        return
    scenarios = [('single:/', ['/']), ('single:/blog/why-static-first', ['/blog/why-static-first']), ('mixed:15routes', mixed)]
    for scen, paths in scenarios:
        for tool, fn in (('wrk', run_wrk), ('oha', run_oha)):
            if tool == 'oha' and scen == 'single:/blog/why-static-first':
                continue
            log(srvs[0].vname, scen, tool)
            res = {sv.key: [] for sv in srvs}
            gates = {}
            for sv in srvs:
                gates[sv.key] = quiet_gate(scen)
                fn(sv.port, paths, WARM, sv.proc.pid)  # warmup: not a measurement, not recorded
            for i in range(RUNS):
                order = srvs if i % 2 == 0 else srvs[::-1]
                for sv in order:
                    n404 = sum(1 for p in paths if sv.S['routes'][p]['got'] >= 400)
                    r = fn(sv.port, paths, DUR, sv.proc.pid)
                    check_load(sv.key, f'{scen} {tool}', r, n404 / len(paths))
                    if r:
                        res[sv.key].append(r)
            for sv in srvs:
                runs = res[sv.key]
                sv.S['load'].setdefault(scen, {})[tool] = {
                    'paths': paths, 'warmup_s': WARM, 'gate': gates[sv.key], 'order': 'interleaved A/B', 'runs': runs,
                    'rps': stats([r['rps'] for r in runs]), 'bytes_per_s': stats([r['bytes_per_s'] for r in runs]),
                    'bytes_per_response': stats([r['bytes_per_response'] for r in runs]),
                    'p50_ms': stats([r['lat_ms']['p50'] for r in runs]), 'p99_ms': stats([r['lat_ms']['p99'] for r in runs]),
                    'foreign_cores': stats([r['foreign_cores'] for r in runs]),
                    'rss_peak_mb': stats([r.get('rss_peak_mb') for r in runs])}


# ---------------------------------------------------------------- route table + content sanity
def route_check(port):
    R = {}
    base = f'http://127.0.0.1:{port}'
    for path, want in ROUTES:
        st, body, hd = get(base + path)
        ok = st in (200, 404) if want == 'any' else st == want
        ct = hd.get('Content-Type', hd.get('content-type', ''))
        sane = True
        if st == 200 or (want == 'any'):
            if path.endswith('.xml'):
                sane = body.lstrip().startswith(b'<?xml') or b'<rss' in body[:200] or b'<urlset' in body[:300]
            elif path.endswith('.json'):
                try:
                    sane = isinstance(json.loads(body), list) and len(json.loads(body)) > 5
                except Exception:
                    sane = False
            else:
                sane = b'</html>' in body.lower() and b'<title' in body.lower()
        R[path] = {'expected': want, 'got': st, 'ok': ok, 'sane_body': sane, 'bytes': len(body), 'content_type': ct}
        if not ok or not sane:
            fail(f'route {path}: status {st} (want {want}) sane={sane}')
    return R


# ---------------------------------------------------------------- SSR proof
def ssr_proof(port, site, S, static=False):
    base = f'http://127.0.0.1:{port}'
    toks = [uuid.uuid4().hex for _ in range(20)]
    seen, counters, rids = 0, [], []
    for t in toks:
        st, body, hd = get(f'{base}/api/ssrproof?t={t}')
        if st == 200 and t.encode() in body:
            seen += 1
            m = re.search(rb'(?:counter["=:\s]+)(\d+)', body)
            if m:
                counters.append(int(m.group(1)))
    for _ in range(10):
        st, body, hd = get(f'{base}/')
        rids.append({k.lower(): v for k, v in hd.items()}.get('x-request-id'))
    P = {'tokens_sent': len(toks), 'tokens_echoed': seen, 'counters': counters, 'page_request_ids': rids}
    if static:
        P['expect'] = 'no echo (static files cannot execute code)'
        if seen:
            fail(f'{site["key"]} static: proof endpoint answered, so the check does not discriminate')
    else:
        P['expect'] = 'every token echoed; counters strictly vary/increase; page responses carry per-request ids'
        if seen != len(toks):
            fail(f'{site["key"]} SSR: only {seen}/{len(toks)} per-request tokens echoed')
        if len(set(counters)) < 2:
            fail(f'{site["key"]} SSR: request counter did not change across requests: {counters}')
        # the demo's middleware stamps every page response; a fixture without middleware opts out (fixture.json)
        if REQUEST_ID_CHECK and (not all(rids) or len(set(rids)) < 2):
            fail(f'{site["key"]} SSR: page `/` responses lack varying X-Request-Id: {rids}')
        cl = f'{site["dir"]}/{site["ssr_client"]}'
        htmls = [os.path.join(r, f) for r, _, fs in os.walk(cl) for f in fs if f.endswith('.html')]
        P['prerendered_html_files_in_client_dir'] = len(htmls)
        if htmls:
            fail(f'{site["key"]} SSR: client dir contains prerendered html: {htmls[:3]}')
    S['ssr_proof'] = P


# ---------------------------------------------------------------- variants
class Srv:
    pass


def start_server(site, vname, start_cmd, port, cores, static_nginx=False, nginx_root=None, tmp=None):
    sv = Srv()
    sv.site, sv.vname, sv.port, sv.key = site, vname, port, f'{site["key"]}:{vname}'
    sv.S = {'server_cmd': start_cmd or f'nginx -c {tmp}/nginx.conf', 'server_cores': cores, 'load_cores': LOAD_CORES}
    S = sv.S
    quiet_gate('start')
    if static_nginx:
        sv.proc = start_nginx(nginx_root, port, tmp, cores)
    else:
        sv.proc = spawn(start_cmd, site['dir'], site['env'], f'{WORK}/{site["key"]}-{vname}.log', cores)
    rdy = wait_ready(port, 90)
    S['start_to_ready_s'] = rdy
    if rdy is None:
        fail(f'{sv.key}: server never became ready; see {WORK}/{site["key"]}-{vname}.log')
        killg(sv.proc)
        return None
    S['routes'] = route_check(port)
    S['rss_idle_mb'] = rss_mb(sv.proc.pid)
    S['processes'] = len(tree_pids(sv.proc.pid))
    if vname.startswith('ssr'):
        ssr_proof(port, site, S)
    elif static_nginx:
        ssr_proof(port, site, S, static=True)
    xs = []
    for _ in range(100):
        o_ = subprocess.run(['curl', '-s', '-o', '/dev/null', '-w', '%{time_starttransfer}', f'http://127.0.0.1:{port}/'],
                            capture_output=True, text=True).stdout
        xs.append(float(o_) * 1000)
    S['ttfb_ms'] = stats(xs)
    return sv


def weight_suite(sv):
    log(sv.key, 'page weight + island checks')
    base = f'http://127.0.0.1:{sv.port}'
    wp = ','.join(WEIGHT_PAGES)
    sv.S['weight'] = json.loads(subprocess.check_output(['node', f'{HERE}/weight.mjs', base, wp], text=True))
    for k, v in sv.S['weight']['island_checks'].items():
        if not v and ISLAND_CHECKS:
            fail(f'{sv.key}: island check {k} failed')
    if 'lighthouse' not in SKIP:
        log(sv.key, 'lighthouse')
        sv.S['lighthouse'] = json.loads(subprocess.check_output(
            ['node', f'{HERE}/lh.mjs', base, '/,/blog/why-static-first', '1' if Q else '3'], text=True))


def serve_group(ss, vname, out_key, SR, mk, weight=False):
    """Start one server per site, measure them interleaved, stop them. mk(site) -> kwargs for start_server."""
    phase_gate(f'serve {vname}')
    srvs = []
    try:
        for site in ss:
            sv = start_server(site, vname, **mk(site))
            if sv:
                srvs.append(sv)
        if srvs:
            load_suite(srvs)
            if weight and 'weight' not in SKIP:
                for sv in srvs:
                    weight_suite(sv)
    finally:
        for sv in srvs:
            killg(sv.proc)
            SR[sv.site['key']].setdefault(out_key, {'variants': {}})['variants'][vname] = sv.S
        time.sleep(0.5)


def dist_size(site, rel_list):
    """Deploy folder size; `*_without_precompressed` leaves out .gz/.br copies (Astro writes none, Bloodstro writes both)."""
    tot = n = tot_np = n_np = 0
    for rel in rel_list:
        base = f'{site["dir"]}/{rel}'
        fps = [base] if os.path.isfile(base) else [os.path.join(r, f) for r, _, fs in os.walk(base) for f in fs]
        for fp in fps:
            if not os.path.islink(fp):
                f = os.path.basename(fp)
                sz = os.path.getsize(fp)
                tot += sz
                n += 1
                if not (f.endswith('.gz') or f.endswith('.br')):
                    tot_np += sz
                    n_np += 1
    return {'bytes': tot, 'files': n, 'bytes_without_precompressed': tot_np, 'files_without_precompressed': n_np}


# ---------------------------------------------------------------- dev server
def poll_edit(port, edit_path, token_prefix='POLL'):
    """Append a unique token to the post, then GET the post every 5 ms until the token is in the body."""
    token = f'{token_prefix}{uuid.uuid4().hex}'
    url = f'http://127.0.0.1:{port}{EDIT_URL}'
    t0 = time.perf_counter()
    with open(edit_path, 'ab') as f:
        f.write(f'\n\n{token}\n'.encode())
    polls = errors = 0
    while time.perf_counter() - t0 < 90:
        polls += 1
        st, body, _ = get(url, 5)
        if st == 0:
            errors += 1
        if st == 200 and token.encode() in body:
            return {'s': time.perf_counter() - t0, 'polls': polls, 'connection_errors': errors}
        time.sleep(0.005)
    fail(f'dev edit token never appeared on {url}')
    return {'s': None, 'polls': polls, 'connection_errors': errors}


def dev_suite(site):
    phase_gate(f"{site['key']} dev")
    port = site['base'] + 4
    edit_path = f'{site["dir"]}/{edit_rel(site)}'
    orig = open(edit_path, 'rb').read()
    D = {'command': site['dev'](port), 'cold_runs': []}
    try:
        for i in range(DEV_RUNS):
            log(site['key'], 'dev cold run', i)
            clean(site)
            quiet_gate('dev')
            p = spawn(site['dev'](port), site['dir'], site['env'], f'{WORK}/{site["key"]}-dev.log')
            t0 = time.perf_counter()
            try:
                ready = wait_ready(port, 180)
                if ready is None:
                    fail(f'{site["key"]} dev did not start')
                    continue
                url = f'http://127.0.0.1:{port}{EDIT_URL}'
                t = time.perf_counter(); get(url, 90); first = time.perf_counter() - t
                t = time.perf_counter(); get(url, 90); second = time.perf_counter() - t
                time.sleep(1)
                e = poll_edit(port, edit_path)
                D['cold_runs'].append({'start_to_200_s': ready, 'first_request_s': first, 'second_request_s': second,
                                       'first_edit_after_start': e, 'rss_idle_mb': rss_mb(p.pid)})
            finally:
                open(edit_path, 'wb').write(orig)
                killg(p)
                time.sleep(1)
        for k in ('start_to_200_s', 'first_request_s', 'second_request_s', 'rss_idle_mb'):
            D[k] = stats([r[k] for r in D['cold_runs']])
        D['first_edit_s'] = stats([r['first_edit_after_start']['s'] for r in D['cold_runs']])
        # warm session: caches kept, repeated edits polled at 5 ms, then Playwright for the browser reload event
        log(site['key'], 'dev warm session')
        quiet_gate('dev')
        p = spawn(site['dev'](port), site['dir'], site['env'], f'{WORK}/{site["key"]}-dev.log')
        try:
            if wait_ready(port, 180) is None:
                fail(f'{site["key"]} dev (warm) did not start')
                return D
            time.sleep(2)
            polls = []
            for i in range(DEV_RUNS):
                time.sleep(1.5)
                polls.append(poll_edit(port, edit_path))
                open(edit_path, 'wb').write(orig)
                time.sleep(1.5)
            D['warm_edit_polls'] = polls
            D['warm_edit_s'] = stats([x['s'] for x in polls])
            D['warm_edit_connection_errors'] = stats([x['connection_errors'] for x in polls])
            open(edit_path, 'wb').write(orig)
            time.sleep(3)
            if 'devreload' in SKIP:
                B = {'runs': [], 'transports': {}}
            else:
                o = subprocess.run(['node', f'{HERE}/devreload.mjs', f'http://127.0.0.1:{port}', EDIT_URL, edit_path, str(DEV_RUNS)],
                                   capture_output=True, text=True, cwd=HERE)
                try:
                    B = json.loads(o.stdout)
                except Exception:
                    fail(f'{site["key"]} devreload.mjs failed: {o.stderr[-300:]}')
                    B = {'runs': [], 'transports': {}}
            D['browser'] = {'runs': B['runs'], 'transports': {k: sorted(set(v)) if isinstance(v, list) else v for k, v in B['transports'].items()},
                            'token_in_dom_s': stats([r['token_in_dom_ms'] / 1000 for r in B['runs'] if r.get('token_in_dom_ms')]),
                            'load_event_s': stats([r['load_event_ms'] / 1000 for r in B['runs'] if r.get('load_event_ms')]),
                            'full_reload_runs': sum(1 for r in B['runs'] if r.get('full_reload'))}
            if 'devreload' not in SKIP and (len(B['runs']) != DEV_RUNS or any(r.get('timeout') for r in B['runs'])):
                fail(f'{site["key"]} browser reload check: timeouts {B["runs"]}')
        finally:
            open(edit_path, 'wb').write(orig)
            killg(p)
    finally:
        open(edit_path, 'wb').write(orig)
    return D


# ---------------------------------------------------------------- machine info
def o(c):
    try:
        return subprocess.check_output(c, shell=True, text=True, stderr=subprocess.STDOUT, executable='/bin/bash').strip()
    except Exception as e:
        return None


def machine():
    gov = o('cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null')
    pkg = lambda d, n: json.load(open(f'{d}/node_modules/{n}/package.json'))['version']
    ad = f'{ROOT}/astro-compare'
    bs = f'{WORK}/bin/bloodstro'
    return {
        'date_utc': o('date -u +%FT%TZ'), 'kernel': o('uname -srvm'), 'os': o('. /etc/os-release; echo $PRETTY_NAME'),
        'cpu_model': o("lscpu | sed -n 's/^Model name: *//p'"), 'cpus': os.cpu_count(), 'lscpu': o('lscpu'),
        'cpu_governor': gov or 'not exposed (no cpufreq sysfs; virtualized: ' + str(o('systemd-detect-virt')) + ')',
        'virt': o('systemd-detect-virt'), 'meminfo': o('grep -E "MemTotal|SwapTotal" /proc/meminfo'),
        'loadavg_at_start': o('cat /proc/loadavg'), 'ulimit_n': o('ulimit -n'),
        'node': o('node -v'), 'npm': o('npm -v'), 'track': os.environ.get('TRACK', 'stock'),
        'bun': o(f'{os.environ.get("BUN", os.path.expanduser("~/.bun/bin/bun"))} --version 2>/dev/null'),
        'astro': pkg(ad, 'astro'), 'astrojs_node': pkg(ad, '@astrojs/node'), 'astrojs_mdx': pkg(ad, '@astrojs/mdx'),
        'blood': o('blood --version 2>&1 | head -1'), 'bloodstro_cli': o(f'{bs} --help 2>&1 | head -1'),
        'bloodstro_binary_sha256': (hashlib.sha256(open(bs, 'rb').read()).hexdigest()[:16] if os.path.exists(bs) else None),
        # final.sh measures a clean `git archive` of this revision; without final.sh, the working tree (dirty flag)
        'bloodstro_git': (os.environ['BENCH_REV'] + ' (clean snapshot)') if os.environ.get('BENCH_REV') else o(f'git -C {ROOT} rev-parse --short HEAD') + (' (dirty)' if o(f'git -C {ROOT} status --porcelain bloodstro bloodstro-demo | head -1') else ''),
        'nginx': o('nginx -v 2>&1'), 'nginx_config_sha256_prefix': NGINX_SHA, 'wrk': o('wrk --version 2>&1 | head -1'),
        'oha': o(f'{OHA} --version'), 'oha_sha256': (hashlib.sha256(open(OHA, 'rb').read()).hexdigest()[:16] if os.path.exists(OHA) else None),
        'bun': o(f'{os.environ.get("BUN") or os.path.expanduser("~/.bun/bin/bun")} --version'), 'bun_path': os.environ.get('BUN') or os.path.expanduser('~/.bun/bin/bun'),
        'chromium': o('ls ~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome | head -1 | xargs -I{} {} --version'),
        'playwright': pkg(HERE, 'playwright'), 'lighthouse': pkg(HERE, 'lighthouse'),
        'python': sys.version.split()[0], 'taskset': o('taskset --version | head -1'),
        'pinning': f'server cores {SRV_CORES}, load generator cores {LOAD_CORES}',
        'params': {'serve_runs': RUNS, 'build_runs': BUILD_RUNS, 'load_seconds': DUR, 'warmup_seconds': WARM, 'connections': CONNS,
                   'dev_runs': DEV_RUNS, 'quick': Q},
    }


def tree_hash(path):
    h = hashlib.sha256()
    for r, ds, fs in os.walk(path):
        ds.sort()
        for f in sorted(fs):
            fp = os.path.join(r, f)
            h.update(os.path.relpath(fp, path).encode())
            h.update(open(fp, 'rb').read())
    return h.hexdigest()[:16]


def prepare_astro():
    src = f'{FIXTURE}/astro' if FIXTURE else f'{SRC}/astro-compare'
    subprocess.run(['rsync', '-a', '--delete', '--exclude', 'dist-static', '--exclude', 'dist-ssr', '--exclude', '.astro',
                    '--exclude', 'node_modules', f'{src}/', f'{WORK}/astro-compare/'], check=True)
    # a clean checkout has no node_modules: use the repo's installed one through an overlay of symlinks, with local .astro/.vite
    # caches (clean() removes node_modules/.astro and node_modules/.vite; a bare symlink to a shared install would delete there)
    src_nm = os.path.realpath(f'{ROOT}/astro-compare/node_modules')
    nm = f'{WORK}/astro-compare/node_modules'
    if os.path.islink(nm):
        os.unlink(nm)
    os.makedirs(nm, exist_ok=True)
    for name in os.listdir(src_nm):
        dst = f'{nm}/{name}'
        if name in ('.astro', '.vite'):
            os.makedirs(dst, exist_ok=True)
        elif not os.path.lexists(dst):
            os.symlink(f'{src_nm}/{name}', dst)
    a, b = f'{src}/package-lock.json', f'{ROOT}/astro-compare/package-lock.json'
    if not FIXTURE and os.path.exists(a) and os.path.exists(b) and open(a, 'rb').read() != open(b, 'rb').read():
        NOTES.append('astro-compare/package-lock.json at the benchmarked revision differs from the installed node_modules')


def prepare_bloodstro():
    os.makedirs(f'{WORK}/bin', exist_ok=True)
    src = os.environ.get('BLOODSTRO', f'{ROOT}/bloodstro/cli/out/bloodstro')
    shutil.copy2(src, f'{WORK}/bin/bloodstro')
    src = f'{FIXTURE}/bloodstro' if FIXTURE else f'{SRC}/bloodstro-demo'
    subprocess.run(['rsync', '-a', '--delete', '--exclude', 'dist', '--exclude', '.bloodstro', '--exclude', '.ssr',
                    f'{src}/', f'{WORK}/bloodstro-demo/'], check=True)


def rebuild(site, kind):
    clean(site)
    env_extra = site['ssr_env'] if kind == 'ssr' else {}
    return timed_build(site, site['build_static'] if kind == 'static' else site['build_ssr'], env_extra)


def main():
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(143))
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(f'{HERE}/results', exist_ok=True)
    open(f'{HERE}/.running', 'w').write(f'{os.getpid()} final.py started {time.ctime()}\n')
    ss = sites()
    # the tuned track measures Bloodstro here (same flow as stock) and the tuned Astro deployments in astro_tuned.run
    main_ss = [s for s in ss if s['key'] == 'bloodstro'] if TRACK == 'tuned' else ss
    if any(s['key'] == 'bloodstro' for s in ss):
        prepare_bloodstro()
    if any(s['key'] == 'astro' for s in ss):
        prepare_astro()
    R = {'machine': machine(), 'track': TRACK, 'sites': {}}
    R['snapshots'] = {s['key']: {'src_tree_sha256_prefix': tree_hash(f'{s["dir"]}/src'),
                                 'public_tree_sha256_prefix': tree_hash(f'{s["dir"]}/public'),
                                 'posts': len(os.listdir(f'{s["dir"]}/{POSTS_DIR}')) if os.path.isdir(f'{s["dir"]}/{POSTS_DIR}') else 0} for s in ss}
    SR = {s['key']: {'label': s['label']} for s in main_ss}
    R['sites'] = SR
    try:
        for site in main_ss:
            os.makedirs(site['dir'], exist_ok=True)
            site['proof_installed'] = False
        if 'build' not in SKIP:
            for site in main_ss:
                SR[site['key']]['build'] = {'static': build_suite(site, 'static', True)}
        if 'static' not in SKIP:
            for site in main_ss:
                rebuild(site, 'static')
                SR[site['key']]['static'] = {'size': dist_size(site, [site['dist_static']]), 'variants': {}}
            serve_group(main_ss, 'nginx', 'static', SR, lambda site: dict(
                start_cmd=None, port=site['base'], cores=SRV_CORES, static_nginx=True,
                nginx_root=f'{site["dir"]}/{site["dist_static"]}', tmp=f'{WORK}/nginx-{site["key"]}'), weight=True)
            serve_group(main_ss, 'own-preview', 'static', SR, lambda site: dict(
                start_cmd=site['preview'](site['base'] + 1), port=site['base'] + 1, cores=SRV_CORES))
        if 'ssr' not in SKIP:
            for site in main_ss:
                os.makedirs(os.path.dirname(site['proof_dst']), exist_ok=True)
                shutil.copy2(site['proof_src'], site['proof_dst'])
            if 'build' not in SKIP:
                for site in main_ss:
                    SR[site['key']]['build']['ssr'] = build_suite(site, 'ssr', False)
            for site in main_ss:
                rebuild(site, 'ssr')
                SR[site['key']]['ssr'] = {'size': dist_size(site, site['deploy_ssr']), 'variants': {}}
            serve_group(main_ss, 'ssr-3cores', 'ssr', SR, lambda site: dict(
                start_cmd=site['ssr_start'](site['base'] + 2), port=site['base'] + 2, cores=SRV_CORES))
            serve_group(main_ss, 'ssr-1core', 'ssr', SR, lambda site: dict(
                start_cmd=site['ssr_start'](site['base'] + 3), port=site['base'] + 3, cores=SRV_CORES.split('-')[0]))
            for site in main_ss:
                try:
                    os.remove(site['proof_dst'])
                except OSError:
                    pass
        if 'dev' not in SKIP:
            for site in main_ss:
                SR[site['key']]['dev'] = dev_suite(site)
        if 'variants' not in SKIP and any(s['key'] == 'astro' for s in ss):
            astro_site = [s for s in ss if s['key'] == 'astro'][0]
            if TRACK == 'tuned':
                import astro_tuned
                astro_tuned.run(sys.modules[__name__], astro_site, SR, VSKIP)
            else:
                import astro_variants
                astro_variants.run(sys.modules[__name__], astro_site, SR, VSKIP)
    finally:
        for site in ss:
            try:
                os.remove(site['proof_dst'])
            except OSError:
                pass
        try:
            os.remove(f'{HERE}/.running')
        except OSError:
            pass
        R['phases'] = PHASES
        R['failures'] = FAILS
        R['notes'] = NOTES
        json.dump(R, open(RESULT, 'w'), indent=1)
        log(f'wrote {os.path.relpath(RESULT, HERE)}; failures:', len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
