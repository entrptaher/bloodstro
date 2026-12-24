"""Build/deploy: `_headers` and `_redirects` (Cloudflare Pages / Netlify syntax, what Astro's Cloudflare adapter writes),
Dockerfile and systemd unit generators, `bloodstro add`. Output is parsed and compared with what the built server
answers; the image is built when the docker daemon is reachable, the unit goes through `systemd-analyze verify`."""
import json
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
        inline_stylesheets: "never"
        security_headers: true
        hsts_max_age: 3600
        redirects: [bloodstro.rt.Redirect { from: "/posts/[slug]", to: "/blog/[slug]" }, bloodstro.rt.Redirect { from: "/old", to: "/about", status: 308 }]
    }
}
"""

PAGE_CSS = "---\nexport prerender = true\n---\n" + PAGE + "<style>p { color: tomato }</style>\n"

FILES = {"bloodstro.config.blood": CONFIG, "src/pages/index.bstro": PAGE_CSS, "src/pages/about.bstro": PAGE, "src/pages/blog/[slug].bstro": BLOG}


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


def ensure_adapter_nm():
    """node_modules with astro 7.5.3 and the vercel, netlify and cloudflare adapters (npm install once, ~600 MB)."""
    d = os.path.expanduser("~/.cache/bs-platform/adapt-nm")
    if not os.path.exists(os.path.join(d, "node_modules/@astrojs/vercel/package.json")):
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "package.json"), "w").write('{"name":"adapt","type":"module","private":true}')
        subprocess.run(["npm", "install", "astro@7.5.3", "@astrojs/vercel@12.0.3", "@astrojs/netlify@8.3.0", "@astrojs/cloudflare@15.0.0", "--no-audit", "--no-fund"],
                       cwd=d, capture_output=True, timeout=900)
    return os.path.join(d, "node_modules")


def read_file(p):
    return open(p).read() if os.path.exists(p) else None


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

        def other_cwd():
            """`dist/server` started from an unrelated directory finds `dist/client` next to itself (Astro's entry.mjs finds ../client)."""
            if not built:
                return False, "build failed"
            html = open(os.path.join(client, "index.html")).read()
            css = re.findall(r'href="(/_bs/(?:[\w-]+\.)?[0-9a-f]+\.css)"', html)
            if not css:
                return False, "no stylesheet link in dist/client/index.html"
            elsewhere = os.path.join(TMP, "bd-elsewhere")
            os.makedirs(elsewhere, exist_ok=True)
            port = next_port()
            f = open(os.path.join(elsewhere, "server.log"), "w")
            p = subprocess.Popen([os.path.join(d, "dist", "server"), "--port", str(port)], cwd=elsewhere, env=ENV, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                for _ in range(100):
                    try:
                        socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                        break
                    except OSError:
                        time.sleep(0.1)
                got = {}
                for path in ["/"] + css + ["/_headers"]:
                    r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code} %{content_type}", "http://127.0.0.1:%d%s" % (port, path)], capture_output=True, text=True)
                    got[path] = r.stdout
                ok = got["/"].startswith("200") and got[css[0]].startswith("200 text/css") and got["/_headers"].startswith("200")
                return ok, json.dumps(got)
            finally:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                    p.wait(8)
                except Exception:  # noqa
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except Exception:
                        pass
                shutil.rmtree(elsewhere, ignore_errors=True)
        t("dist/server started from another directory serves its assets", "@astrojs/node standalone: entry.mjs resolves ../client from its own location, any cwd",
          "`cd <other> && <dist>/server --port N`: / is 200, the /_bs/<hash>.css link is 200 text/css, a client file is served", other_cwd)

        def docker_file():
            r, ok = add(["docker"], ["Dockerfile", ".dockerignore"])
            df = open(os.path.join(d, "Dockerfile")).read() if ok else ""
            lines = [ln for ln in df.splitlines() if ln and not ln.startswith("#")]
            ins = [ln.split()[0] for ln in lines]
            good = (r.returncode == 0 and ins[0] == "FROM" and "CMD" in ins and "COPY" in ins and "EXPOSE" in ins
                    and 'CMD ["./server", "--client", "client"]' in df and "HOST=0.0.0.0" in df)
            return good, "rc=%d instructions=%s" % (r.returncode, ins)
        t("add docker writes a Dockerfile for the build output", "deploy recipe (@astrojs/node standalone docs): FROM, COPY the build, ENV HOST/PORT, EXPOSE, CMD",
          "Dockerfile runs ./server --client client on 0.0.0.0:4321", docker_file)

        def docker_build():
            tag = "bs-deploy-check"
            b = subprocess.run(["docker", "build", "-t", tag, "."], cwd=d, capture_output=True, text=True, timeout=900)
            subprocess.run(["docker", "rmi", "-f", tag], capture_output=True)
            return b.returncode == 0, "docker build rc=%d %s" % (b.returncode, tail(b.stderr, 200))
        if have_docker():
            t("docker build of the generated Dockerfile succeeds", "the recipe's image builds", "`docker build .` rc 0", docker_build)
        else:
            print("SKIP [build_deploy] docker build of the generated Dockerfile: docker daemon not reachable (`docker info` failed)", flush=True)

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

        # ---- static host adapters against real @astrojs/{netlify,vercel,cloudflare} builds
        adapt_nm = ensure_adapter_nm()
        ADAPT_PAGES = {"src/pages/index.bstro": PAGE, "src/pages/about.bstro": PAGE, "src/pages/blog/[slug].bstro": BLOG,
                       "src/pages/docs/[...rest].bstro": "---\nexport prerender = true\npub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> {\n    let v: Vec<bloodstro.rt.StaticPath> = [bloodstro.rt.StaticPath.of(\"rest\", \"x/y\")]\n    v\n}\n---\n<p>d</p>\n"}
        ADAPT_CFG = """namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://fixture.test"
        output: .Static
        adapter: "%s"
        redirects: [bloodstro.rt.Redirect { from: "/old", to: "/about" }, bloodstro.rt.Redirect { from: "/posts/[slug]", to: "/blog/[slug]", status: 308 }, bloodstro.rt.Redirect { from: "/guide/[...rest]", to: "/docs/[...rest]" }]
    }
}
"""
        ASTRO_ADAPT = """import adapter from '@astrojs/%s';
export default { devToolbar: { enabled: false }, site: 'https://fixture.test', adapter: adapter(), redirects: { '/old': '/about', '/posts/[slug]': { status: 308, destination: '/blog/[slug]' }, '/guide/[...rest]': '/docs/[...rest]' } };
"""
        ASTRO_PAGES = {"src/pages/index.astro": "---\n---\n<html><body><p>HOME</p></body></html>\n", "src/pages/about.astro": "---\n---\n<html><body><p>HOME</p></body></html>\n",
                       "src/pages/blog/[slug].astro": "---\nexport function getStaticPaths(){return [{params:{slug:'a'}}]}\n---\n<p>post</p>\n",
                       "src/pages/docs/[...rest].astro": "---\nexport function getStaticPaths(){return [{params:{rest:'x/y'}}]}\n---\n<p>d</p>\n"}

        def adapter_pair(which, trailing=""):
            ad = os.path.join(TMP, "bd-astro-" + which + trailing)
            shutil.rmtree(ad, ignore_errors=True)
            acfg = ASTRO_ADAPT % which
            if trailing:
                acfg = acfg.replace("export default { ", "export default { trailingSlash: '%s', " % trailing.lower())
            for rel, text in dict(ASTRO_PAGES, **{"astro.config.mjs": acfg, "package.json": '{"name":"twin","type":"module"}'}).items():
                p = os.path.join(ad, rel)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w").write(text)
            os.symlink(adapt_nm, os.path.join(ad, "node_modules"))
            ar = subprocess.run(["node_modules/.bin/astro", "build"], cwd=ad, env=ENV, capture_output=True, text=True, timeout=300)
            bd = os.path.join(TMP, "bd-blood-" + which + trailing)
            shutil.rmtree(bd, ignore_errors=True)
            bcfg = ADAPT_CFG % which
            if trailing:
                bcfg = bcfg.replace("        output: .Static\n", "        output: .Static\n        trailing_slash: .%s\n" % trailing)
            for rel, text in dict(ADAPT_PAGES, **{"bloodstro.config.blood": bcfg}).items():
                p = os.path.join(bd, rel)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w").write(text)
            br = None
            for attempt in range(6):
                if attempt:
                    time.sleep(4)
                br = subprocess.run([BIN, "build"], cwd=bd, env=ENV, capture_output=True, text=True, timeout=900)
                if br.returncode == 0 or "superseded" not in (br.stdout + br.stderr):
                    break
            return ad, ar, bd, br

        def rd(p):
            return open(p).read() if os.path.exists(p) else None

        def norm_assets(text):
            return (text or "").replace("_astro", "_bs")

        def netlify():
            ad, ar, bd, br = adapter_pair("netlify")
            a = (rd(os.path.join(ad, "dist/_redirects")) or "").strip("\n")
            b = (rd(os.path.join(bd, "dist/_redirects")) or "").strip("\n")
            ok = ar.returncode == 0 and br.returncode == 0 and a != "" and a == b
            if ok:
                shutil.rmtree(ad, ignore_errors=True); shutil.rmtree(bd, ignore_errors=True)
            return ok, "astro rc=%d ours rc=%d\nastro=%r\nours=%r %s" % (ar.returncode, br.returncode, a, b, tail(br.stderr, 150))
        t("adapter netlify: _redirects equals @astrojs/netlify's", "@astrojs/netlify prints `_redirects` with @astrojs/underscore-redirects (aligned columns, trailing-slash variants, `:param`, `*`)",
          "the same lines for a static, a dynamic (308) and a rest redirect", netlify)

        def cloudflare():
            ad, ar, bd, br = adapter_pair("cloudflare")
            ar_dir = os.path.join(ad, ".cloudflare/output/v1/workers/default/assets")
            a = (rd(os.path.join(ar_dir, "_redirects")) or "").strip("\n")
            b = (rd(os.path.join(bd, "dist/_redirects")) or "").strip("\n")
            ha, hb = norm_assets(rd(os.path.join(ar_dir, "_headers"))), rd(os.path.join(bd, "dist/_headers"))
            # _routes.json: @astrojs/cloudflare 15 writes it only for on-demand routes; both sides must agree (none for a static site)
            ra = rd(os.path.join(ar_dir, "_routes.json")) or rd(os.path.join(ad, "dist/_routes.json"))
            rb = rd(os.path.join(bd, "dist/_routes.json"))
            ok = (ar.returncode == 0 and br.returncode == 0 and a != "" and a == b and ha.strip() == (hb or "").strip() and "immutable" in ha
                  and (ra is None) == (rb is None))
            if ok:
                shutil.rmtree(ad, ignore_errors=True); shutil.rmtree(bd, ignore_errors=True)
            return ok, "astro rc=%d ours rc=%d\nredirects astro=%r ours=%r\nheaders astro=%r ours=%r\n_routes.json astro=%r ours=%r" % (ar.returncode, br.returncode, a, b, ha, hb, ra, rb)
        t("adapter cloudflare: _redirects and _headers equal @astrojs/cloudflare's", "@astrojs/cloudflare writes `_redirects` (underscore-redirects) and an immutable Cache-Control rule for the assets directory in `_headers`; `_routes.json` only with on-demand routes",
          "the same redirects, the same `/_bs/*` immutable rule (asset directory name aside), and no `_routes.json` for a static site, like Astro", cloudflare)

        def vercel(trailing=""):
            ad, ar, bd, br = adapter_pair("vercel", trailing)
            ja = json.loads(rd(os.path.join(ad, ".vercel/output/config.json")) or "{}")
            jb = json.loads(rd(os.path.join(bd, ".vercel/output/config.json")) or "{}")
            ja = json.loads(norm_assets(json.dumps(ja)))
            ja.pop("images", None)
            static_ok = os.path.exists(os.path.join(bd, ".vercel/output/static/index.html")) and os.path.exists(os.path.join(bd, ".vercel/output/static/blog/a/index.html"))
            ok = ar.returncode == 0 and br.returncode == 0 and ja == jb and ja.get("routes") and static_ok
            if ok:
                shutil.rmtree(ad, ignore_errors=True); shutil.rmtree(bd, ignore_errors=True)
            return ok, "astro rc=%d ours rc=%d static=%s\nastro=%s\nours=%s" % (ar.returncode, br.returncode, static_ok, json.dumps(ja)[:700], json.dumps(jb)[:700])
        t("adapter vercel: .vercel/output/config.json equals @astrojs/vercel's and static/ holds the site", "@astrojs/vercel Build Output API v3: redirects as routes (`^/posts(?:/([^/]+?))$`, `Location: /blog/$1`), cache rule, filesystem handle",
          "the same routes in the same order (asset directory name aside), the build in .vercel/output/static", vercel)
        for ts in ("Never", "Always"):
            t("adapter vercel with trailing_slash .%s: routes equal @astrojs/vercel's" % ts, "@astrojs/vercel maps trailingSlash to Vercel's trailingSlash routes",
              "the same routes in the same order", lambda ts=ts: vercel(ts))

        def add_sitemap():
            nd = os.path.join(TMP, "bd-new-sitemap")
            shutil.rmtree(nd, ignore_errors=True)
            r0 = subprocess.run([BIN, "new", nd], env=ENV, capture_output=True, text=True, timeout=120)
            r1 = subprocess.run([BIN, "add", "sitemap"], cwd=nd, env=ENV, capture_output=True, text=True, timeout=120)
            c1 = open(os.path.join(nd, "bloodstro.config.blood")).read()
            snap1 = {f: open(os.path.join(nd, f)).read() for f in ("integrations/sitemap.blood", "integrations/sitemap_index_route.blood", "integrations/sitemap_0_route.blood")}
            r2 = subprocess.run([BIN, "add", "sitemap"], cwd=nd, env=ENV, capture_output=True, text=True, timeout=120)
            c2 = open(os.path.join(nd, "bloodstro.config.blood")).read()
            snap2 = {f: open(os.path.join(nd, f)).read() for f in snap1}
            b = None
            for attempt in range(6):
                if attempt:
                    time.sleep(4)
                b = subprocess.run([BIN, "build"], cwd=nd, env=ENV, capture_output=True, text=True, timeout=900)
                if b.returncode == 0 or "superseded" not in (b.stdout + b.stderr):
                    break
            # the same site in Astro with @astrojs/sitemap
            ad = os.path.join(TMP, "bd-astro-sitemap")
            shutil.rmtree(ad, ignore_errors=True)
            os.makedirs(os.path.join(ad, "src/pages"))
            open(os.path.join(ad, "package.json"), "w").write('{"name":"twin","type":"module"}')
            open(os.path.join(ad, "astro.config.mjs"), "w").write("import sitemap from '@astrojs/sitemap';\nexport default { devToolbar: { enabled: false }, site: 'https://example.com', integrations: [sitemap()] };\n")
            open(os.path.join(ad, "src/pages/index.astro"), "w").write("---\n---\n<html><body><p>x</p></body></html>\n")
            os.symlink(ASTRO_DIR + "/node_modules", os.path.join(ad, "node_modules"))
            ar = subprocess.run(["node_modules/.bin/astro", "build"], cwd=ad, env=ENV, capture_output=True, text=True, timeout=300)
            def rf(p):
                return open(p).read() if os.path.exists(p) else None
            ai, a0 = rf(os.path.join(ad, "dist/sitemap-index.xml")), rf(os.path.join(ad, "dist/sitemap-0.xml"))
            bi, b0 = rf(os.path.join(nd, "dist/sitemap-index.xml")), rf(os.path.join(nd, "dist/sitemap-0.xml"))
            ok = (r0.returncode == 0 and r1.returncode == 0 and r2.returncode == 0 and c1.count("site.integrations.sitemap") == 1 and c1 == c2 and snap1 == snap2
                  and b.returncode == 0 and ai is not None and ai == bi and a0 == b0 and a0 is not None)
            if ok:
                shutil.rmtree(nd, ignore_errors=True); shutil.rmtree(ad, ignore_errors=True)
            return ok, "rc new/add/add/build/astro = %d/%d/%d/%d/%d twice-same=%s\nindex ours=%r astro=%r\nbuild: %s" % (
                r0.returncode, r1.returncode, r2.returncode, b.returncode, ar.returncode, c1 == c2 and snap1 == snap2, (bi or "")[:200], (ai or "")[:200], tail(b.stdout + b.stderr, 300))
        t("add sitemap in a new project: build emits the sitemap files @astrojs/sitemap writes; a second add changes nothing", "`astro add sitemap`: sitemap-index.xml and sitemap-0.xml for the built pages",
          "files equal to the Astro build of the same site, config and integrations/ unchanged by the second add", add_sitemap)

        def new_docker():
            nd = os.path.join(TMP, "bd-new-docker")
            shutil.rmtree(nd, ignore_errors=True)
            r0 = subprocess.run([BIN, "new", nd, "--docker"], env=ENV, capture_output=True, text=True, timeout=120)
            b = None
            for attempt in range(6):
                if attempt:
                    time.sleep(4)
                b = subprocess.run([BIN, "build"], cwd=nd, env=ENV, capture_output=True, text=True, timeout=900)
                if b.returncode == 0 or "superseded" not in (b.stdout + b.stderr):
                    break
            df = open(os.path.join(nd, "Dockerfile")).read() if os.path.exists(os.path.join(nd, "Dockerfile")) else ""
            unit = os.path.join(nd, "bd-new-docker.service")
            v = subprocess.run(["systemd-analyze", "verify", unit], capture_output=True, text=True, timeout=60) if os.path.exists(unit) else None
            cfg_ok = "output: .Server" in open(os.path.join(nd, "bloodstro.config.blood")).read()
            bad = [l for l in ((v.stderr + v.stdout).splitlines() if v else ["no unit"]) if "bd-new-docker.service" in l or l == "no unit"]
            ok = (r0.returncode == 0 and b.returncode == 0 and df.count("\nFROM ") + df.startswith("FROM ") == 2 and " AS base" in df and " AS runtime" in df
                  and os.path.exists(os.path.join(nd, ".dockerignore")) and cfg_ok and not bad and os.path.exists(os.path.join(nd, "dist/server")))
            if ok:
                shutil.rmtree(nd, ignore_errors=True)
            return ok, "new rc=%d build rc=%d stages=%d unit problems=%s server config=%s %s" % (r0.returncode, b.returncode, df.count("FROM "), bad, cfg_ok, tail(b.stderr, 200))
        t("new --docker writes a multi-stage Dockerfile and a systemd unit for a standalone server", "deploy recipe for @astrojs/node standalone: Dockerfile + service",
          "two FROM stages, .dockerignore, a unit that systemd-analyze accepts, output .Server, and the project builds", new_docker)

        def add_tailwind_markdoc():
            """`add tailwind` writes src/styles/global.css with `@import "tailwindcss"` (Astro's `astro add tailwind`); a new
            project that imports it builds with the utilities when the Tailwind CLI exists (TAILWINDCSS or PATH; the
            build_tailwind area compares the CSS with Astro). `add markdoc` reports that Markdoc is built in."""
            nd = os.path.join(TMP, "bd-new-tw")
            shutil.rmtree(nd, ignore_errors=True)
            subprocess.run([BIN, "new", nd], env=ENV, capture_output=True, text=True, timeout=120)
            r1 = subprocess.run([BIN, "add", "tailwind"], cwd=nd, env=ENV, capture_output=True, text=True, timeout=120)
            g = read_file(os.path.join(nd, "src/styles/global.css"))
            r2 = subprocess.run([BIN, "add", "tailwind"], cwd=nd, env=ENV, capture_output=True, text=True, timeout=120)
            g2 = read_file(os.path.join(nd, "src/styles/global.css"))
            rm = subprocess.run([BIN, "add", "markdoc"], cwd=nd, env=ENV, capture_output=True, text=True, timeout=120)
            ok = (r1.returncode == 0 and g is not None and g.startswith('@import "tailwindcss";') and g == g2 and r2.returncode == 0
                  and rm.returncode == 0 and "built in" in rm.stderr)
            detail = "add rc=%d/%d markdoc rc=%d %r" % (r1.returncode, r2.returncode, rm.returncode, rm.stderr.strip()[-80:])
            tw = os.environ.get("TAILWINDCSS") or shutil.which("tailwindcss")
            npm_tw = os.path.expanduser("~/.cache/bs-platform/tw/node_modules")
            if not tw and os.path.exists(os.path.join(npm_tw, ".bin/tailwindcss")):
                tw = os.path.join(npm_tw, ".bin/tailwindcss")
                os.symlink(npm_tw, os.path.join(nd, "node_modules"))   # the npm CLI resolves `tailwindcss` from the project
            if not tw:
                print("SKIP [build_deploy] new project builds with Tailwind: no tailwindcss binary (TAILWINDCSS or PATH)", flush=True)
            else:
                page = os.path.join(nd, "src/pages/index.bstro")
                txt = open(page).read().replace("---\n", '---\nimport "../styles/global.css"\n', 1).replace('<span class="bs-stamp">', '<span class="p-4 bs-stamp">', 1)
                open(page, "w").write(txt)
                b = subprocess.run([BIN, "build"], cwd=nd, env=dict(ENV, TAILWINDCSS=tw), capture_output=True, text=True, timeout=900)
                html = read_file(os.path.join(nd, "dist/index.html")) or ""
                css = "".join(read_file(os.path.join(nd, "dist", h.lstrip("/"))) or "" for h in re.findall(r'<link rel="stylesheet" href="(/_bs/[^"]+\.css)"', html))
                css += "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
                built = b.returncode == 0 and ".p-4{" in css
                ok = ok and built
                detail += " build rc=%d p-4 rule=%s %s" % (b.returncode, ".p-4{" in css, tail(b.stderr, 200))
            if ok:
                shutil.rmtree(nd, ignore_errors=True)
            return ok, detail
        t("add tailwind writes the Tailwind entry stylesheet once, add markdoc says it is built in, a new project builds with Tailwind", "`astro add tailwind` / `astro add markdoc`",
          "global.css starts with @import \"tailwindcss\" and a second add changes nothing; markdoc: built-in message; with the Tailwind CLI the page's utility (.p-4) is in the CSS", add_tailwind_markdoc)

        lib._cleanup(s, AREA, names)


def suites():
    return [DeploySuite()]
