"""Build/CLI: `bloodstro new --template <minimal|blog|docs|app>` starter presets.
Each preset is scaffolded with the real CLI into this run's TMP directory, built with `bloodstro build`,
and its static files (and for `app`, its preview server on HTML and JSON POST) are checked. There is no Astro
counterpart to `bloodstro new` templates; expectations are the documented contents of each preset."""
import json, urllib.request, urllib.error
from lib import *
import lib

AREA = "scaffold_templates"
SUSPECT = "cli/src/scaffold.blood (cmd_new, scaffold presets)"


def run_cli(cwd, args, timeout=900):
    r = None
    for attempt in range(5):
        r = subprocess.run([BIN, *args], cwd=cwd, env=ENV, capture_output=True, text=True, timeout=timeout)
        if r.returncode == 0 or "superseded by a newer owner" not in (r.stdout + r.stderr):
            break
        time.sleep(4)
    return r


def read(d, rel):
    p = os.path.join(d, rel)
    return open(p, errors="replace").read() if os.path.exists(p) else ""


def http(port, path, method="GET", data=None):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, dict((k.lower(), v) for k, v in r.headers.items()), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict((k.lower(), v) for k, v in e.headers.items()), e.read().decode("utf-8", "replace")


class ScaffoldSuite:
    def __init__(self):
        self.site = Site("scaffold-templates", {}, output="static", mode="preview")
        self.names = []

    def rec(self, name, expected, fn):
        self.names.append(name)
        try:
            ok, actual = fn()
        except Exception as e:  # noqa
            ok, actual = False, "exception: %r" % (e,)
        record(AREA, name, "bloodstro new preset (self-test)", expected, ok, actual, suspect=SUSPECT)

    def scaffold(self, name, args):
        d = os.path.join(self.site.dir, name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(self.site.dir, exist_ok=True)
        r = run_cli(self.site.dir, ["new", *args], timeout=300)
        return d, r

    def run(self):
        os.makedirs(self.site.dir, exist_ok=True)

        def unknown():
            d, r = self.scaffold("bad", ["unknown-template", "--template", "nope"])
            err = r.stdout + r.stderr
            ok = r.returncode == 2 and "minimal" in err and "app" in err and not os.path.exists(os.path.join(d, "src"))
            return ok, "rc=%d, src exists=%s, %s" % (r.returncode, os.path.exists(os.path.join(d, "src")), tail(err, 200))
        self.rec("unknown --template exits 2 before writing files and lists valid names", "rc 2, no src/", unknown)

        def minimal():
            d, r = self.scaffold("minimal", ["minimal", "--template", "minimal"])
            b = run_cli(d, ["build"]) if r.returncode == 0 else r
            html = read(d, "dist/index.html")
            ok = r.returncode == 0 and b.returncode == 0 and "Hello Bloodstro" in html and "/design/components.css" in html
            return ok, "new rc=%d build rc=%d html bytes=%d %s" % (r.returncode, b.returncode, len(html), tail(b.stderr or b.stdout, 300))
        self.rec("minimal preset builds the classic starter page", "Hello Bloodstro + /design/components.css", minimal)

        def blog():
            d, r = self.scaffold("blog", ["blog", "--template", "blog"])
            b = run_cli(d, ["build"]) if r.returncode == 0 else r
            if b.returncode != 0:
                return False, "build rc=%d: %s" % (b.returncode, tail(b.stdout + b.stderr, 400))
            idx = read(d, "dist/index.html")
            post = read(d, "dist/blog/first-post/index.html")
            rss = read(d, "dist/rss.xml")
            sm = read(d, "dist/sitemap-0.xml")
            ok = ("First post" in idx and "Islands where you need them" in idx
                  and "Typed frontmatter" in post
                  and "<title>First post</title>" in rss and "https://example.com/blog/first-post" in rss
                  and "https://example.com/blog/first-post" in sm
                  and "bs-prefetch" in idx)
            return ok, "idx=%d post=%d rss=%d sitemap=%d prefetch=%s" % (len(idx), len(post), len(rss), len(sm), "bs-prefetch" in idx)
        self.rec("blog preset builds collection pages, RSS feed, sitemap and prefetch", "index + post + rss.xml + sitemap-0.xml + bs-prefetch", blog)

        def docs():
            # template flag before the positional dir exercises scaffold_dir arity handling
            d, r = self.scaffold("docs", ["--template", "docs", "docs"])
            b = run_cli(d, ["build"]) if r.returncode == 0 else r
            if b.returncode != 0:
                return False, "build rc=%d: %s" % (b.returncode, tail(b.stdout + b.stderr, 400))
            page = read(d, "dist/docs/getting-started/index.html")
            idx = read(d, "dist/index.html")
            ok = "Getting started" in page and "sidebar" in page and "Configuration" in page and "bs-router" in idx
            return ok, "docs page=%d router=%s sidebar=%s" % (len(page), "bs-router" in idx, "sidebar" in page)
        self.rec("docs preset builds sidebar chapters with view transitions and prefetch", "chapter HTML + sidebar + bs-router script", docs)

        def app():
            d, r = self.scaffold("app", ["--template=app", "app"])
            b = run_cli(d, ["build"]) if r.returncode == 0 else r
            if b.returncode != 0:
                return False, "build rc=%d: %s" % (b.returncode, tail(b.stdout + b.stderr, 400))
            if not os.path.exists(os.path.join(d, "dist/server")):
                return False, "dist/server binary missing"
            port = lib.next_port(AREA)
            logf = open(os.path.join(d, "preview.log"), "w")
            p = subprocess.Popen([BIN, "preview", "--port", str(port)], cwd=d, env=ENV, stdout=logf, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                up = False
                for _ in range(200):
                    if p.poll() is not None:
                        break
                    try:
                        socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                        up = True
                        break
                    except OSError:
                        time.sleep(0.1)
                if not up:
                    return False, "preview did not listen: %s" % tail(open(os.path.join(d, "preview.log")).read(), 300)
                s1, h1, b1 = http(port, "/?name=bloodstro")
                s2, h2, b2 = http(port, "/api/hello?name=astra")
                s3, h3, b3 = http(port, "/api/hello", method="POST", data=b"posted-body")
                ok = (s1 == 200 and "Hello, bloodstro" in b1 and h1.get("x-request-id", "").startswith("r")
                      and s2 == 200 and json.loads(b2).get("message") == "hello astra"
                      and s3 == 200 and json.loads(b3).get("message") == "posted-body")
                return ok, "page=%d api=%d post=%d mw=%s" % (s1, s2, s3, h1.get("x-request-id", ""))
            finally:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except Exception:
                    pass
                p.wait(timeout=10)
                logf.close()
                kill_leftovers(port, d)
        self.rec("app preset builds a server binary answering pages, JSON GET/POST and middleware headers", "200 HTML with middleware header, JSON GET/POST", app)

        def add_recipes():
            d, r = self.scaffold("recipes", ["recipes"])
            if r.returncode != 0:
                return False, "new rc=%d: %s" % (r.returncode, tail(r.stdout + r.stderr, 300))
            for _ in range(2):
                a = run_cli(d, ["add", "robots"])
                if a.returncode != 0:
                    return False, "add robots failed: %s" % tail(a.stdout + a.stderr, 300)
            s = run_cli(d, ["add", "sitemap"])
            b = run_cli(d, ["build"]) if s.returncode == 0 else s
            if b.returncode != 0:
                return False, "add/build failed: %s" % tail(b.stdout + b.stderr, 500)
            cfg = read(d, "bloodstro.config.blood")
            robots = read(d, "dist/robots.txt")
            sm = read(d, "dist/sitemap-0.xml")
            cnt = cfg.count("site.integrations.robots")
            ok = (cnt == 1 and "User-agent" in robots and "<urlset" in sm and "https://example.com/" in sm)
            return ok, "robots entries=%d robots.txt=%d sitemap-0=%d" % (cnt, len(robots), len(sm))
        self.rec("bloodstro add robots/sitemap writes working routes idempotently", "one robots entry, /robots.txt and sitemap-0.xml", add_recipes)

        lib._cleanup(self.site, AREA, self.names)


def suites():
    return [ScaffoldSuite()]
