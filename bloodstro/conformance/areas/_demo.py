"""Shared helpers for the demo_*.py areas (demo-agent). Builds the REAL demo (bloodstro-demo/) and the REAL Astro twin
(astro-compare/) into $BS_DEMO_WS (default ~/.cache/bs-demo; one reused workspace each) and serves both. Not an area
(leading underscore). Ports: $BS_DEMO_PORT .. +3, default the 4 fixed ports of this block in lib.py (shifted by CONF_PORT_OFFSET)."""
import http.server, os, re, subprocess, threading, html
import lib

DEV = os.environ.get("BS_DEMO_SRC") or "/home/ubuntu/dev"
WS = os.path.expanduser(os.environ.get("BS_DEMO_WS", "~/.cache/bs-demo"))
PORTS = [int(os.environ["BS_DEMO_PORT"]) + k for k in range(4)] if os.environ.get("BS_DEMO_PORT") else [lib.fixed_port("_demo", k) for k in range(4)]
# Browser checks (Chromium/Playwright) run only in the lead's final visual phase: BS_VISUAL=1 (RESUME.md PHASES).
# Without it each one is recorded as SKIP (skip=True, ok=False): counted separately, never as a pass and never as a failure.
VISUAL = lib.browser_ready()   # BS_VISUAL=1 and Playwright Chromium (lib.browser_ready); else every browser check is a SKIP


def skip(area, name, why=None):
    """Records one skipped check (lib.RESULTS entry with skip=True); conf.sh and run-all.sh count it as SKIP."""
    lib.skip(area, name, "", why)


def browser_t(su, *args, **kw):
    """`su.t(...)` for a check that starts a browser: runs only when BS_VISUAL=1, else recorded as SKIP."""
    if lib.browser_ready():
        su.t(*args, **kw)
    else:
        skip(getattr(su, "area", "?"), args[0] if args else "?")
# typed public env read by both footers (demo_env): the demo checks build both sites with this value
EDITION = "winter 2026 edition"
lib.ENV["PUBLIC_EDITION"] = EDITION


_orig_cleanup = lib._cleanup


def _keep_demo_ws(site, area, names):
    """Demo workspaces under $BS_DEMO_WS are reused between runs (RESUME.md); other fixtures keep lib's rule."""
    if not site.dir.startswith(WS + os.sep):
        _orig_cleanup(site, area, names)


lib._cleanup = _keep_demo_ws


def sync_tracked(repo_dir, dst, keep=("dist", ".bloodstro", ".ssr", "node_modules"), delete=True):
    """Copies the files git tracks (committed or staged) under DEV/<repo_dir> into dst and removes everything else there
    except build output: another agent's untracked work in the same directory does not leak into the checks."""
    out = subprocess.run(["git", "-C", DEV, "ls-files", "-z", repo_dir], capture_output=True, check=True).stdout.decode()
    files = [f[len(repo_dir) + 1:] for f in out.split("\0") if f and os.path.exists(os.path.join(DEV, f))]
    os.makedirs(dst, exist_ok=True)
    subprocess.run(["rsync", "-a", "--files-from=-", os.path.join(DEV, repo_dir) + "/", dst + "/"], input="\n".join(files).encode(), check=True)
    if not delete:
        return
    want = set(files)
    for root, dirs, names in os.walk(dst):
        rel_root = os.path.relpath(root, dst)
        if rel_root == ".":
            dirs[:] = [d for d in dirs if d not in keep]
        for n in names:
            rel = os.path.normpath(os.path.join(rel_root, n))
            if rel not in want:
                os.remove(os.path.join(root, n))


class DemoSite(lib.Site):
    """The real demo project, synced (rsync, changed files only) into a reused workspace and built there.
    The workspace is kept after a passing run (lib._cleanup would delete it) so the next build is incremental."""
    def __init__(self, name="demo-conf", **kw):
        super().__init__(name, {}, output="static", **kw)
        self.dir = os.path.join(WS, name)
        self.port = PORTS[0]

    def generate(self):
        sync_tracked("bloodstro-demo", self.dir)
        # on-demand pages are copied in only by the server variant (demo_cookies.SsrDemo)
        import shutil
        shutil.rmtree(os.path.join(self.dir, "ondemand"), ignore_errors=True)


class AstroTwin:
    """The real Astro twin, built once per process in a reused workspace; pages are read from its dist."""
    def __init__(self, name="astro-conf"):
        self.dir = os.path.join(WS, name)
        self.built = None
        self.log = ""

    def build(self):
        if self.built is not None:
            return self.built
        sync_tracked("astro-compare", self.dir, keep=("dist-static", "dist-ssr", "node_modules", ".astro"))
        nm = os.path.join(self.dir, "node_modules")
        if not os.path.exists(nm):
            os.symlink(DEV + "/astro-compare/node_modules", nm)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.dir, env=lib.ENV, capture_output=True, text=True, timeout=600)
        self.log = r.stdout + r.stderr
        self.built = r.returncode == 0
        return self.built

    @property
    def dist(self):
        return os.path.join(self.dir, "dist-static")

    def page(self, path):
        p = os.path.join(self.dist, path.strip("/"), "index.html") if path != "/" else os.path.join(self.dist, "index.html")
        return open(p).read() if os.path.exists(p) else None


class StaticServer:
    """Serves a built directory the way a static host does for build.format=directory (`/x` -> `/x/index.html`)."""
    def __init__(self, root, port):
        class H(http.server.SimpleHTTPRequestHandler):
            def translate_path(s, path):
                path = path.split("?")[0].split("#")[0]
                f = os.path.join(root, path.strip("/"))
                if os.path.isdir(f):
                    f = os.path.join(f, "index.html")
                elif not os.path.exists(f) and os.path.exists(f + "/index.html"):
                    f += "/index.html"
                return f
            def log_message(s, *a): pass
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
        self.port = port
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.t.start()

    def stop(self):
        self.httpd.shutdown(); self.httpd.server_close()


def main_text(h):
    """Visible text of <main> (scripts, styles removed), whitespace collapsed; same rule as scripts/compare.py."""
    m = re.search(r"<main[^>]*>(.*)</main>", h, re.S)
    t = m.group(1) if m else ""
    # scripts, styles and <template> contents are not visible text
    t = re.sub(r"<(script|style|template)\b.*?</\1>", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def head_fields(h):
    f = lambda p: html.unescape((re.search(p, h) or [None, ""])[1])
    return (f(r"<title>(.*?)</title>"), f(r'name="description" content="(.*?)"'), f(r'rel="canonical" href="(.*?)"'))
