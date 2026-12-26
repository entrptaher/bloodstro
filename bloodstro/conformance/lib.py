"""Black-box harness for the Bloodstro conformance suite.

Each fixture is a tiny project generated into a temp dir, built with the real CLI, served with
`bloodstro preview` (or `dev`) and probed with curl / raw sockets.
"""
import os, re, socket, subprocess, sys, shutil, time, json, threading, signal, itertools
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.environ.get("BS_REPO_ROOT") or os.path.dirname(os.path.dirname(HERE))
os.environ.setdefault("BS_REPO_ROOT", REPO_ROOT)

# ---------------------------------------------------------------- hermetic run directory
# Every run owns one directory ~/.cache/bs-conformance-runs/<CONF_RUN_ID>: fixtures (CONF_TMP), the CLI workspace (BS_WS),
# the compile store (BLOODSTRO_STORE, with its gc.lock flock file), TMPDIR, logs and lock files. Two runs with different
# CONF_RUN_IDs share nothing. CONF_RUN_ID defaults to <pid>-<timestamp>; run.sh and run.py export it so child processes agree.
# The directory is removed at the end of a run without failures (run.py); a failed run keeps it for the repro.
RUN_ID = os.environ.setdefault("CONF_RUN_ID", "%d-%s" % (os.getpid(), time.strftime("%Y%m%d-%H%M%S")))
if not re.fullmatch(r"[A-Za-z0-9._-]+", RUN_ID) or RUN_ID in (".", ".."):
    raise SystemExit("CONF_RUN_ID must match [A-Za-z0-9._-]+ (got %r)" % RUN_ID)
RUN_ROOT = os.environ.get("CONF_RUN_ROOT", os.path.expanduser("~/.cache/bs-conformance-runs"))
RUN_DIR = os.path.join(RUN_ROOT, RUN_ID)
LOCK_DIR = os.path.join(RUN_DIR, "locks")
LOG_DIR = os.path.join(RUN_DIR, "logs")
_RUN_DIR_NEW = not os.path.exists(RUN_DIR)
for _d in (RUN_DIR, LOCK_DIR, LOG_DIR, os.path.join(RUN_DIR, "tmp"), os.path.join(RUN_DIR, "tmpdir")):
    os.makedirs(_d, exist_ok=True)
if not os.path.exists(os.path.join(RUN_DIR, "run.pid")):
    open(os.path.join(RUN_DIR, "run.pid"), "w").write("%d\n" % os.getpid())
# Defaults only: an explicit CONF_TMP / BS_WS / BLOODSTRO_STORE (shared on purpose) wins.
os.environ.setdefault("CONF_TMP", os.path.join(RUN_DIR, "tmp"))
os.environ.setdefault("BS_WS", os.path.join(RUN_DIR, "ws"))
os.environ.setdefault("BLOODSTRO_STORE", os.path.join(RUN_DIR, "store"))
os.environ.setdefault("TMPDIR", os.path.join(RUN_DIR, "tmpdir"))     # mktemp / node os.tmpdir() / blood scratch stay inside the run

# ---------------------------------------------------------------- framework snapshot
# The CLI compiles every fixture against the framework sources (rt/, islands/, content/, extras/, cli/assets) of
# BLOODSTRO_HOME. The live checkout is edited by other agents while a run goes on (a half-written rt/src/util.blood
# failed 107 checks in one run), so a run uses its own copy in RUN_DIR/fw, taken once at the start:
#   CONF_FW=worktree (default)  rsync of the working tree (your uncommitted edits included)
#   CONF_FW=<git rev>, e.g. HEAD  `git archive <rev>` (committed code only; other agents' uncommitted edits cannot leak in),
#                                 plus the untracked build products FW_PRODUCTS from the working tree
# With a <git rev>, run.py re-executes the snapshot's own conformance/run.py (areas, lib and fixtures of that rev too) and
# writes its RESULTS.md / FAILURES.md to this checkout's conformance/out (CONF_OUT). An explicit BLOODSTRO_HOME skips the snapshot. The CLI binary is copied to RUN_DIR/fw/cli/out/bloodstro too (another run
# may replace conformance/out/bloodstro mid-run).
FW_SRC = os.path.dirname(HERE)
FW_EXCLUDE = ["/cli/out", "/conformance/out", "/editor", "/docs", "node_modules", ".bloodstro", ".blood", ".venv", "__pycache__"]
FW_PRODUCTS = ["db/out", "extras/assets/dist"]
FW_MODE = os.environ.get("CONF_FW", "worktree")


def _snapshot_framework(dst):
    if os.path.isdir(os.path.join(dst, "rt", "src")):
        return  # already taken by run.sh (same CONF_RUN_ID)
    os.makedirs(dst, exist_ok=True)
    if FW_MODE == "worktree":
        cmd = ["rsync", "-a", "--delete"] + ["--exclude=" + e for e in FW_EXCLUDE] + [FW_SRC + "/", dst + "/"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("conformance: framework snapshot failed: %s" % r.stderr)
        return
    repo = os.path.dirname(FW_SRC)
    rel = os.path.basename(FW_SRC)
    arch = subprocess.run(["git", "-C", repo, "archive", "--format=tar", FW_MODE, rel], capture_output=True)
    if arch.returncode:
        raise SystemExit("conformance: CONF_FW=%s: git archive failed: %s" % (FW_MODE, arch.stderr.decode()[:300]))
    tx = subprocess.run(["tar", "-x", "--strip-components=1", "-C", dst], input=arch.stdout, capture_output=True)
    if tx.returncode:
        raise SystemExit("conformance: CONF_FW=%s: tar failed: %s" % (FW_MODE, tx.stderr.decode()[:300]))
    for rp in ["editor", "docs"]:
        shutil.rmtree(os.path.join(dst, rp), ignore_errors=True)
    for rp in FW_PRODUCTS:
        src = os.path.join(FW_SRC, rp)
        if os.path.isdir(src) and not os.path.exists(os.path.join(dst, rp)):
            subprocess.run(["rsync", "-a", src + "/", os.path.join(dst, rp) + "/"], check=True)


def _seed_default():
    """The seed the CLI would pick for the live checkout (build.blood seed_dir): cli/out/seed, else ~/.cache/bloodstro/seed."""
    local = os.path.join(FW_SRC, "cli", "out", "seed")
    return local if os.path.exists(os.path.join(local, "toolchain")) else os.path.expanduser("~/.cache/bloodstro/seed")


FW_DIR = os.path.join(RUN_DIR, "fw")
if not os.environ.get("BLOODSTRO_HOME"):
    _snapshot_framework(FW_DIR)
    os.environ["BLOODSTRO_HOME"] = FW_DIR
    os.environ.setdefault("BLOODSTRO_SEED", _seed_default())     # read only: copied into the private store's databases
def _default_cli_bin():
    # Prefer the freshest of cli/scripts/build.sh output and the run.sh copy, so running
    # `python3 run.py` after a manual build.sh never tests a stale binary.
    cands = [p for p in (os.path.join(FW_SRC, "cli", "out", "bloodstro"), os.path.join(HERE, "out", "bloodstro")) if os.path.isfile(p)]
    return max(cands, key=os.path.getmtime) if cands else os.path.join(HERE, "out", "bloodstro")


_bin_src = os.environ.get("BLOODSTRO") or _default_cli_bin()
BIN = os.path.join(os.environ["BLOODSTRO_HOME"], "cli", "out", "bloodstro")
if os.path.realpath(_bin_src) != os.path.realpath(BIN) and os.path.isfile(_bin_src):
    if os.environ["BLOODSTRO_HOME"].startswith(RUN_DIR):
        os.makedirs(os.path.dirname(BIN), exist_ok=True)
        shutil.copy2(_bin_src, BIN + ".tmp")
        os.replace(BIN + ".tmp", BIN)
    else:
        BIN = _bin_src
os.environ["BLOODSTRO"] = BIN
TMP = os.environ["CONF_TMP"]
ASTRO_DIR = os.environ.get("ASTRO_DIR") or os.path.join(REPO_ROOT, "astro-compare")
ENV = dict(os.environ, PATH=os.path.expanduser("~/.blood/bin") + ":" + os.environ["PATH"])
# esbuild (TypeScript in scripts): the CLI needs the binary. Found once here so every area sees it (before, only compiler_scripts and
# demo_compare looked, and a demo_* area run alone failed to build); an explicit ESBUILD wins.
if not ENV.get("ESBUILD"):
    import glob as _glob
    _es = shutil.which("esbuild") or next(iter(sorted(_glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/esbuild/bin/esbuild")))), "")
    if _es:
        os.environ["ESBUILD"] = ENV["ESBUILD"] = _es


def shrink_run_dir(d):
    """A failed run keeps its fixtures and logs; the store, CLI workspace, TMPDIR and framework snapshot go (GBs)."""
    for sub in ("store", "ws", "tmpdir", "fw"):
        p = os.path.join(d, sub)
        if os.path.realpath(p).startswith(os.path.realpath(RUN_ROOT) + os.sep):
            shutil.rmtree(p, ignore_errors=True)


def prune_old_runs(hours=None):
    """Removes kept run directories older than CONF_KEEP_HOURS (24) whose run (the pid in a <pid>-<time> id, or a
    .pid file) is gone. Only ~/.cache/bs-conformance-runs/* is touched."""
    hours = float(os.environ.get("CONF_KEEP_HOURS", "24")) if hours is None else hours
    now = time.time()
    try:
        names = os.listdir(RUN_ROOT)
    except OSError:
        return
    for n in names:
        d = os.path.join(RUN_ROOT, n)
        if n == RUN_ID or not os.path.isdir(d) or os.path.islink(d):
            continue
        try:
            pid = int(open(os.path.join(d, "run.pid")).read().strip() or 0)
        except (OSError, ValueError):
            m = re.match(r"(\d+)-\d{8}-\d{6}$", n)
            pid = int(m.group(1)) if m else 0
        if pid and os.path.exists("/proc/%d" % pid):
            continue
        if now - os.path.getmtime(d) > hours * 3600:
            shutil.rmtree(d, ignore_errors=True)


def run_path(*parts):
    """A path under the run directory (scratch files, logs, locks of an area)."""
    p = os.path.join(RUN_DIR, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def link_node_modules(src, dst):
    """node_modules for a twin project: a real directory of symlinks to the entries of `src`. A plain symlink to the shared
    directory made every twin build write its .astro/data-store.json and .vite cache into the SAME place (a real race
    between parallel agents); here those two are created fresh inside the run."""
    os.makedirs(dst, exist_ok=True)
    for e in os.listdir(src):
        if e in (".astro", ".vite", ".cache"):
            continue
        t = os.path.join(dst, e)
        if not os.path.lexists(t):
            os.symlink(os.path.join(src, e), t)


# ---------------------------------------------------------------- ports
# Each area owns PORTS_PER_AREA consecutive ports: PORT_ROOT + PORT_OFFSET + PORTS_PER_AREA * <index of the area among areas/*.py>.
# Slots 0..PORTS_PER_AREA-5 are handed out round-robin by next_port(); the last 4 are fixed_port(area, 0..3) (Astro twin etc.).
# CONF_PORT_OFFSET shifts everything (default 0): the whole table spans PORT_SPAN_ALL ports, so give a second concurrent run an
# offset that is a multiple of 3000 (e.g. 3000, 6000).
PORT_ROOT = int(os.environ.get("CONF_PORT_ROOT", "20000"))
PORT_OFFSET = int(os.environ.get("CONF_PORT_OFFSET", "0"))
PORTS_PER_AREA = 20
PORT_SPAN_ALL = 3000
_AREAS = sorted(f[:-3] for f in os.listdir(os.path.join(HERE, "areas")) if f.endswith(".py"))
_port_lock = threading.Lock()
_port_next = {}


def _ephemeral_low():
    try:
        return int(open("/proc/sys/net/ipv4/ip_local_port_range").read().split()[0])
    except (OSError, ValueError, IndexError):
        return 32768


# Ports inside the kernel's ephemeral range get taken by outgoing connections (curl, node) at random: an offset of 12000
# put rt_cache's Astro twin on 34336 and it failed EADDRINUSE. Refuse such offsets up front.
_PORT_TOP = PORT_ROOT + PORT_OFFSET + PORTS_PER_AREA * (len(_AREAS) + 1)
if PORT_ROOT + PORT_OFFSET < 1024 or _PORT_TOP > _ephemeral_low():
    if _RUN_DIR_NEW:
        shutil.rmtree(RUN_DIR, ignore_errors=True)
    raise SystemExit("conformance: CONF_PORT_OFFSET=%d puts ports %d-%d outside 1024..%d (below the ephemeral range); use 0, 3000, 6000 or 9000"
                     % (PORT_OFFSET, PORT_ROOT + PORT_OFFSET, _PORT_TOP - 1, _ephemeral_low() - 1))


def area_base(area):
    """First port of `area`. Unknown names (a helper module, a test) share the last block."""
    i = _AREAS.index(area) if area in _AREAS else len(_AREAS)
    return PORT_ROOT + PORT_OFFSET + PORTS_PER_AREA * i


def _caller_area():
    f = sys._getframe(2)
    while f is not None:
        n = f.f_globals.get("__name__", "")
        if n in _AREAS and not n.startswith("_"):
            return n
        f = f.f_back
    return "lib"


def next_port(area=None):
    """Next fixture port of `area` (default: the calling area module), cycling through its private block."""
    area = area or _caller_area()
    with _port_lock:
        n = _port_next.get(area, 0)
        _port_next[area] = n + 1
    return area_base(area) + n % (PORTS_PER_AREA - 4)


def fixed_port(area, k=0):
    """One of the 4 fixed ports of an area (an Astro twin server, a mock): stable per area, shifted by CONF_PORT_OFFSET."""
    return area_base(area) + PORTS_PER_AREA - 4 + k


def listeners():
    """{port: (pid, command)} of every TCP listener (ss -ltnpH); pid 0 when the owner is not visible to this user."""
    out = {}
    try:
        txt = subprocess.run(["ss", "-ltnpH"], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return out
    for ln in txt.splitlines():
        f = ln.split()
        if len(f) < 4:
            continue
        try:
            port = int(f[3].rsplit(":", 1)[1])
        except (ValueError, IndexError):
            continue
        m = re.search(r'users:\(\("([^"]*)",pid=(\d+)', ln)
        out[port] = (int(m.group(2)) if m else 0, m.group(1) if m else "?")
    return out


def port_owner(port):
    """'pid 123 (node)' when something listens on `port`, else ''."""
    o = listeners().get(port)
    if o is None:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
        except OSError:
            return ""
        return "an unknown process"
    pid, comm = o
    if not pid:
        return "a process of another user (pid not visible)"
    try:
        cmd = open("/proc/%d/cmdline" % pid, "rb").read().replace(b"\0", b" ").decode("utf-8", "replace").strip()[:120]
    except OSError:
        cmd = comm
    return "pid %d (%s)" % (pid, cmd or comm)


def check_port_free(port):
    """Raises PortInUse naming the owner when `port` is taken (called before every server start and by run.py up front)."""
    who = port_owner(port)
    if who:
        raise PortInUse("port %d is already in use by %s; pick another CONF_PORT_OFFSET (now %d) or stop that process"
                        % (port, who, PORT_OFFSET))


class PortInUse(RuntimeError):
    pass


def kill_leftovers(port, under):
    """SIGKILLs processes started with `--port <port>` whose cwd is under `under` (sharded server children that outlived the
    CLI). Matches by exact arguments and working directory, never by pattern, so another agent's process cannot be hit."""
    me = os.getpid()
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == me:
            continue
        try:
            args = open("/proc/%s/cmdline" % d, "rb").read().split(b"\0")
            if b"--port" not in args or str(port).encode() not in args:
                continue
            if not os.path.realpath(os.readlink("/proc/%s/cwd" % d)).startswith(os.path.realpath(under)):
                continue
            os.kill(int(d), signal.SIGKILL)
        except (OSError, ValueError):
            pass


RESULTS = []          # dicts
_rlock = threading.Lock()


class Resp:
    def __init__(self, status, headers, body, raw_head=""):
        self.status, self.headers, self.body, self.raw_head = status, headers, body, raw_head

    @property
    def text(self):
        return self.body.decode("utf-8", "replace")

    def h(self, name):
        return self.headers.get(name.lower(), "")

    def __repr__(self):
        return f"<{self.status} {self.h('content-type')} {self.text[:200]!r}>"


def parse_response(data):
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    m = re.match(r"HTTP/\S+ (\d+)", lines[0])
    status = int(m.group(1)) if m else 0
    headers = {}
    for ln in lines[1:]:
        if ":" in ln:
            k, v = ln.split(":", 1)
            headers.setdefault(k.strip().lower(), v.strip())
    return Resp(status, headers, body, head.decode("latin-1"))


class Site:
    """A built fixture project plus its running server."""

    def __init__(self, name, files, output="server", base="", config_extra="", trailing="", redirects=None,
                 mode="preview", build_args=()):
        self.name, self.files, self.output, self.base = name, files, output, base
        self.config_extra, self.trailing, self.redirects = config_extra, trailing, redirects or []
        self.mode, self.build_args = mode, list(build_args)
        self.dir = os.path.join(TMP, name)
        self.port = next_port()
        self.proc = None
        self.build_ok = False
        self.build_log = ""
        self.start_error = ""
        self.build_ms = 0

    # ---- generation
    def config_text(self):
        red = ", ".join(
            'bloodstro.rt.Redirect { from: "%s", to: "%s"%s }' % (f, t, (", status: %d" % s) if s else "")
            for (f, t, s) in self.redirects)
        lines = ["namespace site.config", "", "pub fn config() -> bloodstro.rt.Config {", "    bloodstro.rt.Config {",
                 '        site: "https://fixture.test"',
                 "        output: .%s" % ("Server" if self.output == "server" else "Static")]
        if self.base:
            lines.append('        base: "%s"' % self.base)
        if self.trailing:
            lines.append("        trailing_slash: .%s" % self.trailing)
        if self.redirects:
            lines.append("        redirects: [%s]" % red)
        if self.config_extra:
            lines.append(self.config_extra)
        lines += ["    }", "}", ""]
        return "\n".join(lines)

    def generate(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(self.dir)
        files = dict(self.files)
        if "bloodstro.config.blood" not in files:
            files["bloodstro.config.blood"] = self.config_text()
        for rel, text in files.items():
            p = os.path.join(self.dir, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            mode = "wb" if isinstance(text, bytes) else "w"
            with open(p, mode) as f:
                f.write(text)

    def build(self):
        self.generate()
        t0 = time.time()
        for attempt in range(6):
            if attempt:
                time.sleep(4)
            r = subprocess.run([BIN, "build", *self.build_args], cwd=self.dir, env=ENV, capture_output=True, text=True,
                               timeout=600)
            self.build_log = (r.stdout or "") + (r.stderr or "")
            if r.returncode == 0 or "superseded" not in self.build_log:
                break
        self.build_ms = int((time.time() - t0) * 1000)
        self.build_ok = r.returncode == 0
        return self.build_ok

    def start(self):
        if not self.build_ok:
            return False
        args = [BIN, self.mode, "--port", str(self.port)]
        try:
            check_port_free(self.port)
        except PortInUse as e:
            self.start_error = str(e)
            return False
        self.logf = open(os.path.join(self.dir, "server.log"), "w")
        self.proc = subprocess.Popen(args, cwd=self.dir, env=ENV, stdout=self.logf, stderr=subprocess.STDOUT,
                                     start_new_session=True)
        for _ in range(1200 if self.mode == "dev" else 200):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        return False

    def stop(self):
        if self.proc:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except Exception:
                pass
            try:
                self.proc.wait(5)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
            # sharded server children may outlive the CLI (matched by exact args + cwd, not by pattern)
            kill_leftovers(self.port, self.dir)
            self.proc = None

    # ---- requests
    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    def req(self, path, method="GET", headers=None, data=None, args=(), follow=False):
        cmd = ["curl", "-s", "-i", "--path-as-is", "--max-time", "20", "-X", method, *args]
        if method == "HEAD":
            cmd = ["curl", "-s", "-I", "--path-as-is", "--max-time", "20", *args]
        if follow:
            cmd.append("-L")
        for k, v in (headers or {}).items():
            cmd += ["-H", "%s: %s" % (k, v)]
        stdin = None
        if data is not None:
            cmd += ["--data-binary", "@-"]
            stdin = data.encode() if isinstance(data, str) else data
        cmd.append(self.url + path)
        r = subprocess.run(cmd, capture_output=True, timeout=60, input=stdin)
        if not r.stdout:
            return Resp(0, {}, b"", "curl exit %d" % r.returncode)
        # skip 100-continue / proxy preludes
        data_ = r.stdout
        return parse_response(data_)

    def get(self, path, **kw):
        return self.req(path, **kw)

    def raw(self, payload, timeout=10, read_all=True):
        """Send raw bytes, return the raw response bytes (b'' on reset/close)."""
        s = socket.create_connection(("127.0.0.1", self.port), timeout=timeout)
        try:
            s.sendall(payload)
        except OSError:
            pass
        s.settimeout(timeout)
        chunks = []
        try:
            while True:
                b = s.recv(65536)
                if not b:
                    break
                chunks.append(b)
                if not read_all:
                    break
                if b"\r\n\r\n" in b"".join(chunks) and b"content-length" not in b"".join(chunks).lower() and False:
                    break
                # stop once headers + declared body arrived
                joined = b"".join(chunks)
                if b"\r\n\r\n" in joined:
                    head, _, body = joined.partition(b"\r\n\r\n")
                    m = re.search(rb"(?i)content-length:\s*(\d+)", head)
                    if m and len(body) >= int(m.group(1)):
                        break
        except (socket.timeout, ConnectionResetError, OSError):
            pass
        finally:
            s.close()
        return b"".join(chunks)

    def raw_status(self, payload, **kw):
        d = self.raw(payload, **kw)
        m = re.match(rb"HTTP/\S+ (\d+)", d)
        return int(m.group(1)) if m else 0

    def alive(self):
        try:
            return self.get("/").status != 0
        except Exception:
            return False

    def file(self, rel):
        p = os.path.join(self.dir, rel)
        return open(p, "rb").read() if os.path.isfile(p) else None


# ---------------------------------------------------------------- recording
# Browser checks (Chromium/Playwright) run only with BS_VISUAL=1 (the browser test phase) and only when a browser driver exists;
# otherwise each one is recorded as a SKIP (skip=True, ok=False): counted separately, never a pass and never a failure.
VISUAL = os.environ.get("BS_VISUAL") == "1"
SKIP_WHY = "needs a browser: set BS_VISUAL=1"
BROWSER_PY = os.path.join(HERE, "..", "islands", ".venv", "bin", "python")
if not os.path.exists(BROWSER_PY):
    BROWSER_PY = os.path.join(REPO_ROOT, "bloodstro", "islands", ".venv", "bin", "python")


def _have_chromium():
    root = os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or os.path.expanduser("~/.cache/ms-playwright")
    return os.path.isdir(root) and any(n.startswith("chromium") for n in os.listdir(root))


def browser_ready():
    """BS_VISUAL=1 and a Playwright driver (islands/.venv) with Chromium installed."""
    return VISUAL and os.path.exists(BROWSER_PY) and _have_chromium()


def browser_skip_why():
    if not VISUAL:
        return SKIP_WHY
    return "needs a browser: set BS_VISUAL=1 (set, but no Playwright Chromium: %s or ~/.cache/ms-playwright missing)" % BROWSER_PY


# ---------------------------------------------------------------- one headless Chromium at a time, with a memory cap
# Every area runs its browser probe as subprocess.run([<islands/.venv python>, ...]). With BS_VISUAL=1 such calls (and only those)
# go through _browser_run: a flock on RUN_DIR/locks/browser.lock (one probe, so one Chromium, at a time), no DISPLAY (headless
# only), its own session so the whole process group can be killed, and a watchdog that kills the group when its summed RSS
# passes BS_BROWSER_MAX_MB (default 3072). On timeout the group is killed too (no stray chrome processes).
import fcntl
BROWSER_MAX_MB = int(os.environ.get("BS_BROWSER_MAX_MB", "3072"))


def _same_path(p):
    """Path with its directory resolved but the final name kept (the venv python is a symlink to the system python)."""
    p = os.path.abspath(os.fspath(p))
    return os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))


_BROWSER_PY_ABS = _same_path(BROWSER_PY)
_orig_run = subprocess.run


def _group_rss_mb(pgid):
    kb = 0
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            if os.getpgid(int(pid)) != pgid:
                continue
            for line in open("/proc/%s/status" % pid):
                if line.startswith("VmRSS:"):
                    kb += int(line.split()[1])
        except (OSError, ValueError):
            pass
    return kb // 1024


def _kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except OSError:
        pass


def _browser_run(args, **kw):
    cap = kw.pop("capture_output", False)
    if cap:
        kw["stdout"] = kw["stderr"] = subprocess.PIPE
    timeout = kw.pop("timeout", None)
    kw.pop("check", None)
    inp = kw.pop("input", None)
    if inp is not None:
        kw["stdin"] = subprocess.PIPE
    env = dict(kw.pop("env", None) or os.environ)
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    with open(os.path.join(LOCK_DIR, "browser.lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        pr = subprocess.Popen(args, env=env, start_new_session=True, **kw)
        done, killed = threading.Event(), []

        def watch():
            while not done.wait(1.0):
                mb = _group_rss_mb(pr.pid)
                if mb > BROWSER_MAX_MB:
                    killed.append(mb)
                    _kill_group(pr.pid)
                    return
        th = threading.Thread(target=watch, daemon=True)
        th.start()
        try:
            out, err = pr.communicate(inp, timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(pr.pid)
            pr.communicate()
            raise
        finally:
            done.set()
            _kill_group(pr.pid)      # stray chrome children
        if killed:
            msg = "browser probe killed: group RSS %d MB > BS_BROWSER_MAX_MB=%d" % (killed[0], BROWSER_MAX_MB)
            err = (err + msg) if isinstance(err, str) else (err or b"") + msg.encode()
        return subprocess.CompletedProcess(args, pr.returncode, out, err)


def _run_with_browser_guard(args, *a, **kw):
    if VISUAL and isinstance(args, (list, tuple)) and args and isinstance(args[0], (str, os.PathLike)) \
            and _same_path(args[0]) == _BROWSER_PY_ABS:
        return _browser_run(args, *a, **kw)
    return _orig_run(args, *a, **kw)


subprocess.run = _run_with_browser_guard


def skip(area, name, astro="", why=None):
    """Records one skipped check."""
    why = why or browser_skip_why()
    with _rlock:
        RESULTS.append(dict(area=area, name=name, astro=astro, expected=why, ok=False, skip=True,
                            actual="skipped: " + why, repro="", suspect=""))
    print("SKIP [%s] %s (%s)" % (area, name, why), flush=True)


def is_browser(fn):
    return getattr(fn, "browser", False)


def record(area, name, astro, expected, ok, actual, repro="", suspect=""):
    with _rlock:
        RESULTS.append(dict(area=area, name=name, astro=astro, expected=expected, ok=bool(ok),
                            actual=str(actual)[:600], repro=repro, suspect=suspect))
    print(("PASS " if ok else "FAIL ") + f"[{area}] {name}" + ("" if ok else f"\n     expected: {expected}\n     actual:   {str(actual)[:300]}"),
          flush=True)


class Suite:
    """Collects tests for one Site and runs them after build+start."""

    def __init__(self, site, area, suspect=""):
        self.site, self.area, self.suspect, self.tests = site, area, suspect, []

    def t(self, name, astro, expected, fn, suspect=None, repro=None, browser=False):
        """fn(site) -> (ok, actual). Exceptions are failures. browser=True: a SKIP unless BS_VISUAL=1 and a browser exists."""
        if browser:
            fn.browser = True
        self.tests.append((name, astro, expected, fn, suspect or self.suspect, repro))

    def run(self):
        s = self.site
        built = s.build()
        started = s.start() if built else False
        try:
            for name, astro, expected, fn, suspect, repro in self.tests:
                if is_browser(fn) and not browser_ready():
                    skip(self.area, name, astro)
                    continue
                if not built:
                    record(self.area, name, astro, expected, False,
                           "fixture did not build (%s): %s" % (s.name, tail(s.build_log)),
                           repro or ("cd %s && %s build" % (s.dir, BIN)), suspect)
                    continue
                if not started:
                    record(self.area, name, astro, expected, False, "server did not start: " + (s.start_error or tail(s.build_log)),
                           "", suspect)
                    continue
                try:
                    ok, actual = fn(s)
                except Exception as e:  # noqa
                    ok, actual = False, "exception: %r" % (e,)
                record(self.area, name, astro, expected, ok, actual,
                       repro or ("fixture %s (%s), port %d" % (s.name, s.dir, s.port)), suspect)
        finally:
            s.stop()
            _cleanup(s, self.area, [t[0] for t in self.tests])


def _cleanup(site, area, names):
    """Keep a fixture directory only when one of its tests failed (repro); /tmp is shared and small."""
    with _rlock:
        failed = any((not r["ok"]) for r in RESULTS if r["area"] == area and r["name"] in names)
    if not failed and not os.environ.get("KEEP_FIXTURES"):
        shutil.rmtree(site.dir, ignore_errors=True)


def tail(s, n=500):
    s = s.strip()
    return s[-n:]


# ---------------------------------------------------------------- assertion helpers (return (ok, actual))
def has(text, needle):
    return needle in text, ("found" if needle in text else "missing %r in %r" % (needle, text[:400]))


def lacks(text, needle):
    return needle not in text, ("absent" if needle not in text else "unexpected %r in %r" % (needle, text[:400]))


def status_is(resp, code, extra=None):
    ok = resp.status == code and (extra is None or extra(resp))
    return ok, "status %d, headers %r, body %r" % (resp.status, {k: v for k, v in list(resp.headers.items())[:8]}, resp.text[:160])


def eq(got, want):
    return got == want, repr(got)


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- semantic HTML canonical form (for Astro diffs)
from html.parser import HTMLParser
import html as _html

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Canon(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []

    def _attrs(self, attrs):
        res = []
        for k, v in attrs:
            if k.startswith("data-astro-cid") or k.startswith("data-astro-source"):
                continue
            v = "" if v is None else v
            if k == "class":
                toks = [t for t in v.split() if not re.fullmatch(r"(bs|astro)-[0-9a-z]+", t)]
                if not toks:
                    continue
                v = " ".join(toks)
            res.append('%s="%s"' % (k, v))
        return " ".join(sorted(res))

    def handle_starttag(self, tag, attrs):
        a = self._attrs(attrs)
        self.out.append("<%s%s>" % (tag, (" " + a) if a else ""))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag not in VOID:
            self.out.append("</%s>" % tag)

    def handle_data(self, data):
        d = re.sub(r"\s+", " ", data)
        if d.strip():
            self.out.append(d.strip())

    def handle_comment(self, data):
        self.out.append("<!--%s-->" % data.strip())

    def handle_decl(self, decl):
        pass


def canon(html_text):
    p = _Canon()
    p.feed(html_text)
    p.close()
    return "".join(p.out)


class Twin:
    """One shared Astro project; each snippet is a page /<id> built once."""
    def __init__(self, name):
        self.dir = os.path.join(TMP, "astro-" + name)
        self.pages = {}
        self.built = False
        self.log = ""

    def build(self, files, pages):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(os.path.join(self.dir, "src", "pages"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write("export default { devToolbar: { enabled: false } }\n")
        for rel, text in files.items():
            p = os.path.join(self.dir, "src", rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(text)
        for pid, text in pages.items():
            ext, body = text if isinstance(text, tuple) else (".astro", text)
            open(os.path.join(self.dir, "src", "pages", pid + ext), "w").write(body)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.dir, env=ENV, capture_output=True, text=True,
                           timeout=300)
        self.log = r.stdout + r.stderr
        self.built = r.returncode == 0
        for pid in pages:
            p = os.path.join(self.dir, "dist", pid, "index.html")
            self.pages[pid] = open(p).read() if os.path.exists(p) else None
        return self.built


def twin_suites(area, name, shared_astro, shared_blood, items, suspect="", extra_blood_files=None):
    """items: list of dict(id, astro, blood, [front_astro, front_blood], [expect]).
    Builds the Astro twin once; builds the Bloodstro project once, falling back to one project per item if the
    group does not compile. Returns list of Suite objects (one per project)."""
    tw = Twin(name)
    apages = {}
    for it in items:
        fa = it.get("front_astro", "")
        apages[it["id"]] = "---\n%s\n---\n%s\n" % (fa, it["astro"])
    tw.build(shared_astro, apages)

    def bfiles(its):
        fs = dict(shared_blood)
        for it in its:
            fs["src/pages/%s.bstro" % it["id"]] = "---\n%s\n---\n%s\n" % (it.get("front_blood", ""), it["blood"])
        return fs

    def add_tests(suite, its):
        for it in its:
            def fn(s, it=it):
                want_astro = tw.pages.get(it["id"])
                r = s.get("/" + it["id"])
                if r.status != 200:
                    return False, "status %d: %s" % (r.status, r.text[:200])
                ours = canon(r.text)
                if "expect" in it:
                    return ours == canon(it["expect"]), "ours=%s | want=%s" % (ours, canon(it["expect"]))
                if want_astro is None:
                    return False, "Astro twin did not build: " + tail(tw.log)
                theirs = canon(want_astro)
                return ours == theirs, "ours=%s | astro=%s" % (ours, theirs)
            suite.t(it["id"], it.get("cite", "Astro 7.5.3 output of the same template, built from the astro-compare twin"),
                    "same canonical HTML as Astro" if "expect" not in it else "literal: " + it["expect"][:120], fn,
                    suspect=it.get("suspect", suspect))

    group = Site(name, bfiles(items), output="server")
    gs = LazyGroup(area, group, items, bfiles, add_tests, suspect)
    return gs.suites()


class LazyGroup:
    """Build the group; if it does not compile, split into one project per item (done at run time)."""
    def __init__(self, area, group, items, bfiles, add_tests, suspect):
        self.area, self.group, self.items, self.bfiles, self.add_tests, self.suspect = area, group, items, bfiles, add_tests, suspect

    def suites(self):
        return [_GroupSuite(self)]


class _GroupSuite:
    def __init__(self, g):
        self.g = g
        self.site = g.group

    def run(self):
        g = self.g
        built = g.group.build()
        if built:
            s = Suite(g.group, g.area, g.suspect)
            g.add_tests(s, g.items)
            # reuse the already built group: run() would rebuild, so inline
            _run_prebuilt(s)
            return
        print("group %s failed to build, splitting: %s" % (g.group.name, tail(g.group.build_log, 300)), flush=True)
        subs = []
        for it in g.items:
            site = Site("%s-%s" % (g.group.name, it["id"]), g.bfiles([it]), output="server")
            site.port = next_port(g.area)
            su = Suite(site, g.area, g.suspect)
            g.add_tests(su, [it])
            subs.append(su)
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda s: s.run(), subs))


def _run_prebuilt(suite):
    s = suite.site
    started = s.start()
    try:
        for name, astro, expected, fn, suspect, repro in suite.tests:
            if is_browser(fn) and not browser_ready():
                skip(suite.area, name, astro)
                continue
            if not started:
                record(suite.area, name, astro, expected, False, "server did not start: " + (s.start_error or "no listener"), "", suspect)
                continue
            try:
                ok, actual = fn(s)
            except Exception as e:
                ok, actual = False, "exception: %r" % (e,)
            record(suite.area, name, astro, expected, ok, actual, repro or ("fixture %s (%s), port %d" % (s.name, s.dir, s.port)), suspect)
    finally:
        s.stop()
        _cleanup(s, suite.area, [t[0] for t in suite.tests])


if __name__ == "__main__" and sys.argv[1:] == ["--exports"]:
    # run.sh: take the snapshot and print the run's environment as shell exports
    import shlex
    for k in ("CONF_RUN_ID", "CONF_TMP", "BS_WS", "BLOODSTRO_STORE", "TMPDIR", "BLOODSTRO_HOME", "BLOODSTRO_SEED"):
        if os.environ.get(k):
            print("export %s=%s" % (k, shlex.quote(os.environ[k])))
    print("export CONF_RUN_DIR=%s" % shlex.quote(RUN_DIR))
