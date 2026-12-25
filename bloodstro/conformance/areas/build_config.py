"""Build/config: how the CLI reads `bloodstro.config.blood` (Astro 7.5.3 config reference,
docs.astro.build/en/reference/configuration-reference/). Each check builds a real project with the real CLI."""
from lib import *
import lib

SUSPECT = "cli/src/project.blood (cfg_fields, parse_cfg)"
AREA = "build_config"

PAGE = "---\nlet n: u64 = 2\n---\n<html><head><title>T</title></head><body><p id=\"v\">HOME {n}</p></body></html>\n<style>p { color: tomato }</style>\n"


def cfg(body, extra_top=""):
    return ("namespace site.config\n\n%spub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n%s\n    }\n}\n"
            % (extra_top, body))


def build(name, files, args=()):
    """Builds a fresh project `name` under TMP; returns (dir, CompletedProcess)."""
    d = os.path.join(TMP, name)
    shutil.rmtree(d, ignore_errors=True)
    for rel, text in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb" if isinstance(text, bytes) else "w") as f:
            f.write(text)
    r = None
    for attempt in range(6):
        if attempt:
            time.sleep(4)
        r = subprocess.run([BIN, "build", *args], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
        if r.returncode == 0 or "superseded" not in (r.stdout + r.stderr):
            break
    return d, r


def read(d, rel):
    p = os.path.join(d, rel)
    return open(p, errors="replace").read() if os.path.exists(p) else ""


SLUG = ("---\nexport prerender = true\npub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath> {\n"
        "    let v: Vec<bloodstro.rt.StaticPath> = [bloodstro.rt.StaticPath.of(\"slug\", \"a\")]\n    v\n}\n"
        "let slug = ctx.param(\"slug\")\n---\n<html><body><p>post-{slug}</p></body></html>\n")


class ConfigSuite:
    def __init__(self):
        self.site = Site("build-config", {}, output="static")
        self.mode = "preview"

    def rec(self, name, astro, expected, fn):
        try:
            ok, actual = fn()
        except Exception as e:  # noqa
            ok, actual = False, "exception: %r" % (e,)
        record(AREA, name, astro, expected, ok, actual, "fixture %s" % os.path.join(TMP, "bc-*"), SUSPECT)

    def run(self):
        names = []

        def t(name, astro, expected, fn):
            names.append(name)
            self.rec(name, astro, expected, fn)

        # braces, commas and comments inside values must not change what the CLI reads
        def tricky():
            body = ('        // output: .Server\n'
                    '        // build_format: .File\n'
                    '        site: "https://x.test/{a},b} // output: .Server"\n'
                    '        output: .Static\n'
                    '        inline_limit: 1_000_000 // not a string\n'
                    '        redirects: [bloodstro.rt.Redirect { from: "/old", to: "/new" }]')
            d, r = build("bc-tricky", {"bloodstro.config.blood": cfg(body), "src/pages/index.bstro": PAGE})
            idx = read(d, "dist/index.html")
            ok = (r.returncode == 0 and "HOME 2" in idx and not os.path.exists(os.path.join(d, "dist/server"))
                  and os.path.exists(os.path.join(d, "dist/index.html"))
                  and not os.path.exists(os.path.join(d, "dist/index.html.html")) and "<style" in idx)
            if ok:
                shutil.rmtree(d, ignore_errors=True)
            return ok, "rc=%d server_dir=%s inline_style=%s %s" % (
                r.returncode, os.path.exists(os.path.join(d, "dist/server")), "<style" in idx, tail(r.stderr, 300))
        t("config values with braces, commas and comments are read literally",
          "astro.config is evaluated as code, so a comment or a string never changes the options",
          "static build (output: .Static despite `output: .Server` in a comment and in a string), `inline_limit: 1_000_000` inlines the stylesheet, build_format stays directory",
          tricky)

        def exists(d, rel):
            return os.path.exists(os.path.join(d, rel))

        def keep_if_ok(d, ok):
            if ok:
                shutil.rmtree(d, ignore_errors=True)

        # srcDir
        def src_dir():
            d, r = build("bc-srcdir", {"bloodstro.config.blood": cfg('        output: .Static\n        src_dir: "./app/"'),
                                       "app/pages/index.bstro": PAGE, "app/pages/blog/[slug].bstro": SLUG,
                                       "app/layouts/L.bstro": "<main><slot /></main>\n"})
            ok = (r.returncode == 0 and "HOME 2" in read(d, "dist/index.html") and "post-a" in read(d, "dist/blog/a/index.html")
                  and not exists(d, "src"))
            keep_if_ok(d, ok)
            return ok, "rc=%d index=%s %s" % (r.returncode, exists(d, "dist/index.html"), tail(r.stderr, 300))
        t("srcDir: pages are read from the configured directory", "`srcDir: './app/'`: the source folder (pages, layouts, components)",
          "build succeeds with only app/ present; index and a dynamic page are written", src_dir)

        # publicDir
        def public_dir():
            d, r = build("bc-public", {"bloodstro.config.blood": cfg('        output: .Static\n        public_dir: "static"'),
                                       "src/pages/index.bstro": PAGE, "static/robots.txt": "User-agent: *\n",
                                       "public/ignored.txt": "no\n"})
            ok = (r.returncode == 0 and read(d, "dist/robots.txt").startswith("User-agent") and not exists(d, "dist/ignored.txt"))
            keep_if_ok(d, ok)
            return ok, "rc=%d robots=%r ignored=%s %s" % (r.returncode, read(d, "dist/robots.txt")[:20], exists(d, "dist/ignored.txt"), tail(r.stderr, 200))
        t("publicDir: files are copied from the configured directory", "`publicDir: './static/'`: static files copied as-is to the output root",
          "static/robots.txt is in dist/, public/ignored.txt is not", public_dir)

        # outDir
        def out_dir():
            d, r = build("bc-outdir", {"bloodstro.config.blood": cfg('        output: .Static\n        out_dir: "build/site"'),
                                       "src/pages/index.bstro": PAGE})
            ok = r.returncode == 0 and "HOME 2" in read(d, "build/site/index.html") and not exists(d, "dist") and "build/site" in r.stderr
            keep_if_ok(d, ok)
            return ok, "rc=%d out=%s dist=%s %s" % (r.returncode, exists(d, "build/site/index.html"), exists(d, "dist"), tail(r.stderr, 200))
        t("outDir: the build is written to the configured directory", "`outDir: './build/site'`: where `astro build` writes",
          "build/site/index.html exists, dist/ does not, the summary names build/site", out_dir)

        # cacheDir
        def cache_dir():
            d, r = build("bc-cache", {"bloodstro.config.blood": cfg('        output: .Static\n        cache_dir: ".cache/bs"'),
                                      "src/pages/index.bstro": PAGE})
            ok = (r.returncode == 0 and exists(d, ".cache/bs/gen") and not exists(d, ".bloodstro/gen") and not exists(d, ".bloodstro/bin")
                  and "HOME 2" in read(d, "dist/index.html"))
            keep_if_ok(d, ok)
            return ok, "rc=%d cache gen=%s old gen=%s %s" % (r.returncode, exists(d, ".cache/bs/gen"), exists(d, ".bloodstro/gen"), tail(r.stderr, 200))
        t("cacheDir: generated sources and binaries go to the configured directory", "`cacheDir: './.cache/bs'`: cache for build artifacts",
          ".cache/bs/gen exists, .bloodstro/gen and .bloodstro/bin do not", cache_dir)

        # build.serverEntry
        def server_entry():
            d, r = build("bc-entry", {"bloodstro.config.blood": cfg('        output: .Server\n        server_entry: "main"'),
                                      "src/pages/index.bstro": PAGE})
            ok = r.returncode == 0 and not exists(d, "dist/server") and exists(d, "dist/main") and exists(d, "dist/client")
            keep_if_ok(d, ok)
            return ok, "rc=%d main=%s server=%s %s" % (r.returncode, exists(d, "dist/main"), exists(d, "dist/server"), tail(r.stderr, 200))
        t("build.serverEntry: the server binary has the configured name", "`build.serverEntry: 'main.mjs'`: file name of the server entry in dist/server",
          "dist/main is the server binary, dist/server does not exist, dist/client exists", server_entry)

        # build.inlineStylesheets
        def inline(mode, want_inline, extra=""):
            def run():
                d, r = build("bc-inline-" + mode, {"bloodstro.config.blood": cfg('        output: .Static\n        inline_stylesheets: "%s"%s' % (mode, extra)),
                                                  "src/pages/index.bstro": PAGE})
                idx = read(d, "dist/index.html")
                has_style = re.search(r"<style[^>]*>[^<]*tomato", idx) is not None
                has_link = re.search(r'<link rel="stylesheet" href="/_bs/(?:[\w-]+\.)?[0-9a-f]+\.css">', idx) is not None
                ok = r.returncode == 0 and (has_style and not has_link if want_inline else has_link and not has_style)
                keep_if_ok(d, ok)
                return ok, "rc=%d inline=%s link=%s %s" % (r.returncode, has_style, has_link, tail(r.stderr, 200))
            return run
        t("build.inlineStylesheets always: the stylesheet is inlined", "`build.inlineStylesheets: 'always'`: all CSS in <style> tags",
          "<style> with the rule in head, no stylesheet link", inline("always", True))
        t("build.inlineStylesheets never: the stylesheet is linked", "`build.inlineStylesheets: 'never'`: every stylesheet is an external file",
          "one fingerprinted /_bs/<hash>.css link, no <style> (also when inline_limit would allow inlining)", inline("never", False, "\n        inline_limit: 100000"))
        t("build.inlineStylesheets auto: small stylesheets are inlined", "`build.inlineStylesheets: 'auto'`: CSS under assetsInlineLimit (4096 bytes) is inlined",
          "the 24-byte stylesheet is inlined", inline("auto", True))

        # build.assetsPrefix and build.assets
        def assets_keys():
            files = {"bloodstro.config.blood": cfg('        output: .Static\n        build_assets: "_assets"\n        assets_prefix: "https://cdn.test/x/"\n        view_transitions: true\n        inline_stylesheets: "never"'),
                     "src/pages/index.bstro": PAGE.replace("<head>", "<head><script>/*x*/</script>") + "<script>import \"../s.js\"</script>\n",
                     "src/s.js": "console.log(1)\n"}
            d, r = build("bc-assets", files)
            idx = read(d, "dist/index.html")
            css = re.findall(r'href="(https://cdn\.test/x/_assets/(?:[\w-]+\.)?[0-9a-f]+\.css)"', idx)
            js = re.findall(r'src="(https://cdn\.test/x/_assets/[^"]+\.js)"', idx)
            on_disk = os.path.isdir(os.path.join(d, "dist/_assets")) and not os.path.exists(os.path.join(d, "dist/_bs"))
            files_ok = all(os.path.exists(os.path.join(d, "dist", u.split("https://cdn.test/x/")[1])) for u in css + js)
            leftovers = [m for m in re.findall(r'(?:href|src)="([^"]*_bs/[^"]*)"', idx)]
            ok = r.returncode == 0 and len(css) == 1 and len(js) >= 2 and on_disk and files_ok and not leftovers
            keep_if_ok(d, ok)
            return ok, "rc=%d css=%s js=%s dist/_assets=%s files=%s leftovers=%s %s" % (r.returncode, css, js, on_disk, files_ok, leftovers, tail(r.stderr, 200))
        t("build.assets and build.assetsPrefix: asset URLs use the CDN prefix and directory", "`build.assetsPrefix: 'https://cdn.test/x'`, `build.assets: '_assets'`: <prefix>/_assets/<file>",
          "stylesheet and scripts (router and page bundle) are https://cdn.test/x/_assets/<hash>.<ext>; the files are in dist/_assets, there is no dist/_bs and no /_bs/ URL", assets_keys)

        def assets_prefix_base():
            files = {"bloodstro.config.blood": cfg('        output: .Static\n        base: "/docs"\n        assets_prefix: "/cdn"\n        inline_stylesheets: "never"'),
                     "src/pages/index.bstro": PAGE}
            d, r = build("bc-assets-base", files)
            idx = read(d, "dist/docs/index.html") or read(d, "dist/index.html")
            ok = r.returncode == 0 and re.search(r'href="/cdn/_bs/(?:[\w-]+\.)?[0-9a-f]+\.css"', idx) is not None
            keep_if_ok(d, ok)
            return ok, "rc=%d head=%s %s" % (r.returncode, idx[:300], tail(r.stderr, 200))
        t("build.assetsPrefix replaces base for asset URLs", "assetsPrefix: assets use the prefix instead of `base`",
          "href=/cdn/_bs/<hash>.css even though base is /docs", assets_prefix_base)

        # values computed by Blood code in the config (Astro evaluates astro.config.mjs)
        def computed():
            top = 'fn docs_base() -> str {\n    let a = "/do"\n    "${a}cs"\n}\n\nconst KB: u64 = 1024\n\n'
            body = '        output: .Static\n        base: docs_base()\n        inline_limit: KB / 100'
            d, r = build("bc-computed", {"bloodstro.config.blood": cfg(body, top), "src/pages/index.bstro": PAGE})
            idx = read(d, "dist/docs/index.html") or read(d, "dist/index.html")
            # base /docs: the stylesheet link is under /docs; inline_limit 10 bytes (the default 4096 would inline it) links it
            link = re.search(r'href="/docs/_bs/(?:[\w-]+\.)?[0-9a-f]+\.css"', idx) is not None
            ok = r.returncode == 0 and link and "<style" not in idx and exists(d, "dist/index.html") and "HOME 2" in idx
            keep_if_ok(d, ok)
            return ok, "rc=%d link=%s head=%s %s" % (r.returncode, link, idx[:300], tail(r.stderr, 300))
        t("config values computed by functions and arithmetic are evaluated", "astro.config.mjs is evaluated as code: a function call or an expression gives the option's value",
          "`inline_limit: KB / 100` (10 bytes) links the stylesheet (default 4096 inlines it), under `base: docs_base()` = /docs", computed)

        def computed_let_env():
            text = ("namespace site.config\n\npub fn config() -> bloodstro.rt.Config needs { std.sys.Env } {\n    let base = \"/x\"\n"
                    "    bloodstro.rt.Config {\n        site: \"https://fixture.test\"\n        output: .Static\n        base: base\n"
                    "        prefetch: std.sys.Env.var(\"BS_TEST_PREFETCH\") ?? \"tap\"\n    }\n}\n")
            d = os.path.join(TMP, "bc-let-env")
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(os.path.join(d, "src/pages"))
            open(os.path.join(d, "bloodstro.config.blood"), "w").write(text)
            open(os.path.join(d, "src/pages/index.bstro"), "w").write(PAGE.replace("<p id", '<a href="/x/a">a</a><p id'))
            env = dict(ENV, BS_TEST_PREFETCH="hover")
            r = subprocess.run([BIN, "build"], cwd=d, env=env, capture_output=True, text=True, timeout=900)
            idx = read(d, "dist/index.html")
            ok1 = r.returncode == 0 and '<meta name="bs-prefetch" content="hover">' in idx and 'src="/x/_bs/' in idx
            env2 = dict(ENV, BS_TEST_PREFETCH="viewport")
            r2 = subprocess.run([BIN, "build"], cwd=d, env=env2, capture_output=True, text=True, timeout=900)
            idx2 = read(d, "dist/index.html")
            ok = ok1 and r2.returncode == 0 and '<meta name="bs-prefetch" content="viewport">' in idx2
            keep_if_ok(d, ok)
            return ok, "rc=%d/%d first hover=%s base /x=%s second viewport=%s %s" % (r.returncode, r2.returncode, '"hover"' in idx, 'src="/x/_bs/' in idx, '"viewport"' in idx2, tail(r.stderr + r2.stderr, 300))
        t("config values from a let binding and an environment read are evaluated, again on each build", "astro.config.mjs can use variables and process.env",
          "`base: base` (let) gives /x URLs; `prefetch` from the environment is hover, then viewport on the next build", computed_let_env)

        def client_prerender_bridge():
            meta = '<meta name="bs-prefetch-prerender">'
            d1, r1 = build("bc-cp-on", {"bloodstro.config.blood": cfg('        output: .Static\n        prefetch: "hover"\n        client_prerender: true'), "src/pages/index.bstro": PAGE})
            i1 = read(d1, "dist/index.html")
            d2, r2 = build("bc-cp-def", {"bloodstro.config.blood": cfg('        output: .Static\n        prefetch: "hover"'), "src/pages/index.bstro": PAGE})
            i2 = read(d2, "dist/index.html")
            d3, r3 = build("bc-cp-nopref", {"bloodstro.config.blood": cfg('        output: .Static\n        client_prerender: true'), "src/pages/index.bstro": PAGE})
            i3 = read(d3, "dist/index.html")
            ok1 = r1.returncode == 0 and meta in i1 and '<meta name="bs-prefetch" content="hover">' in i1
            ok2 = r2.returncode == 0 and meta not in i2 and '<meta name="bs-prefetch" content="hover">' in i2
            ok3 = r3.returncode == 0 and meta not in i3 and '<meta name="bs-prefetch"' not in i3
            keep_if_ok(d1, ok1 and ok2 and ok3)
            return ok1 and ok2 and ok3, "on=%s def_absent=%s no_prefetch_absent=%s rc=%d/%d/%d %s" % (
                meta in i1, meta not in i2, meta not in i3, r1.returncode, r2.returncode, r3.returncode, tail(r1.stderr + r2.stderr + r3.stderr, 300))
        t("experimental.clientPrerender bridge (client_prerender + prefetch injects speculation-prerender meta)", "Astro plugin-manifest.js injects clientPrerender rules only when clientPrerender && config.prefetch (defaults.js:60 default false)",
          "client_prerender: true + prefetch: \"hover\" emits <meta name=\"bs-prefetch-prerender\">; default off omits it; without prefetch it is omitted", client_prerender_bridge)

        # Astro `prefetch: { prefetchAll, defaultStrategy }` object options in Blood config syntax:
        # flat Config fields `prefetch_all: <bool>` and `prefetch_default_strategy: "<strategy>"`
        # (optionally with `prefetch: "<strategy>"` as the defaultStrategy string). Writing either
        # `prefetch_all` or `prefetch_default_strategy` selects Astro's object semantics; the legacy
        # `prefetch: "<strategy>"` string shorthand alone keeps prefetching all links.
        PF_META = '<meta name="bs-prefetch" content="%s">'
        PF_ALL = '<meta name="bs-prefetch-all">'

        def prefetch_object_false():
            d1, r1 = build("bc-pf-obj-f1", {"bloodstro.config.blood": cfg('        output: .Static\n        prefetch_all: false\n        prefetch_default_strategy: "viewport"'), "src/pages/index.bstro": PAGE})
            i1 = read(d1, "dist/index.html")
            d2, r2 = build("bc-pf-obj-f2", {"bloodstro.config.blood": cfg('        output: .Static\n        prefetch: "hover"\n        prefetch_all: false'), "src/pages/index.bstro": PAGE})
            i2 = read(d2, "dist/index.html")
            script = "/_bs/bs-prefetch." in i1
            ok = (r1.returncode == 0 and r2.returncode == 0
                  and PF_META % "viewport" in i1 and PF_ALL not in i1 and script
                  and PF_META % "hover" in i2 and PF_ALL not in i2 and "/_bs/bs-prefetch." in i2)
            keep_if_ok(d1, ok)
            keep_if_ok(d2, ok)
            return ok, "rc=%d/%d all=%s/%s content_vp=%s content_hover=%s %s" % (
                r1.returncode, r2.returncode, PF_ALL in i1, PF_ALL in i2, (PF_META % "viewport") in i1, (PF_META % "hover") in i2, tail(r1.stderr + r2.stderr, 200))
        t("prefetch object form with prefetchAll false emits defaultStrategy meta without prefetch-all",
          "Astro prefetch: { prefetchAll: false, defaultStrategy: 'viewport' }: defaultStrategy defaults to hover, prefetchAll to false",
          "Blood `prefetch_all: false, prefetch_default_strategy: \"viewport\"` (or `prefetch: \"hover\", prefetch_all: false`) emits `<meta name=\"bs-prefetch\" content=\"viewport\">` (or hover) and no `bs-prefetch-all` meta, with the prefetch script",
          prefetch_object_false)

        def prefetch_object_true_and_default_strategy_only():
            d1, r1 = build("bc-pf-obj-t1", {"bloodstro.config.blood": cfg('        output: .Static\n        prefetch_all: true\n        prefetch_default_strategy: "tap"'), "src/pages/index.bstro": PAGE})
            i1 = read(d1, "dist/index.html")
            d2, r2 = build("bc-pf-obj-t2", {"bloodstro.config.blood": cfg('        output: .Static\n        prefetch_all: true'), "src/pages/index.bstro": PAGE})
            i2 = read(d2, "dist/index.html")
            d3, r3 = build("bc-pf-obj-ds", {"bloodstro.config.blood": cfg('        output: .Static\n        prefetch_default_strategy: "load"'), "src/pages/index.bstro": PAGE})
            i3 = read(d3, "dist/index.html")
            ok = (r1.returncode == 0 and r2.returncode == 0 and r3.returncode == 0
                  and PF_META % "tap" in i1 and PF_ALL in i1
                  and PF_META % "hover" in i2 and PF_ALL in i2
                  and PF_META % "load" in i3 and PF_ALL not in i3 and "/_bs/bs-prefetch." in i3)
            for d in (d1, d2, d3):
                keep_if_ok(d, ok)
            return ok, "tap_all=%s/%s default_hover_all=%s/%s ds_only=%s/%s rc=%d/%d/%d %s" % (
                (PF_META % "tap") in i1, PF_ALL in i1, (PF_META % "hover") in i2, PF_ALL in i2,
                (PF_META % "load") in i3, PF_ALL in i3, r1.returncode, r2.returncode, r3.returncode, tail(r1.stderr + r2.stderr + r3.stderr, 200))
        t("prefetch object form prefetchAll true and defaultStrategy-only semantics match Astro",
          "Astro prefetch: { prefetchAll: true, defaultStrategy: 'tap' } prefetches all links with tap; defaultStrategy alone keeps prefetchAll false",
          "`prefetch_all: true, prefetch_default_strategy: \"tap\"` emits content tap + bs-prefetch-all; `prefetch_all: true` alone defaults strategy to hover; `prefetch_default_strategy: \"load\"` alone omits bs-prefetch-all",
          prefetch_object_true_and_default_strategy_only)

        def prefetch_object_computed_env():
            text = ("namespace site.config\n\npub fn config() -> bloodstro.rt.Config needs { std.sys.Env } {\n"
                    "    bloodstro.rt.Config {\n        output: .Static\n"
                    "        prefetch_all: (std.sys.Env.var(\"BS_TEST_PF_ALL\") ?? \"false\") == \"true\"\n"
                    "        prefetch_default_strategy: std.sys.Env.var(\"BS_TEST_PF_STRAT\") ?? \"hover\"\n"
                    "    }\n}\n")
            d = os.path.join(TMP, "bc-pf-obj-env")
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(os.path.join(d, "src/pages"))
            open(os.path.join(d, "bloodstro.config.blood"), "w").write(text)
            open(os.path.join(d, "src/pages/index.bstro"), "w").write(PAGE)
            r1 = subprocess.run([BIN, "build"], cwd=d, env=dict(ENV, BS_TEST_PF_ALL="false", BS_TEST_PF_STRAT="tap"), capture_output=True, text=True, timeout=900)
            i1 = read(d, "dist/index.html")
            r2 = subprocess.run([BIN, "build"], cwd=d, env=dict(ENV, BS_TEST_PF_ALL="true", BS_TEST_PF_STRAT="viewport"), capture_output=True, text=True, timeout=900)
            i2 = read(d, "dist/index.html")
            ok = (r1.returncode == 0 and r2.returncode == 0
                  and PF_META % "tap" in i1 and PF_ALL not in i1
                  and PF_META % "viewport" in i2 and PF_ALL in i2)
            keep_if_ok(d, ok)
            return ok, "rc=%d/%d off=%s/%s on=%s/%s %s" % (
                r1.returncode, r2.returncode, (PF_META % "tap") in i1, PF_ALL in i1,
                (PF_META % "viewport") in i2, PF_ALL in i2, tail(r1.stderr + r2.stderr, 200))
        t("prefetch_all and prefetch_default_strategy accept computed environment expressions",
          "Astro astro.config.mjs evaluates prefetch: { prefetchAll: !!process.env.X, defaultStrategy: process.env.S } as code",
          "computed bool and str expressions are evaluated by the compiled config on each build", prefetch_object_computed_env)

        # invalid values are reported, not guessed
        def invalid():
            d, r = build("bc-invalid", {"bloodstro.config.blood": cfg('        output: .Static\n        out_dir: "../outside"\n        inline_stylesheets: "sometimes"'),
                                        "src/pages/index.bstro": PAGE})
            err = r.stdout + r.stderr
            ok = r.returncode != 0 and "out_dir" in err and "inline_stylesheets" in err and not os.path.exists(os.path.join(os.path.dirname(d), "outside"))
            keep_if_ok(d, ok)
            return ok, "rc=%d %s" % (r.returncode, tail(err, 300))
        t("invalid directory and stylesheet values fail the build with the key name", "Astro validates `outDir`, `build.inlineStylesheets` with zod and names the option",
          "non-zero exit, message names out_dir and inline_stylesheets, nothing written outside the project", invalid)

        lib._cleanup(self.site, AREA, names)


def suites():
    return [ConfigSuite()]
