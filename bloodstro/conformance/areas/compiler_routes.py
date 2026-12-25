"""Compiler: route priority. Astro 7.5.3's own parser, comparator and Router (areas/_astro_routes.mjs) decide the
expected winner and params for every request path; Bloodstro must serve the same page with the same params.
Rules (core/routing/priority.js): more segments first, static before dynamic, partly dynamic (`game-[x]`) before
fully dynamic, `[x]` before `[...x]`, `/foo` before `/foo/[...bar]`, endpoints before pages, then alphabetical."""
import json, os, random, shutil, subprocess
from lib import *
import _cmp

HERE = os.path.dirname(os.path.abspath(__file__))
SUSPECT = "cli/src/gen.blood (route table), rt/src/router.blood"


def oracle(routes, paths):
    r = subprocess.run(["node", os.path.join(HERE, "_astro_routes.mjs")], input=json.dumps(dict(routes=routes, paths=paths)),
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError("astro oracle failed: " + r.stderr[-300:])
    return json.loads(r.stdout)


def seg_params(seg, i):
    """(param names in this segment)"""
    return [seg[seg.index("[") + 1:seg.index("]")].lstrip(".")] if "[" in seg else []


def page_source(file, endpoint=False):
    names = []
    for seg in file.rsplit(".", 1)[0].split("/"):
        names += seg_params(seg, 0)
    ident = file.rsplit(".", 1)[0]
    if endpoint:
        body = ['namespace site.%s' % ("e_" + str(abs(hash(file)) % 10**8)), "pub const prerender: bool = false",
                "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {",
                '    let out = "ID:%s"' % ident]
        for n in names:
            body.append('    let out = "${out}|%s=${ctx.param("%s")}"' % (n, n))
        body += ["    http.Response.text(200, out)", "}"]
        return "\n".join(body) + "\n"
    front = "export prerender = false\n" + "".join('let v_%s = ctx.param("%s")\n' % (n, n) for n in names)
    text = "ID:%s" % ident + "".join("|%s={v_%s}" % (n, n) for n in names)
    return "---\n%s---\n<p>%s</p>\n" % (front, text)


def blood_name(file, endpoint):
    base = file.rsplit(".", 1)[0]
    return "src/pages/%s.%s" % (base, "blood" if endpoint else "bstro")


def table_suite(name, files, paths, area="compiler_routes", cite=None):
    """files: list of (astro file, 'page'|'endpoint'). One test per table, all paths compared."""
    routes = [dict(file=f, type=t) for f, t in files]
    want = oracle(routes, paths)
    site_files = {}
    for f, t in files:
        site_files[blood_name(f, t == "endpoint")] = page_source(f, t == "endpoint")
    s = Site(name, site_files, output="server")
    su = Suite(s, area, SUSPECT)

    def fn(site):
        bad = []
        for p, w in zip(paths, want):
            r = site.get(p)
            if w is None:
                if r.status != 404:
                    bad.append("%s: want 404 got %d %r" % (p, r.status, r.text[:60]))
                continue
            exp = "ID:%s" % w["file"].rsplit(".", 1)[0]
            for k in sorted(w["params"]):
                exp += "|%s=%s" % (k, w["params"][k])
            got = r.text.replace("<p>", "").replace("</p>", "").strip()
            if r.status != 200 or got != exp:
                bad.append("%s: want %r got %d %r" % (p, exp, r.status, got[:80]))
        return (not bad), ("all %d paths match Astro" % len(paths)) if not bad else "; ".join(bad[:6]) + (" (+%d more)" % (len(bad) - 6) if len(bad) > 6 else "")
    su.t(name, cite or "Astro 7.5.3 routeComparator + Router (priority.js) over %d routes, %d paths" % (len(files), len(paths)),
         "same route and params as Astro for every path", fn)
    return su


VOCAB = ["a", "b", "x-1", "v"]


def all_paths(depth=3):
    out = ["/"]
    cur = [""]
    for _ in range(depth):
        cur = [c + "/" + v for c in cur for v in VOCAB]
        out += cur
    return out


def random_table(seed, n_routes=7):
    rnd = random.Random(seed)
    files = {}
    tries = 0
    while len(files) < n_routes and tries < 200:
        tries += 1
        depth = rnd.choice([1, 1, 2, 2, 3])
        segs = []
        for i in range(depth):
            kind = rnd.choice(["a", "b", "dyn", "dyn", "mix", "rest"] if i == depth - 1 else ["a", "b", "dyn", "mix"])
            segs.append({"a": "a", "b": "b", "dyn": "[p%d]" % i, "mix": "x-[p%d]" % i, "rest": "[...r%d]" % i}[kind])
        files["/".join(segs) + ".astro"] = "page"
    if rnd.random() < 0.3:
        files["index.astro"] = "page"
    return list(files.items())


def suites():
    paths = all_paths(3)
    out = []
    out.append(table_suite("cr_mixed_segment", [("[title].astro", "page"), ("game-[title].astro", "page"), ("index.astro", "page")],
                           ["/", "/x", "/game-x", "/game-", "/game", "/a/b"],
                           cite="priority.js: game-[title] (partly dynamic) sorts before [title]"))
    out.append(table_suite("cr_same_shape_names", [("[a].astro", "page"), ("[b].astro", "page")], ["/x", "/", "/x/y"],
                           cite="create-manifest.js: two dynamic routes of the same shape collide; the alphabetically first wins"))
    out.append(table_suite("cr_backtrack", [("a/[x]/z.astro", "page"), ("[a]/y/w.astro", "page"), ("[...rest].astro", "page"), ("a/b/c.astro", "page")],
                           ["/a/b/c", "/a/y/z", "/a/y/w", "/q/y/w", "/a/q/z", "/a/b", "/", "/a/b/c/d"],
                           cite="Router tries routes in priority order, so a failed deeper match falls to the next route"))
    out.append(table_suite("cr_rest_vs_static", [("[...rest].astro", "page"), ("a/[...r].astro", "page"), ("a/b/[c].astro", "page"), ("a/[b]/c/[...d].astro", "page"), ("index.astro", "page")],
                           ["/", "/a", "/a/b", "/a/b/z", "/a/b/c", "/a/k/c", "/a/k/c/d/e", "/a/k/q", "/zz", "/zz/yy"],
                           cite="priority.js: /foo before /foo/[...bar]; longer routes first"))
    out.append(table_suite("cr_endpoint_before_page", [("x.astro", "page"), ("x.ts", "endpoint")], ["/x"],
                           cite="priority.js: endpoints are sorted before pages (both /x: the endpoint is served)"))
    out.append(table_suite("cr_endpoint_vs_dynamic_page", [("[slug].astro", "page"), ("api.ts", "endpoint"), ("[...rest].ts", "endpoint")],
                           ["/api", "/other", "/a/b"],
                           cite="static endpoint beats [slug]; [slug] page beats [...rest] endpoint"))
    out.append(table_suite("cr_index_with_rest_same_folder", [("r/index.astro", "page"), ("r/[...rest].astro", "page")],
                           ["/r", "/r/", "/r/x", "/r/x/y", "/q", "/"],
                           cite="priority.js: /r (static) before /r/[...rest]; `/r` matches both patterns and the static page wins"))
    out.append(table_suite("cr_index_rest_nested", [("a/index.astro", "page"), ("a/[...r].astro", "page"), ("a/b/index.astro", "page"), ("a/b/[...s].astro", "page")],
                           ["/a", "/a/z", "/a/b", "/a/b/c", "/a/b/c/d"],
                           cite="static indexes beat rest routes of the same folder at every depth"))
    for seed in (1, 2, 3, 4, 5, 6):
        out.append(table_suite("cr_random_%d" % seed, random_table(seed), paths))
    out.append(html_suite())
    out.append(ImageEndpoint())
    out.append(MdPrerender())
    out.append(HtmlByteForByte("static"))
    out.append(HtmlByteForByte("server"))
    out.append(StaticOnDemand())
    out.append(StaticFlagDropsOnDemand())
    out.append(BuildPagesNoStream())
    out.append(StaticParams())
    for mode in ("warn", "error", "ignore"):
        out.append(ConflictBehavior(mode))
    out.append(StaticParams(PARAMS_RESERVED, "reserved URL characters ? and #", "cparams2"))
    return _cmp.pin_ports(out)


HTML_PAGE = ("<!doctype html><html lang=\"en\"><head><title>plain</title></head><body>"
             "<p class=\"a\">{not_an_expression} $dollar &amp; \\ backslash</p><ul><li>one</li><li>two</li></ul></body></html>\n")


def html_suite():
    """`src/pages/x.html` is served as written (Astro: HTML pages are plain markup, `{}` is not an expression)."""
    tw = Twin("chtml")
    tw.build({}, {"plain": (".html", HTML_PAGE)})
    site = Site("chtml", {"src/pages/plain.html": HTML_PAGE, "src/pages/index.bstro": "<p>i</p>\n"}, output="server")
    su = Suite(site, "compiler_routes", "cli/src/gen.blood (.html pages)")

    def fn(s):
        r = s.get("/plain")
        theirs = tw.pages.get("plain")
        if theirs is None:
            return False, "Astro twin did not build: " + tail(tw.log)
        ours, want = canon(r.text), canon(theirs)
        return r.status == 200 and ours == want and "{not_an_expression}" in r.text and "$dollar" in r.text, "status=%d ours=%s | astro=%s" % (r.status, ours[:160], want[:160])
    su.t("html_page_verbatim", "docs.astro.build/en/basics/astro-pages#html-pages: .html files are pages, served as markup",
         "same canonical HTML as Astro, braces and $ untouched", fn)
    return su


class StaticOnDemand:
    """Astro 7.5.3 `astro build` with `output: 'static'` and a page `export const prerender = false` fails (NoAdapterInstalled)."""
    def __init__(self):
        self.site = Site("cstaticod", {"src/pages/index.bstro": "---\nexport prerender = false\n---\n<p>x</p>\n"}, output="static")

    def run(self):
        built = self.site.build()
        log = self.site.build_log
        ok = (not built) and "prerender = false" in log and "output: .Server" in log
        record("compiler_routes", "static output with an on-demand page fails the build",
               "Astro 7.5.3: NoAdapterInstalled, `Cannot use server-rendered pages without an adapter`",
               "build fails and the message names the page option and `output: .Server`", ok,
               "built=%s log=%s" % (built, tail(log, 300)), "", "cli/src/gen.blood (prerender decision)")


PARAMS = ["hello world", "café", "a+b", "x&y", "plain", "100%"]
PARAMS_RESERVED = ["q?x", "h#i"]


class StaticParams:
    """`getStaticPaths` params with spaces, UTF-8 and reserved characters: the files written and the pathname the page sees equal Astro's."""
    def __init__(self, params=None, label="spaces, UTF-8 and %, + & characters", name="cparams"):
        PARAMS = params or globals()["PARAMS"]
        self.params, self.label = PARAMS, label
        a = ("---\nexport function getStaticPaths() { return %s.map((slug) => ({ params: { slug } })); }\n"
             "const { slug } = Astro.params;\n---\n<p>{slug}|{Astro.url.pathname}</p>\n") % json.dumps(PARAMS)
        self.tw = Twin(name)
        self.tw.build({}, {})
        os.makedirs(os.path.join(self.tw.dir, "src", "pages"), exist_ok=True)
        open(os.path.join(self.tw.dir, "src", "pages", "[slug].astro"), "w").write(a)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.tw.dir, env=ENV, capture_output=True, text=True, timeout=300)
        self.alog = r.stdout + r.stderr
        paths = ", ".join('bloodstro.rt.StaticPath.of("slug", %s)' % json.dumps(p, ensure_ascii=False) for p in PARAMS)
        b = ("---\nexport prerender = true\npub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> {\n"
             "    let v: Vec<bloodstro.rt.StaticPath> = [%s]\n    v\n}\nlet slug = ctx.param(\"slug\")\n---\n<p>{slug}|{ctx.path}</p>\n") % paths
        self.site = Site(name, {"src/pages/[slug].bstro": b}, output="static")

    @staticmethod
    def listing(root):
        out = []
        for d, _, fs in os.walk(root):
            for f in fs:
                rel = os.path.relpath(os.path.join(d, f), root)
                if rel.startswith(("_astro", "_bs")) or not rel.endswith(".html"):
                    continue
                out.append(rel)
        return sorted(out)

    def run(self):
        built = self.site.build()
        theirs = self.listing(os.path.join(self.tw.dir, "dist"))
        ours = self.listing(os.path.join(self.site.dir, "dist")) if built else []
        ok = built and ours == theirs and len(theirs) == len(self.params)
        record("compiler_routes", "getStaticPaths params: " + self.label,
               "Astro 7.5.3 build of the same [slug] page: same files in dist", "same file list as Astro (%d pages)" % len(self.params), ok,
               "built=%s ours=%s | astro=%s %s" % (built, ours, theirs, "" if built else tail(self.site.build_log, 200)), "", "cli/src/gen.blood, rt prerender paths")


class ConflictBehavior:
    """`prerenderConflictBehavior`: two routes for one URL warn (default), fail the build (`error`) or stay quiet (`ignore`)."""
    def __init__(self, mode):
        self.mode = mode
        a = {"a.astro": "<p>static</p>\n", "[slug].astro": "---\nexport function getStaticPaths() { return [{ params: { slug: 'a' } }]; }\n---\n<p>dyn</p>\n"}
        self.tw = Twin("cconf-" + mode)
        self.tw.dir  # build below with a configured astro
        d = self.tw.dir
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(os.path.join(d, "src", "pages"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
        open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(d, "astro.config.mjs"), "w").write("export default { devToolbar: { enabled: false }, prerenderConflictBehavior: %r }\n" % mode)
        for f, t in a.items():
            open(os.path.join(d, "src", "pages", f), "w").write(t)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
        self.astro_ok = r.returncode == 0
        self.astro_warns = "conflict" in (r.stdout + r.stderr).lower() or "collision" in (r.stdout + r.stderr).lower()
        extra = '        prerender_conflict_behavior: "%s"' % mode
        self.site = Site("cconf-" + mode, {"src/pages/a.bstro": "<p>static</p>\n",
                         "src/pages/[slug].bstro": "---\nexport prerender = true\npub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> {\n    let v: Vec<bloodstro.rt.StaticPath> = [bloodstro.rt.StaticPath.of(\"slug\", \"a\")]\n    v\n}\n---\n<p>dyn</p>\n"},
                         output="static", config_extra=extra)

    def run(self):
        built = self.site.build()
        log = self.site.build_log
        warns = "warning" in log.lower() and "a" in log
        if self.mode == "error":
            ok = (not built) == (not self.astro_ok) and "extra_struct_field" not in log
        else:
            ok = built and self.astro_ok and (warns if self.mode == "warn" else not ("warning:" in log.lower()))
        record("compiler_routes", "prerenderConflictBehavior %s" % self.mode, "docs.astro.build/en/reference/configuration-reference#prerenderconflictbehavior",
               "build %s like Astro (astro ok=%s warns=%s)" % ("fails" if not self.astro_ok else "succeeds", self.astro_ok, self.astro_warns), ok,
               "built=%s astro_ok=%s log=%s" % (built, self.astro_ok, tail(log, 300)), "", "cli/src/gen.blood (collisions)")


class StaticFlagDropsOnDemand:
    """`--output static` over a site with an on-demand page and endpoint: the build succeeds and warns for each dropped route."""
    def __init__(self):
        self.site = Site("cstaticflag", {"src/pages/index.bstro": "<p>i</p>\n", "src/pages/live.bstro": "---\nexport prerender = false\n---\n<p>l</p>\n",
                                         "src/pages/api.blood": "namespace site.e_api\npub const prerender: bool = false\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"x\")\n}\n"},
                         output="server", build_args=("--output", "static"))

    def run(self):
        built = self.site.build()
        log = self.site.build_log
        ok = (built and "/live (src/pages/live.bstro) is rendered on demand and is not written" in log
              and "/api (src/pages/api.blood) is rendered on demand" in log)
        record("compiler_routes", "--output static warns for each on-demand route it leaves out",
               "no Astro equivalent (Astro has no output flag); Astro fails such a static build from config (NoAdapterInstalled)",
               "build succeeds, one warning per dropped route naming its path and file", ok, "built=%s log=%s" % (built, tail(log, 400)), "", "cli/src/gen.blood")


HTML_RAW = "<!doctype html>\n<html lang=\"en\">\n  <head><title>plain</title></head>\n  <body>\n    <p>  two  spaces  </p>\n    <!-- kept -->\n  </body>\n</html>\n"


class HtmlByteForByte:
    """`.html` pages are written and served byte for byte (Astro 7.5.3 copies them unchanged): no router/head tags, no
    minify, in the static files and in on-demand serving, with view transitions on."""
    def __init__(self, output):
        self.output = output
        self.site = Site("chtmlraw-" + output, {"src/pages/styles/plain.html": HTML_RAW, "src/pages/index.bstro": "<html><head><title>i</title></head><body><p>i</p></body></html>\n"},
                         output=output, config_extra="        view_transitions: true")

    def run(self):
        built = self.site.build()
        f = os.path.join(self.site.dir, "dist", "client" if self.output == "server" else "", "styles/plain/index.html")
        disk = open(f).read() if built and os.path.exists(f) else None
        served = None
        if built and self.site.start():
            try:
                served = self.site.get("/styles/plain").text
            finally:
                self.site.stop()
        ok = served == HTML_RAW and (disk == HTML_RAW or self.output == "server")
        record("compiler_routes", ".html page byte for byte with view transitions (%s output)" % self.output,
               "docs.astro.build/en/basics/astro-pages/#html-pages: written as is (Astro 7.5.3 dist file equals the source)",
               "dist file and response equal the source", ok, "disk=%r served=%r" % ((disk or "")[:120], (served or "")[:120]), "", "cli/src/gen.blood (.html pages)")


class MdPrerender:
    """Markdown pages choose prerendering in the frontmatter (`prerender: true`) like `export const prerender` in pages:
    in server output the page is written to dist/client at build time and served from there."""
    def __init__(self):
        self.site = Site("cmdpre", {"src/pages/index.bstro": "<p>i</p>\n",
                                    "src/pages/built.md": "---\ntitle: Built\nprerender: true\n---\n# Built once\n",
                                    "src/pages/live.md": "---\ntitle: Live\n---\n# On demand\n",
                                    "src/pages/mdxbuilt.mdx": "---\ntitle: M\n---\nexport const prerender = true\n\n# MDX built\n"}, output="server")

    def run(self):
        built = self.site.build()
        c = os.path.join(self.site.dir, "dist", "client")
        have = lambda p: os.path.exists(os.path.join(c, p, "index.html"))
        served = ""
        if built and self.site.start():
            try:
                served = self.site.get("/built").text + "|" + self.site.get("/live").text
            finally:
                self.site.stop()
        ok = built and have("built") and have("mdxbuilt") and not have("live") and "Built once" in served and "On demand" in served
        record("compiler_routes", "prerender: true in .md frontmatter (and export const prerender in .mdx) prerenders in server output",
               "docs.astro.build/en/guides/on-demand-rendering/ (per-page prerender opt-in)",
               "dist/client/built/index.html and mdxbuilt written, live.md stays on demand, both served",
               ok, "built=%s files built=%s mdx=%s live=%s served=%r %s" % (built, have("built"), have("mdxbuilt"), have("live"), served[:120], "" if built else tail(self.site.build_log, 300)),
               "", "cli/src/gen.blood md_prerender")


def _png(w, h):
    import struct, zlib
    raw = b"".join(b"\x00" + b"\xc0\x10\x20" * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


class ImageEndpoint:
    """Astro's on-demand image endpoint (`/_image?href=...&w=...&f=...`) as `<base>/_bs/image` in server output: a local
    image is resized, missing sources 404, remote hosts outside the config's `image()` allowlist 403."""
    def __init__(self):
        cfg = ("namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n        site: \"https://fixture.test\"\n        output: .Server\n    }\n}\n\n"
               "pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {\n    bloodstro.extras.imgsvc.ImageConfig { domains: [\"images.example.com\"] }\n}\n")
        self.site = Site("cimgep", {"src/pages/index.bstro": "<p>i</p>\n", "bloodstro.config.blood": cfg}, output="server")

    def run(self):
        import struct
        s = self.site
        s.generate()
        os.makedirs(os.path.join(s.dir, "public"), exist_ok=True)
        open(os.path.join(s.dir, "public", "x.png"), "wb").write(_png(40, 20))
        r = subprocess.run([BIN, "build"], cwd=s.dir, env=ENV, capture_output=True, text=True, timeout=900)
        s.build_ok = r.returncode == 0
        s.build_log = r.stdout + r.stderr
        res = {}
        if s.build_ok and s.start():
            try:
                a = s.get("/_bs/image?href=/x.png&w=10&f=png")
                res["resized"] = (a.status, a.headers.get("content-type", a.headers.get("Content-Type", "")), struct.unpack(">II", a.body[16:24]) if a.body[:4] == b"\x89PNG" else None)
                res["missing"] = s.get("/_bs/image?href=/nope.png&w=10").status
                res["remote_denied"] = s.get("/_bs/image?href=https://evil.example.org/a.png&w=10").status
                res["remote_listed"] = s.get("/_bs/image?href=https://images.example.com/a.png&w=10").status
            finally:
                s.stop()
        ok = (res.get("resized", (0,))[0] == 200 and res["resized"][2] == (10, 5) and "image/png" in res["resized"][1]
              and res.get("missing") == 404 and res.get("remote_denied") == 403 and res.get("remote_listed") not in (0, 403))
        record("compiler_routes", "server output mounts the on-demand image endpoint (<base>/_bs/image) with the config allowlist",
               "docs.astro.build/en/reference/image-service-reference/ (/_image endpoint; image.domains)",
               "resized local PNG 10x5, 404 missing, 403 unlisted remote, listed remote not 403", ok,
               "built=%s %s %s" % (s.build_ok, res, "" if s.build_ok else tail(s.build_log, 300)), "", "cli/src/gen.blood image_endpoint_source")


class BuildPagesNoStream:
    """The generated `site.routes.build_pages` provides `bloodstro.rt.Stream.Off` itself: user code (a sitemap or feed
    endpoint) lists the pages without declaring Stream."""
    EP = ("namespace site.e_pagelist\npub const prerender: bool = true\n"
          "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, std.sys.Process } {\n"
          "    try {\n        let paths = site.routes.build_pages(site.config.config())?\n"
          "        http.Response.text(200, std.text.join(paths, \",\"))\n    } catch {\n        _ => http.Response.text(500, \"failed\"),\n    }\n}\n")

    def __init__(self):
        self.site = Site("cbuildpages", {"src/pages/index.bstro": "<p>i</p>\n", "src/pages/about.bstro": "<p>a</p>\n", "src/pages/pagelist.blood": self.EP}, output="static")

    def run(self):
        built = self.site.build()
        f = os.path.join(self.site.dir, "dist", "pagelist", "index.html")
        txt = open(f).read() if built and os.path.exists(f) else None
        parts = txt.split(",") if txt else []
        ok = "/about" in parts and "/" in parts
        record("compiler_routes", "build_pages lists the pages without the caller declaring Stream",
               "REQUESTS (compare-agent, build_pages API): the generated API provides Stream.Off", "an endpoint with the plain needs row builds and lists /, /about",
               ok, "built=%s file=%r log=%s" % (built, txt, tail(self.site.build_log, 500) if not built else ""), "", "cli/src/gen.blood (build_pages)")
