"""Byte-identity gate for the Astro serving variants (ZERO-GAPS #44, #45).

A variant is measured only after it answers every bench URL (final.py ROUTES) and every file of dist-ssr/client with the same status,
content-type and body md5 as the reference server (the Node build, A1), after per-request values are stripped:
CSP/script nonces and request ids. Headers that legitimately differ per request (date, server-timing, x-request-id) are not compared.

usage as a module: snapshot(port, routes, client_dir) -> {url: [status, content_type, md5]}; diff(ref, got) -> [messages]
usage as a script:  astro_identity.py REF_PORT GOT_PORT [CLIENT_DIR]   (routes taken from final.py)"""
import hashlib, os, re, sys, urllib.error, urllib.request

# content type is compared by media type (Bun.file writes `text/css;charset=utf-8`, send writes `text/css; charset=utf-8`; Bun omits the charset of .webmanifest); status and body md5 must match exactly
NONCE = re.compile(rb'nonce="[^"]*"')
SKIP_FILES = ('.br', '.gz')


def _get(port, path, headers=None):
    req = urllib.request.Request(f'http://127.0.0.1:{port}{path}', headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read(), {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        return e.code, e.read(), {k.lower(): v for k, v in e.headers.items()}
    except Exception as e:  # connection refused, reset, timeout: a failure of the variant
        return 0, repr(e).encode(), {}


def client_urls(client_dir):
    out = []
    for r, _, fs in os.walk(client_dir):
        for f in sorted(fs):
            if f.endswith(SKIP_FILES):
                continue
            out.append('/' + os.path.relpath(os.path.join(r, f), client_dir).replace(os.sep, '/'))
    return sorted(out)


def extra_urls(port):
    """URLs beyond the bench mix that exercise the parts a compiler is most likely to break: the image endpoint (native sharp addon)
    with every srcset URL of /gallery, and the pages that use it or the font and markdown pipelines."""
    out = ['/gallery', '/fonts', '/hooks']
    st, body, _ = _get(port, '/gallery')
    for m in re.finditer(rb'(/_image\?[^"\s]+)', body):
        out.append(m.group(1).decode().replace('&amp;', '&').split(' ')[0])
    return sorted(set(out))


def snapshot(port, routes, client_dir=None):
    urls = list(routes) + (client_urls(client_dir) if client_dir and os.path.isdir(client_dir) else [])
    snap = {}
    for u in urls:
        st, body, hd = _get(port, u)
        snap[u] = [st, re.sub(r';\s+', ';', hd.get('content-type', '')).lower(), hashlib.md5(NONCE.sub(b'nonce=""', body)).hexdigest(), len(body)]
    return snap


def diff(ref, got):
    bad = []
    alias = lambda t: {'image/x-icon': 'image/vnd.microsoft.icon'}.get(t.split(';')[0], t.split(';')[0])  # media type only (charset parameter and spacing differ between servers); two names of the .ico type
    for u, a in ref.items():
        b = got.get(u)
        if b is None or [a[0], alias(a[1]), a[2]] != [b[0], alias(b[1]), b[2]]:
            bad.append(f'{u}: reference {a[:3]} ({a[3]} B), variant {b[:3] if b else None} ({b[3] if b else 0} B)')
    return bad


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    os.environ.setdefault('QUICK', '0')
    import final as F
    ref_port, got_port = int(sys.argv[1]), int(sys.argv[2])
    cd = sys.argv[3] if len(sys.argv) > 3 else None
    routes = [p for p, _ in F.ROUTES]
    a, b = snapshot(ref_port, routes, cd), snapshot(got_port, routes, cd)
    bad = diff(a, b)
    print(f'{len(a)} urls compared, {len(bad)} differ')
    for m in bad[:30]:
        print('  ' + m)
    sys.exit(1 if bad else 0)
