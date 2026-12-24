"""Build/deploy: `_headers` and `_redirects` (Cloudflare Pages / Netlify syntax, what Astro's Cloudflare adapter writes),
Dockerfile and systemd unit generators, `bloodstro add`. Output is parsed and compared with what the built server
answers; the image is built when the docker daemon is reachable, the unit goes through `systemd-analyze verify`."""
from lib import *
import lib

SUSPECT = "cli/src/adapters.blood (write_deploy_files, dockerfile, systemd_unit, cmd_add), main.blood hooks (platform-deploy.py)"
AREA = "build_deploy"

PAGE = "<html><head><title>T</title></head><body><p>HOME</p></body></html>\n"
BLOG = "---\nexport prerender = true\npub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> {\n    let v: Vec<bloodstro.rt.StaticPath> = [bloodstro.rt.StaticPath.of(\"slug\", \"a\")]\n    v\n}\nlet slug = ctx.param(\"slug\")\n---\n<p>post-{slug}</p>\n"

CONFIG = """namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://fixture.test"
        output: .Server
        security_headers: true
        hsts_max_age: 3600
        redirects: [bloodstro.rt.Redirect { from: "/posts/[slug]", to: "/blog/[slug]" }, bloodstro.rt.Redirect { from: "/old", to: "/about", status: 308 }]
    }
}
"""

FILES = {"bloodstro.config.blood": CONFIG, "src/pages/index.bstro": PAGE, "src/pages/about.bstro": PAGE, "src/pages/blog/[slug].bstro": BLOG}


def parse_headers(text):
    """`_headers`: {path pattern: {name: value}}."""
    out, cur = {}, None
    for ln in text.splitlines():
        if not ln.strip():
            continue
        if not ln.startswith((" ", "\t")):
            cur = out.setdefault(ln.strip(), {})
        elif cur is not None and ":" in ln:
            k, v = ln.split(":", 1)
            cur[k.strip().lower()] = v.strip()
    return out


def parse_redirects(text):
    return [ln.split() for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]


def have_docker():
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=20).returncode == 0
    except Exception:  # noqa
        return False


class DeploySuite:
    def __init__(self):
        self.site = Site("build-deploy", FILES, output="server")
        self.mode = "preview"

    def rec(self, name, astro, expected, fn):
        try:
            ok, actual = fn()
        except Exception as e:  # noqa
            ok, actual = False, "exception: %r" % (e,)
        record(AREA, name, astro, expected, ok, actual, "fixture %s" % self.site.dir, SUSPECT)

    def run(self):
        s = self.site
        names = []

        def t(name, astro, expected, fn):
            names.append(name)
            self.rec(name, astro, expected, fn)

        built = s.build()
        d = s.dir
        client = os.path.join(d, "dist", "client")

        def headers_file():
            h = parse_headers(open(os.path.join(client, "_headers")).read()) if os.path.exists(os.path.join(client, "_headers")) else {}
            if not built or "/*" not in h:
                return False, "built=%s headers=%r %s" % (built, h, tail(s.build_log, 200))
            if not s.start():
                return False, "server did not start"
            try:
                r = s.get("/about")
                want = h["/*"]
                bad = [k for k, v in want.items() if r.h(k) != v]
                cache = h.get("/_bs/*", {}).get("cache-control", "")
                return not bad and "immutable" in cache and "x-content-type-options" in want and "strict-transport-security" in want, \
                    "mismatch=%s file=%r" % ([(k, r.h(k), want[k]) for k in bad], want)
            finally:
                s.stop()
        t("_headers lists the headers the server sends", "adapter `staticHeaders`/_headers: per-path response headers in Cloudflare/Netlify syntax",
          "every header under `/*` equals the response header of the built server, `/_bs/*` is immutable", headers_file)

        def redirects_file():
            p = os.path.join(client, "_redirects")
            rules = parse_redirects(open(p).read()) if os.path.exists(p) else []
            want = [["/posts/:slug", "/blog/:slug", "301"], ["/old", "/about", "308"]]
            if not built or not s.start():
                return False, "built=%s" % built
            try:
                a = s.get("/posts/a")
                b = s.get("/old")
                ok = rules == want and a.status == 301 and a.h("location") == "/blog/a" and b.status == 308 and b.h("location") == "/about"
                return ok, "rules=%r /posts/a=%s %s /old=%s %s" % (rules, a.status, a.h("location"), b.status, b.h("location"))
            finally:
                s.stop()
        t("_redirects matches the server's redirects", "Cloudflare/Netlify `_redirects`: `from to status`, `:param` and `*` syntax",
          "`/posts/:slug /blog/:slug 301` and `/old /about 308`; the server answers the same statuses and locations", redirects_file)

        def add(args, files_wanted, cwd=None):
            r = subprocess.run([BIN, "add", *args], cwd=cwd or d, env=ENV, capture_output=True, text=True, timeout=120)
            return r, all(os.path.exists(os.path.join(d, f)) for f in files_wanted)

        def docker_file():
            r, ok = add(["docker"], ["Dockerfile", ".dockerignore"])
            df = open(os.path.join(d, "Dockerfile")).read() if ok else ""
            lines = [ln for ln in df.splitlines() if ln and not ln.startswith("#")]
            ins = [ln.split()[0] for ln in lines]
            good = (r.returncode == 0 and ins[0] == "FROM" and "CMD" in ins and "COPY" in ins and "EXPOSE" in ins
                    and 'CMD ["./server", "--client", "client"]' in df and "HOST=0.0.0.0" in df)
            detail = "rc=%d instructions=%s" % (r.returncode, ins)
            if good and have_docker():
                tag = "bs-deploy-check"
                b = subprocess.run(["docker", "build", "-t", tag, "."], cwd=d, capture_output=True, text=True, timeout=900)
                good = b.returncode == 0
                detail += " docker build rc=%d %s" % (b.returncode, tail(b.stderr, 200))
                subprocess.run(["docker", "rmi", "-f", tag], capture_output=True)
            else:
                detail += " docker build skipped: daemon not reachable" if not have_docker() else ""
            return good, detail
        t("add docker writes a Dockerfile for the build output", "deploy recipe (@astrojs/node standalone docs): FROM, COPY the build, ENV HOST/PORT, EXPOSE, CMD",
          "Dockerfile runs ./server --client client on 0.0.0.0:4321; `docker build` succeeds when the daemon is reachable", docker_file)

        def unit_file():
            r, ok = add(["systemd"], [os.path.basename(d) + ".service"])
            p = os.path.join(d, os.path.basename(d) + ".service")
            txt = open(p).read() if ok else ""
            want_exec = "ExecStart=%s/dist/server --client %s/dist/client" % (d, d)
            v = subprocess.run(["systemd-analyze", "verify", p], capture_output=True, text=True, timeout=60) if ok else None
            good = (r.returncode == 0 and want_exec in txt and "[Install]" in txt and v is not None and not [l for l in (v.stderr + v.stdout).splitlines() if os.path.basename(p) in l])
            return good, "rc=%d exec=%s verify=%s" % (r.returncode, want_exec in txt, (v.stderr or v.stdout)[-300:] if v else "-")
        t("add systemd writes a unit that systemd-analyze accepts", "systemd.service(5): [Unit], [Service] ExecStart with absolute paths, [Install]",
          "ExecStart points at the built server, `systemd-analyze verify` reports nothing about the unit", unit_file)

        def add_output():
            r1 = subprocess.run([BIN, "add", "static"], cwd=d, env=ENV, capture_output=True, text=True, timeout=60)
            c1 = open(os.path.join(d, "bloodstro.config.blood")).read()
            r2 = subprocess.run([BIN, "add", "standalone"], cwd=d, env=ENV, capture_output=True, text=True, timeout=60)
            c2 = open(os.path.join(d, "bloodstro.config.blood")).read()
            ok = r1.returncode == 0 and "output: .Static" in c1 and "output: .Server" not in c1 and r2.returncode == 0 and "output: .Server" in c2
            return ok, "rc=%d/%d %s" % (r1.returncode, r2.returncode, re.findall(r"output: \.\w+", c1 + c2))
        t("add static and add standalone switch the output mode", "`astro add node` sets output/adapter in the config",
          "config says `output: .Static`, then `output: .Server`", add_output)

        def add_static_dockerfile():
            subprocess.run([BIN, "add", "static"], cwd=d, env=ENV, capture_output=True, text=True, timeout=60)
            subprocess.run([BIN, "add", "docker"], cwd=d, env=ENV, capture_output=True, text=True, timeout=60)
            df = open(os.path.join(d, "Dockerfile")).read()
            return "FROM nginx:alpine" in df and "COPY dist/ /usr/share/nginx/html/" in df, df[-200:]
        t("add docker for a static site uses a file server", "static output deploys as a directory of files", "nginx image serving dist/", add_static_dockerfile)

        lib._cleanup(s, AREA, names)


def suites():
    return [DeploySuite()]
