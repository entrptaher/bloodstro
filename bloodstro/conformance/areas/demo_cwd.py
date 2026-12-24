"""Demo: the server build must not depend on the working directory. Astro bundles imported data (JSON, assets, collections)
at build time, so `node dist-ssr/server/entry.mjs` serves the same pages from any cwd. The demo's server binary is started
twice: from the project directory (`bloodstro preview`) and from an empty directory elsewhere; every page of the sitemap and
the on-demand pages must answer with the same status and <main> text, and the home page must list the parity rows."""
import json, os, re, signal, socket, subprocess, time
from lib import *
import _demo
from demo_cookies import SsrDemo

OTHER = os.path.join(_demo.WS, "elsewhere")
PORT = _demo.PORTS[3]
EXTRA = ["/cookies", "/island", "/session", "/cache", "/live", "/sitemap-0.xml", "/rss.xml", "/api/posts.json"]


def start_elsewhere(site, client_flag):
    os.makedirs(OTHER, exist_ok=True)
    for _ in range(100):   # the previous run's server must have released the port
        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=0.2).close()
            time.sleep(0.1)
        except OSError:
            break
    exe = os.path.join(site.dir, "dist", "server")
    extra = ["--client", os.path.join(site.dir, "dist", "client")] if client_flag else []
    p = subprocess.Popen([exe, "--port", str(PORT)] + extra, cwd=OTHER, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=0.2).close()
            return p
        except OSError:
            time.sleep(0.1)
    return p


def facts(h):
    """What a page loads besides its text: font faces, preloads, images, stylesheets."""
    return (len(re.findall(r"@font-face", h)), len(re.findall(r'rel="preload"', h)), sorted(re.findall(r'<img [^>]*src="([^"]+)"', h)),
            len(re.findall(r'rel="stylesheet"', h)))


def get(port, path):
    out = subprocess.run(["curl", "-s", "-i", "--max-time", "10", "http://127.0.0.1:%d%s" % (port, path)], capture_output=True).stdout
    return parse_response(out)


def suites():
    s = SsrDemo()
    su = Suite(s, "demo_cwd", "bloodstro-demo src (request-time file reads), cli/rt server output")
    cache = {}

    def both(site, client_flag=False):
        key = "rows%d" % client_flag
        if key in cache:
            return cache[key]
        # the page list of the static build (in server output nothing is prerendered, so the demo's own sitemap is empty there)
        tw = _demo.AstroTwin()
        smf = os.path.join(tw.dist, "sitemap-0.xml")
        if not os.path.exists(smf):
            tw.build()
        sm = open(smf).read() if os.path.exists(smf) else ""
        paths = sorted(set(re.sub(r"^https://fieldnotes\.example", "", u) or "/" for u in re.findall(r"<loc>([^<]+)</loc>", sm))) + EXTRA
        p = start_elsewhere(site, client_flag)
        rows = []
        try:
            for path in paths:
                a, b = site.get(path), get(PORT, path)
                ta = _demo.main_text(a.text) if "<main" in a.text else a.text[:400]
                tb = _demo.main_text(b.text) if "<main" in b.text else b.text[:400]
                rows.append((path, a.status, b.status, ta == tb and facts(a.text) == facts(b.text), tb, facts(a.text), facts(b.text)))
        finally:
            try:
                os.killpg(p.pid, signal.SIGTERM)
                p.wait(5)
            except Exception:  # noqa
                pass
        cache[key] = rows
        return rows

    def same(client_flag):
        def fn(site):
            rows = both(site, client_flag)
            bad = [(r[0], r[1], r[2], r[4][:60], r[5], r[6]) for r in rows if r[1] != r[2] or not r[3]]
            return len(rows) > 30 and not bad, "%d paths, %d differ: %r; details %r" % (len(rows), len(bad), [b[0] for b in bad], bad[:3])
        return fn
    su.t("from another cwd with --client <abs dist/client>: every page the same (the demo reads no files at request time)",
         "Astro server output carries its data (build-time imports)",
         "same status, <main> text, font faces, preloads, images and stylesheets for every page", same(True),
         suspect="FRAMEWORK_BUGS #22: on-demand .md pages optimize their images at request time (content/extras imgmd)")
    su.t("from another cwd with no flags: every page the same (the server finds dist/client next to itself)",
         "node dist-ssr/server/entry.mjs resolves its client dir from its own location", "same as above", same(False),
         suspect="FRAMEWORK_BUGS #23: rt RunOpts.client defaults to cwd-relative dist/client")

    def home(site):
        h = [x for x in both(site, True) if x[0] == "/"]
        par = json.load(open(_demo.DEV + "/bloodstro-demo/src/data/parity.json"))
        want = "%d/%d checks pass" % (par["passed"], par["total"])
        rows_ok = h and all(p["title"] in h[0][4] for p in par["pages"])
        return bool(h) and h[0][2] == 200 and want in h[0][4] and bool(rows_ok) and "Bloodstro 13.2 s" in h[0][4] or False, \
            "want %r and every page title; home text from elsewhere: %r" % (want, h[0][4][:300] if h else None)
    su.t("home page from another cwd lists the parity rows and the benchmarks", "Astro: import of a JSON file is bundled", "parity totals, every row, bench numbers", home)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
