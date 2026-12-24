"""Astro at its best: the competitors Bloodstro must beat, measured on the same rows as the Node baseline (A1).

  A1 astro                  Astro 7.5.3 on Node (the existing 'astro' site)
  A2 astro-bun-build        the same project built with `bun --bun astro build` (build rows: cold/warm/edit time, CPU, RAM)
  A3 astro-bun-runtime      @astrojs/node standalone output served by `bun dist-ssr/server/entry.mjs`
  A3c astro-bun-adapter     the community adapter @nurodev/astro-bun (MIT), built with node, served by bun
  A4 astro-bun-compile      the SSR server compiled with `bun build --compile` (plain) and with --minify --bytecode ("Bun AOT");
                            dist-ssr/client is embedded when the compiled server can serve it, otherwise it sits beside the binary
  A5 astro-bun-static       the static build served by Bun.serve (bench/bun-static.js) next to nginx

Called from final.py main() with the module itself as `F` so every variant uses the harness' build, load and gate code.
Results land in final.json under their own site key (astro-bun-build, ...), with the same paths as 'astro' (build.static.cold,
ssr.variants.ssr-3cores, static.variants.<name>), so export.py can pick the best Astro per row.
Bun is installed per user by final.sh (~/.cache/bs-perf/bun, no system changes); the version is recorded in final.json notes."""
import os, re, shutil, subprocess

BUN_HOME = os.environ.get('BUN_HOME', os.path.expanduser('~/.cache/bs-perf/bun'))
import shutil as _sh
BUN = os.environ.get('BUN') or _sh.which('bun') or f'{BUN_HOME}/bin/bun'
VARIANT_KEYS = ['astro-bun-build', 'astro-bun-runtime', 'astro-bun-adapter', 'astro-bun-compile', 'astro-bun-compile-aot', 'astro-bun-static']
LABELS = {
    'astro-bun-build': 'Astro built with Bun (A2)',
    'astro-bun-runtime': 'Astro node adapter on the Bun runtime (A3)',
    'astro-bun-adapter': 'Astro @nurodev/astro-bun on the Bun runtime (A3c)',
    'astro-bun-compile': 'Astro server, bun build --compile (A4)',
    'astro-bun-compile-aot': 'Astro server, bun build --compile --minify --bytecode (A4 AOT)',
    'astro-bun-static': 'Astro static output on Bun.serve (A5)',
}


def bun_version():
    try:
        return subprocess.run([BUN, '--version'], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return None


def derive(astro, key, base, **over):
    env = dict(astro['env'])
    env['PATH'] = f'{os.path.dirname(BUN)}:' + env.get('PATH', '')
    env['ASTRO_TELEMETRY_DISABLED'] = '1'
    d = dict(astro, key=key, label=LABELS[key], base=base, env=env)
    d.update(over)
    return d


def install_proof(F, site):
    os.makedirs(os.path.dirname(site['proof_dst']), exist_ok=True)
    shutil.copy2(site['proof_src'], site['proof_dst'])


def remove_proof(site):
    try:
        os.remove(site['proof_dst'])
    except OSError:
        pass


def community_adapter_site(F, astro):
    """A copy of the astro project that uses @nurodev/astro-bun instead of @astrojs/node. node_modules is an overlay of
    symlinks to the benchmark's install plus the adapter installed in its own directory (the shared install stays untouched)."""
    d = f'{F.WORK}/astro-bun-adapter'
    os.makedirs(d, exist_ok=True)
    subprocess.run(['rsync', '-a', '--delete', '--exclude', 'dist-static', '--exclude', 'dist-ssr', '--exclude', '.astro',
                    '--exclude', 'node_modules', f'{astro["dir"]}/', f'{d}/'], check=True)
    inst = f'{F.WORK}/bun-adapter-install'
    os.makedirs(inst, exist_ok=True)
    if not os.path.isdir(f'{inst}/node_modules/@nurodev/astro-bun'):
        open(f'{inst}/package.json', 'w').write('{"name":"bun-adapter-install","private":true}')
        r = subprocess.run(['npm', 'install', '--no-audit', '--no-fund', '--legacy-peer-deps', '--silent', '@nurodev/astro-bun'],
                           cwd=inst, capture_output=True, text=True)
        if r.returncode != 0:
            F.fail(f'astro-bun-adapter: npm install failed: {r.stderr[-300:]}')
            return None
    nm = f'{d}/node_modules'
    shutil.rmtree(nm, ignore_errors=True)
    os.makedirs(nm)
    base = os.path.realpath(f'{astro["dir"]}/node_modules')
    for name in os.listdir(base):
        os.symlink(f'{base}/{name}', f'{nm}/{name}')
    for name in os.listdir(f'{inst}/node_modules'):
        if name == '.bin':
            continue
        if name == '@nurodev' and os.path.lexists(f'{nm}/{name}'):
            os.remove(f'{nm}/{name}')
        if not os.path.lexists(f'{nm}/{name}'):
            # copied, not linked: a package resolves `astro` from its real location, which must be inside this node_modules
            shutil.copytree(f'{inst}/node_modules/{name}', f'{nm}/{name}', symlinks=True)
    cfg = f'{d}/astro.config.mjs'
    t = open(cfg).read()
    t2 = re.sub(r"import node from '@astrojs/node';", "import bun from '@nurodev/astro-bun';", t)
    t2 = re.sub(r"node\(\{ mode: 'standalone' \}\)", "bun()", t2)
    if t2 == t or 'bun()' not in t2:
        F.fail('astro-bun-adapter: could not rewrite astro.config.mjs for the community adapter')
        return None
    open(cfg, 'w').write(t2)
    return d


def adapter_version(F):
    try:
        import json
        return json.load(open(f'{F.WORK}/bun-adapter-install/node_modules/@nurodev/astro-bun/package.json'))['version']
    except Exception:
        return '?'


def probe(F, site, cmd, port, secs=6):
    """Start `cmd` and see whether it answers on `port` within `secs`; returns (ok, reason)."""
    p = F.spawn(cmd, site['dir'], site['env'], f'{F.WORK}/{site["key"]}-probe.log', F.SRV_CORES)
    try:
        if F.wait_ready(port, secs) is not None:
            return True, ''
        try:
            tail = open(f'{F.WORK}/{site["key"]}-probe.log').read()[-200:].strip()
        except OSError:
            tail = ''
        return False, f'no answer on port {port} after {secs}s' + (f': {tail}' if tail else '')
    finally:
        F.killg(p)


def run(F, astro, SR, SKIP):
    v = bun_version()
    if not v:
        F.fail(f'variants: bun not found at {BUN} (final.sh installs it)')
        return
    F.NOTES.append(f'Astro competitor variants run on Bun {v} ({BUN}); community adapter @nurodev/astro-bun (MIT)')
    for k in VARIANT_KEYS:
        SR[k] = {'label': LABELS[k]}
    done = []

    def step(name, fn):
        try:
            fn()
            done.append(name)
        except SystemExit:
            raise
        except Exception as e:  # a broken variant must not lose the other rows
            F.fail(f'variants: {name} failed: {type(e).__name__}: {e}')

    # ---- A2: the build run by Bun
    def a2():
        bun_astro = f'{BUN} --bun ./node_modules/.bin/astro build'
        s = derive(astro, 'astro-bun-build', 4500, build_static=bun_astro, build_ssr=bun_astro)
        if 'build' not in SKIP:
            SR[s['key']]['build'] = {'static': F.build_suite(s, 'static', True)}
            install_proof(F, s)
            SR[s['key']]['build']['ssr'] = F.build_suite(s, 'ssr', False)
            remove_proof(s)
    step('A2 bun build', a2)

    # ---- the SSR build every serving variant starts from (built by node, as final.py does for A1)
    def ssr_build():
        install_proof(F, astro)
        F.rebuild(astro, 'ssr')
    ssr_ok = True
    try:
        ssr_build()
    except Exception as e:
        ssr_ok = False
        F.fail(f'variants: SSR build for A3/A4 failed: {e}')

    def serve_ssr(site, cmd_for, size_paths=None):
        SR[site['key']]['ssr'] = {'size': F.dist_size(site, size_paths or site['deploy_ssr']), 'variants': {}}
        F.serve_group([site], 'ssr-3cores', 'ssr', SR, lambda s: dict(
            start_cmd=cmd_for(s['base'] + 2), port=s['base'] + 2, cores=F.SRV_CORES))
        F.serve_group([site], 'ssr-1core', 'ssr', SR, lambda s: dict(
            start_cmd=cmd_for(s['base'] + 3), port=s['base'] + 3, cores=F.SRV_CORES.split('-')[0]))

    # ---- A3: node adapter output on the Bun runtime
    def a3():
        s = derive(astro, 'astro-bun-runtime', 4500)
        serve_ssr(s, lambda port: f'HOST=127.0.0.1 PORT={port} {BUN} dist-ssr/server/entry.mjs')
    if ssr_ok and 'ssr' not in SKIP:
        step('A3 bun runtime', a3)

    # ---- A4: bun build --compile
    def a4(key, flags):
        s = derive(astro, key, 4504)
        out = f'{astro["dir"]}/dist-ssr/server-{key}'
        # @astrojs/node finds dist/client by walking up from import.meta.url, which is virtual inside a compiled binary: pin it to the
        # build location (the binary runs in place; the client files are read from disk beside it)
        entry_url = f'file://{astro["dir"]}/dist-ssr/server/entry.mjs'
        r = subprocess.run(f'{BUN} build --compile {flags} --define \'import.meta.url="{entry_url}"\' dist-ssr/server/entry.mjs --outfile {out}', shell=True, cwd=astro['dir'],
                           env=s['env'], capture_output=True, text=True)
        if r.returncode != 0:
            F.fail(f'{key}: bun build --compile failed: {(r.stderr or r.stdout)[-400:]}')
            return
        size = os.path.getsize(out)
        F.NOTES.append(f'{key}: compiled server {size} bytes; dist-ssr/client stays beside it (Astro\'s static handler reads it from disk)')
        s2 = dict(s, deploy_ssr=['dist-ssr/client'])
        serve_ssr(s2, lambda port: f'HOST=127.0.0.1 PORT={port} ./dist-ssr/server-{key}')
        SR[key]['ssr']['compiled_server_bytes'] = size
        sz = SR[key]['ssr']['size']
        sz['bytes_client'], sz['bytes'], sz['files'] = sz['bytes'], sz['bytes'] + size, sz['files'] + 1
    if ssr_ok and 'ssr' not in SKIP:
        step('A4 bun build --compile', lambda: a4('astro-bun-compile', ''))
        step('A4 bun build --compile --minify --bytecode', lambda: a4('astro-bun-compile-aot', '--minify --bytecode'))

    remove_proof(astro)

    # ---- A3c: community adapter (build with node, serve with bun)
    def a3c():
        d = community_adapter_site(F, astro)
        if not d:
            return
        s = derive(astro, 'astro-bun-adapter', 4504, dir=d, proof_dst=f'{d}/src/pages/api/ssrproof.ts',
                   clean_paths=[f'{d}/dist-static', f'{d}/dist-ssr', f'{d}/.astro'])
        install_proof(F, s)
        try:
            F.rebuild(s, 'ssr')
            # the adapter writes dist-ssr/server/entry.mjs like @astrojs/node; the entry file name is checked from the output
            entry = 'dist-ssr/server/entry.mjs'
            if not os.path.exists(f'{d}/{entry}'):
                cands = [os.path.join(r, f) for r, _, fs in os.walk(f'{d}/dist-ssr') for f in fs if f in ('entry.mjs', 'entry.js')]
                if not cands:
                    F.fail('astro-bun-adapter: no server entry in dist-ssr')
                    return
                entry = os.path.relpath(cands[0], d)
            cmd = lambda port: f'HOST=127.0.0.1 PORT={port} {BUN} {entry}'
            ok, why = probe(F, s, cmd(s['base'] + 2), s['base'] + 2)
            if not ok:
                msg = f'@nurodev/astro-bun {adapter_version(F)} builds with Astro 7.5.3 but its server does not answer ({why}); peer range is astro ^5.1.1'
                SR[s['key']]['status'] = 'incompatible: ' + msg
                F.NOTES.append('astro-bun-adapter: ' + msg)
                return
            serve_ssr(s, cmd)
        finally:
            remove_proof(s)
    if 'ssr' not in SKIP:
        step('A3c community adapter', a3c)

    # ---- A5: static output on Bun.serve
    def a5():
        s = derive(astro, 'astro-bun-static', 4500)
        F.rebuild(astro, 'static')
        SR[s['key']]['static'] = {'size': F.dist_size(s, [s['dist_static']]), 'variants': {}}
        root = f'{s["dir"]}/{s["dist_static"]}'
        # every Bun form is measured; export.py keeps the best one per row: fetch handler with gzip, prebuilt static routes,
        # and static routes in 3 reusePort processes (one per server core, as Bloodstro runs one worker per core)
        F.serve_group([s], 'bun-static', 'static', SR, lambda site: dict(
            start_cmd=f'{BUN} {F.HERE}/bun-static.js {root} {site["base"]}', port=site['base'], cores=F.SRV_CORES))
        F.serve_group([s], 'bun-static-routes', 'static', SR, lambda site: dict(
            start_cmd=f'{BUN} {F.HERE}/bun-static.js {root} {site["base"] + 1} routes', port=site['base'] + 1, cores=F.SRV_CORES))
        F.serve_group([s], 'bun-static-routes-3', 'static', SR, lambda site: dict(
            start_cmd=f'BUN_PROCS=3 {BUN} {F.HERE}/bun-static.js {root} {site["base"] + 2} routes', port=site['base'] + 2, cores=F.SRV_CORES))
    if 'static' not in SKIP:
        step('A5 bun static', a5)
    F.log('variants done:', ', '.join(done))
