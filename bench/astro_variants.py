"""Astro at its best: the competitors Bloodstro must beat, measured on the same rows as the Node baseline (A1).

  A1 astro                  Astro 7.5.3 on Node (the existing 'astro' site)
  A2 astro-bun-build        the same project built with `bun --bun astro build` (build rows: cold/warm/edit time, CPU, RAM)
  A3 astro-bun-runtime      @astrojs/node standalone output served by `bun dist-ssr/server/entry.mjs`
  A3c astro-bun-adapter     the community adapter @nurodev/astro-bun (MIT), built with node, served by bun
  A4 astro-bun-compile      the SSR server compiled with `bun build --compile` (plain, --bytecode, --minify --bytecode);
                            dist-ssr/client stays beside the binary (Astro's static handler reads it from disk)
  A5 astro-bun-static       the static build served by Bun.serve (bench/bun-static.js) next to nginx
  A6 astro-a6-*             `bun build --compile --aot` of the node adapter entry and of the community adapter entry

Called from final.py main() with the module itself as `F` so every variant uses the harness' build, load and gate code.
Results land in final.json under their own site key (astro-bun-build, ...), with the same paths as 'astro' (build.static.cold,
ssr.variants.ssr-3cores, static.variants.<name>), so export.py can pick the best Astro per row.
Bun is installed per user by final.sh (~/.cache/bs-perf/bun, no system changes); the version is recorded in final.json notes."""
import os, re, shutil, subprocess

BUN_HOME = os.environ.get('BUN_HOME', os.path.expanduser('~/.cache/bs-perf/bun'))
# the 1.5 binary in ~/.bun/bin is the one measured (the system bun may be older); BUN= overrides
_USER_BUN = os.path.expanduser('~/.bun/bin/bun')
BUN = os.environ.get('BUN') or (_USER_BUN if os.access(_USER_BUN, os.X_OK) else None) or shutil.which('bun') or f'{BUN_HOME}/bin/bun'
AOT_KINDS = [('aot', '--aot'), ('aot-trim', '--aot --trim --minify'), ('aot-order', '--aot --trim --minify')]  # the last one adds --aot-order
VARIANT_KEYS = ['astro-bun-build', 'astro-bun-runtime', 'astro-bun-adapter', 'astro-bun-compile', 'astro-bun-compile-bytecode', 'astro-bun-compile-aot', 'astro-bun-static',
                'astro-a6-node-aot', 'astro-a6-node-aot-trim', 'astro-a6-node-aot-order', 'astro-a6-node-aot-restruct',

                'astro-a6-bunad-aot', 'astro-a6-bunad-aot-trim', 'astro-a6-bunad-aot-order']
LABELS = {
    'astro-bun-build': 'Astro built with Bun (A2)',
    'astro-bun-runtime': 'Astro node adapter on the Bun runtime (A3)',
    'astro-bun-adapter': 'Astro @nurodev/astro-bun on the Bun runtime (A3c)',
    'astro-bun-compile': 'Astro server, bun build --compile (A4)',
    'astro-bun-compile-bytecode': 'Astro server, bun build --compile --bytecode --format=esm (A4 bytecode)',
    'astro-bun-compile-aot': 'Astro server, bun build --compile --minify --bytecode --format=esm (A4 bytecode, not AOT)',
    'astro-bun-static': 'Astro static output on Bun.serve (A5)',
    'astro-a6-node-aot': 'Astro node adapter, bun build --compile --aot (A6a)',
    'astro-a6-node-aot-trim': 'Astro node adapter, --compile --aot --trim --minify (A6b)',
    'astro-a6-node-aot-order': 'Astro node adapter, --compile --aot --trim --minify --aot-order (A6c)',
    'astro-a6-node-aot-restruct': 'Astro node adapter, --compile --aot --trim --minify --minify-restructure',
    'astro-a6-bunad-aot': 'Astro @nurodev/astro-bun, bun build --compile --aot (A6)',
    'astro-a6-bunad-aot-trim': 'Astro @nurodev/astro-bun, --compile --aot --trim --minify (A6)',
    'astro-a6-bunad-aot-order': 'Astro @nurodev/astro-bun, --compile --aot --trim --minify --aot-order (A6)',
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
    # Astro 7 leaves the adapter's server module external; its start code walks up from import.meta.url until a directory is named
    # like the build's server folder, which never happens from node_modules (an endless loop at start, the server never listens).
    # Bundling the adapter into dist-ssr/server fixes that (the same way Astro 5 shipped it).
    t2 = t2.replace("output: ssr ? 'server' : 'static',", "output: ssr ? 'server' : 'static',\n  vite: { ssr: { noExternal: ['@nurodev/astro-bun'] } },", 1)
    if t2 == t or 'bun()' not in t2 or 'noExternal' not in t2:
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


def patch_bunad_entry(F, ep):
    """@nurodev/astro-bun 2.1.2 targets Astro 5. Three text patches in the bundled entry make it work with Astro 7.5.3 (the
    identity gate proves the answers are the Node build's):
      1. App#getAdapterLogger() -> `adapterLogger` getter
      2. App#removeBase() keeps its leading slash, so `new URL(r.removeBase(a.pathname), n)` pointed at the file system root
      3. a URL that is neither a route nor a client file goes to Astro's renderer (the 404 page), as @astrojs/node does"""
    src = open(ep).read()
    p1 = 'new App(t).getAdapterLogger()'
    p2 = 'new URL(r.removeBase(a.pathname), n)'
    p3 = ("let e = new URL(`./${r.removeBase(a.pathname)}/index.html`, n);\n\t\t\t\treturn s(a.pathname, e, n, t);")
    if all(x in src for x in (p1, p2, p3, 'return async (e, a) => {')):
        src = src.replace(p1, 'new App(t).adapterLogger')
        src = src.replace(p2, 'new URL(r.removeBase(a.pathname).replace(/^\\/+/, ``), n)')
        src = src.replace(p3, "let u = new URL(`./${r.removeBase(a.pathname).replace(/^\\/+/, ``)}/index.html`, n);\n\t\t\t\tif (!(await Bun.file(u).exists())) return r.render(e, { addCookieHeader: !0, clientAddress: SRV.requestIP(e)?.address });\n\t\t\t\treturn s(a.pathname, u, n, t);")
        src = src.replace('return async (e, a) => {', 'return async (e, a) => {\n\t\tconst SRV = a;', 1)
        open(ep, 'w').write(src)
        F.NOTES.append(f'astro-bun-adapter: @nurodev/astro-bun {adapter_version(F)} patched for Astro 7.5.3 (3 compat patches + vite.ssr.noExternal); identity-gated')
        return True
    F.NOTES.append('astro-bun-adapter: the adapter entry differs from the one the compat patches were written for; running it unpatched')
    return False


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



# ---------------------------------------------------------------- A6: bun build --compile --aot
def bun_major_minor():
    v = bun_version() or '0.0'
    try:
        return tuple(int(x) for x in v.split('.')[:2])
    except ValueError:
        return (0, 0)


def aot_compile(F, s, d, entry_rel, out, flags, extra=''):
    """`bun build --compile <flags>` of one server entry. The entry URL is pinned to the build location because @astrojs/node
    finds dist/client by walking up from import.meta.url, which is virtual inside a compiled binary (the binary runs in place and
    reads the client files from disk, as A4 does). --compile-autoload-package-json lets the binary resolve runtime externals such
    as sharp from the real node_modules (default off; without it /_image fails with MissingSharp). Returns (ok, seconds, size,
    {'codes': [TS...], 'text': build output tail})."""
    import time
    entry_url = f'file://{d}/{entry_rel}'
    t0 = time.perf_counter()
    r = subprocess.run(f'{BUN} build --compile {flags} {extra} --compile-autoload-package-json --define \'import.meta.url="{entry_url}"\' {entry_rel} --outfile {out}',
                       shell=True, cwd=d, env=s['env'], capture_output=True, text=True)
    secs = time.perf_counter() - t0
    tail = (r.stderr or '') + (r.stdout or '')
    warns = sorted(set(re.findall(r'warn: (TS\d+)', tail)))
    if r.returncode != 0:
        return False, secs, 0, {'codes': warns, 'text': tail[-1500:]}
    return True, secs, os.path.getsize(out), {'codes': warns, 'text': tail[-1500:]}


def reference_snapshot(F, astro, port):
    """Answers of the Node build (A1) to every bench URL and every client file: what each variant must reproduce byte for byte."""
    import astro_identity
    p = F.spawn(astro['ssr_start'](port), astro['dir'], astro['env'], f'{F.WORK}/astro-ref.log', F.SRV_CORES)
    try:
        if F.wait_ready(port, 60) is None:
            F.fail('A6: the Node reference server did not start')
            return None
        routes = [u for u, _ in F.ROUTES]
        snap = astro_identity.snapshot(port, routes, f'{astro["dir"]}/{astro["ssr_client"]}')
        snap.update(astro_identity.snapshot(port, astro_identity.extra_urls(port), None))
        return snap
    finally:
        F.killg(p)


def identity_gate(F, s, cmd, port, ref, client_dir):
    """Start `cmd` and compare its answers with the reference. True only when every URL matches (status, content type, md5 of the
    body with nonces stripped)."""
    import astro_identity
    p = F.spawn(cmd, s['dir'], s['env'], f'{F.WORK}/{s["key"]}-identity.log', F.SRV_CORES)
    try:
        if F.wait_ready(port, 60) is None:
            F.fail(f'{s["key"]}: server did not start for the identity check; see {F.WORK}/{s["key"]}-identity.log')
            return False, ['no start']
        got = astro_identity.snapshot(port, [u for u, _ in F.ROUTES], client_dir)
        got.update(astro_identity.snapshot(port, [u for u in ref if u not in got], None))
        bad = astro_identity.diff(ref, got)
        if bad:
            F.fail(f'{s["key"]}: {len(bad)} of {len(ref)} urls differ from the Node build, first: {bad[0]}')
        return not bad, bad
    finally:
        F.killg(p)


def order_file_for(F, s, d, entry_rel, ref, tag):
    """Profile-guided layout: build a recording executable (--aot-record-order), run the bench URL mix once against it, stop it with
    SIGTERM so it writes the order file (BUN_AOT_ORDER_OUT). Returns the path or None."""
    import signal, time
    rec = f'{d}/dist-ssr/server-{tag}-rec'
    ok, secs, size, info = aot_compile(F, s, d, entry_rel, rec, '--aot --trim --minify --aot-record-order')
    if not ok:
        F.fail(f'{tag}: recording build failed: {info.get("text", info) if isinstance(info, dict) else info}')
        return None
    order = f'{F.WORK}/{tag}.order'
    try:
        os.remove(order)
    except OSError:
        pass
    port = 4518
    env = dict(s['env'], BUN_AOT_ORDER_OUT=order, HOST='127.0.0.1', PORT=str(port))
    p = F.spawn(f'./dist-ssr/{os.path.basename(rec)}', d, env, f'{F.WORK}/{tag}-rec.log', F.SRV_CORES)
    try:
        if F.wait_ready(port, 60) is None:
            F.fail(f'{tag}: the recording executable did not start')
            return None
        import astro_identity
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
        if os.path.exists(order) and os.path.getsize(order) > 0:
            break
        time.sleep(0.1)
    try:
        os.remove(rec)
    except OSError:
        pass
    if not (os.path.exists(order) and os.path.getsize(order) > 0):
        F.fail(f'{tag}: no order file was written (BUN_AOT_ORDER_OUT)')
        return None
    return order


def a6_variants(F, astro, SR, serve_ssr, ref, site_dir, entry_rel, tagp, port_base):
    """The three A6 builds of one server entry (node adapter: tagp 'node'; community Bun adapter: 'bunad'), plus the node
    adapter's --minify-restructure check. Every variant passes the byte-identity gate before it is served."""
    import astro_identity
    kinds = list(AOT_KINDS) + ([('restruct', '--aot --trim --minify --minify-restructure')] if tagp == 'node' else [])
    order = None
    for kind, flags in kinds:
        key = f'astro-a6-{tagp}-{kind}'
        s = derive(astro, key, port_base, dir=site_dir, env=dict(astro['env'], PATH=f'{os.path.dirname(BUN)}:' + astro['env'].get('PATH', ''),
                                                                    ASTRO_TELEMETRY_DISABLED='1'))
        extra = ''
        SR[key] = {'label': LABELS.get(key, key)}
        if kind == 'aot-order':
            order = order_file_for(F, s, site_dir, entry_rel, ref, f'a6-{tagp}')
            if not order:
                SR[key]['status'] = 'no order file'
                continue
            extra = f'--aot-order={order}'
        out = f'{site_dir}/dist-ssr/server-{key}'
        ok, secs, size, info = aot_compile(F, s, site_dir, entry_rel, out, flags, extra)
        rec = {'bun': bun_version(), 'flags': f'--compile {flags} --compile-autoload-package-json {extra}'.replace('  ', ' ').strip(), 'build_s': round(secs, 2)}
        SR[key]['aot'] = rec
        if not ok:
            rec['status'] = 'build failed'
            F.fail(f'{key}: bun build --compile {flags} failed: {info.get("text", info) if isinstance(info, dict) else info}')
            continue
        rec.update(binary_bytes=size, warning_codes=info['codes'], allow_code_from_disk=False)
        if order:
            rec['order_file_bytes'] = os.path.getsize(order) if kind == 'aot-order' else None
        ok_id, bad = identity_gate(F, s, f'HOST=127.0.0.1 PORT={port_base + 6} ./dist-ssr/server-{key}', port_base + 6, ref, f'{site_dir}/dist-ssr/client')
        rec['identical_to_node'] = ok_id
        rec['urls_checked'] = len(ref)
        if not ok_id:
            rec['status'] = f'differs from the Node build on {len(bad)} urls: {bad[0]}'
            continue
        s2 = dict(s, deploy_ssr=['dist-ssr/client'])
        serve_ssr(s2, lambda port, key=key, sd=site_dir: f'cd {sd} && HOST=127.0.0.1 PORT={port} ./dist-ssr/server-{key}')
        SR[key]['ssr']['compiled_server_bytes'] = size
        sz = SR[key]['ssr']['size']
        sz['bytes_client'], sz['bytes'], sz['files'] = sz['bytes'], sz['bytes'] + size, sz['files'] + 1


def run(F, astro, SR, SKIP):
    v = bun_version()
    if not v:
        F.fail(f'variants: bun not found at {BUN} (final.sh installs it)')
        return
    F.NOTES.append(f'Astro competitor variants run on Bun {v} ({BUN}); community adapter @nurodev/astro-bun (MIT)')
    F.NOTES.append(f'bun --version = {v}; node --version = {subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip()}')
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

    # ---- Node reference snapshot for the mandatory byte-identity gate (A3, A4, A6, A3c)
    ref = None
    if ssr_ok and 'ssr' not in SKIP:
        ref = reference_snapshot(F, astro, 4519)

    def gated(key, s, cmd_for, client):
        ok_id = True
        if ref:
            ok_id, bad = identity_gate(F, s, cmd_for(s['base'] + 8), s['base'] + 8, ref, client)
            SR[key]['identical_to_node'] = ok_id
            SR[key]['urls_checked'] = len(ref)
            if not ok_id:
                SR[key]['status'] = f'differs from the Node build on {len(bad)} urls: {bad[0]}'
        return ok_id

    # ---- A3: node adapter output on the Bun runtime
    def a3():
        s = derive(astro, 'astro-bun-runtime', 4500)
        cmd = lambda port: f'HOST=127.0.0.1 PORT={port} {BUN} dist-ssr/server/entry.mjs'
        if gated('astro-bun-runtime', s, cmd, f'{astro["dir"]}/dist-ssr/client'):
            serve_ssr(s, cmd)
    if ssr_ok and 'ssr' not in SKIP:
        step('A3 bun runtime', a3)

    # ---- A4: bun build --compile
    def a4(key, flags):
        s = derive(astro, key, 4504)
        out = f'{astro["dir"]}/dist-ssr/server-{key}'
        ok, secs, size, info = aot_compile(F, s, astro['dir'], 'dist-ssr/server/entry.mjs', out, flags)
        SR[key]['compile'] = {'flags': f'--compile {flags} --compile-autoload-package-json'.strip(), 'stderr_tail': info['text'][-1200:], 'build_s': round(secs, 2)}
        if not ok:
            F.fail(f'{key}: bun build --compile failed: {info["text"][-400:]}')
            return
        F.NOTES.append(f'{key}: compiled server {size} bytes; dist-ssr/client stays beside it (Astro\'s static handler reads it from disk)')
        cmd = lambda port: f'HOST=127.0.0.1 PORT={port} ./dist-ssr/server-{key}'
        if not gated(key, s, cmd, f'{astro["dir"]}/dist-ssr/client'):
            return
        s2 = dict(s, deploy_ssr=['dist-ssr/client'])
        serve_ssr(s2, cmd)
        SR[key]['ssr']['compiled_server_bytes'] = size
        sz = SR[key]['ssr']['size']
        sz['bytes_client'], sz['bytes'], sz['files'] = sz['bytes'], sz['bytes'] + size, sz['files'] + 1
    if ssr_ok and 'ssr' not in SKIP:
        step('A4 bun build --compile', lambda: a4('astro-bun-compile', ''))
        step('A4 bun build --compile --bytecode', lambda: a4('astro-bun-compile-bytecode', '--bytecode --format=esm'))
        step('A4 bun build --compile --minify --bytecode', lambda: a4('astro-bun-compile-aot', '--minify --bytecode --format=esm'))

    # ---- A6: bun build --compile --aot of the node adapter's entry (flags, identity gate and measurement per variant)
    if ref and bun_major_minor() >= (1, 5):
        step('A6 node adapter AOT', lambda: a6_variants(F, astro, SR, serve_ssr, ref, astro['dir'], 'dist-ssr/server/entry.mjs', 'node', 4510))
    elif ssr_ok and 'ssr' not in SKIP and bun_major_minor() < (1, 5):
        F.fail(f'A6 needs bun >= 1.5 (--aot), found {bun_version()} at {BUN}')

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
            # @nurodev/astro-bun 2.1.2 targets Astro 5. Three text patches in the bundled entry make it work with Astro 7.5.3 (the
            # identity gate below proves the answers are the Node build's; without them it dies at start, then 404s every client file,
            # then answers an unmatched URL with a plain-text 404 instead of the site's 404 page):
            #  1. App#getAdapterLogger() was replaced by the `adapterLogger` getter
            #  2. App#removeBase() keeps its leading slash, so `new URL('/x.css', clientDir)` pointed at the file system root
            #  3. a URL that is neither a route nor a client file goes to Astro's renderer (the 404 page), as @astrojs/node does
            ep = f'{d}/{entry}'
            patch_bunad_entry(F, ep)
            cmd = lambda port: f'HOST=127.0.0.1 PORT={port} {BUN} {entry}'
            ok, why = probe(F, s, cmd(s['base'] + 2), s['base'] + 2)
            if not ok:
                msg = f'@nurodev/astro-bun {adapter_version(F)} builds with Astro 7.5.3 but its server does not answer ({why}); peer range is astro ^5.1.1'
                SR[s['key']]['status'] = 'incompatible: ' + msg
                F.NOTES.append('astro-bun-adapter: ' + msg)
                return
            if ref:
                ok_id, bad = identity_gate(F, s, cmd(s['base'] + 6), s['base'] + 6, ref, f'{d}/dist-ssr/client')
                SR[s['key']]['identical_to_node'] = ok_id
                if not ok_id:
                    SR[s['key']]['status'] = f'differs from the Node build on {len(bad)} urls: {bad[0]}'
                    return
            serve_ssr(s, cmd)
            if ref and bun_major_minor() >= (1, 5):
                step('A6 community adapter AOT', lambda: a6_variants(F, astro, SR, serve_ssr, ref, d, entry, 'bunad', 4510))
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
