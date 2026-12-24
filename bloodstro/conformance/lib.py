"""Black-box harness for the Bloodstro conformance suite.

Each fixture is a tiny project generated into a temp dir, built with the real CLI, served with
`bloodstro preview` (or `dev`) and probed with curl / raw sockets.
"""
import os, re, socket, subprocess, sys, shutil, time, json, threading, signal, itertools
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("BLOODSTRO", os.path.join(HERE, "out", "bloodstro"))
TMP = os.environ.get("CONF_TMP", os.path.expanduser("~/.cache/bs-conformance"))
ASTRO_DIR = "/home/ubuntu/dev/astro-compare"
ENV = dict(os.environ, PATH=os.path.expanduser("~/.blood/bin") + ":" + os.environ["PATH"])

_ports = itertools.count(int(os.environ.get("CONF_PORT_BASE", "4440")))
_port_lock = threading.Lock()


def next_port():
    with _port_lock:
        # 4440-4459 is this agent's range; at most JOBS+2 sites run at once, so cycling never collides
        base = int(os.environ.get("CONF_PORT_BASE", "4440"))
        return base + (next(_ports) - base) % int(os.environ.get("CONF_PORT_SPAN", "20"))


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
            # sharded server children may outlive the CLI
            subprocess.run(["pkill", "-f", "--port %d" % self.port], capture_output=True)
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
# Browser checks (Chromium/Playwright) run only with BS_VISUAL=1 (RESUME.md PHASES) and only when a browser driver exists;
# otherwise each one is recorded as a SKIP (skip=True, ok=False): counted separately, never a pass and never a failure.
VISUAL = os.environ.get("BS_VISUAL") == "1"
SKIP_WHY = "needs a browser: set BS_VISUAL=1"
BROWSER_PY = os.path.join(HERE, "..", "islands", ".venv", "bin", "python")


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
                    record(self.area, name, astro, expected, False, "server did not start: " + tail(s.build_log),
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
        os.symlink(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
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
            suite.t(it["id"], it.get("cite", "Astro 7.5.3 output of the same template, built from /home/ubuntu/dev/astro-compare/node_modules"),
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
                record(suite.area, name, astro, expected, False, "server did not start", "", suspect)
                continue
            try:
                ok, actual = fn(s)
            except Exception as e:
                ok, actual = False, "exception: %r" % (e,)
            record(suite.area, name, astro, expected, ok, actual, repro or ("fixture %s (%s), port %d" % (s.name, s.dir, s.port)), suspect)
    finally:
        s.stop()
        _cleanup(s, suite.area, [t[0] for t in suite.tests])
