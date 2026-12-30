"""Build/integrations: the Astro 7.5.3 integrations API (docs.astro.build/en/reference/integrations-reference/) against
an Astro build of the same integration. The integration injects a route and scripts in `config:setup`, logs in
`routes:resolved` and `build:start`, writes a file in `build:done`. Each check runs the real CLI and the real `astro build`."""
from lib import *
import lib

SUSPECT = "cli/src/integrations.blood, islands/src/integration.blood, hook calls in cli/src/main.blood (prepare, cmd_build), gen.blood (list_src_files, injected_head)"
AREA = "build_integrations"

INDEX_BSTRO = "<html><head><title>T</title></head><body><p>HOME</p></body></html>\n"
INDEX_ASTRO = "---\n---\n" + INDEX_BSTRO

BLOOD_CONFIG = """namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://fixture.test"
        output: .Static
        integrations: ["site.integrations.demo"]
    }
}
"""

BLOOD_DEMO = """namespace site.integrations.demo

pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) {
    api.inject_route_with("/robots.txt", "integrations/robots_route.blood", true)
    api.inject_script(.HeadInline, "window.__integ = 'head'")
    api.inject_script(.Page, "window.__page = 2")
    api.log("setup ${api.mode}")
}

pub fn routes_resolved(mut api: bloodstro.islands.IntegrationApi) {
    api.log("routes=${api.routes.len()}")
}

pub fn build_start(mut api: bloodstro.islands.IntegrationApi) {
    api.log("build starting")
}

pub fn build_done(mut api: bloodstro.islands.IntegrationApi) needs { std.sys.Fs } fails { std.sys.IoError } {
    let t = std.bytes.Bytes.new()
    for r in api.routes {
        if !t.is_empty() { t.push_byte(',') }
        t.push_str(r.clone())
    }
    std.sys.write_text(std.path.join(api.out_dir, "build-done.txt"), t.to_str() ?? "")?
    api.log("done")
}
"""

ORDER_ASTRO = """import { writeFileSync } from 'node:fs';
const last = (u) => String(u.pathname).split('/').filter(Boolean).pop();
const demo = { name: 'demo', hooks: {
  'astro:config:setup': ({ logger }) => logger.info('config:setup'),
  'astro:route:setup': ({ route, logger }) => logger.info('route:setup ' + route.route),
  'astro:routes:resolved': ({ routes, logger }) => logger.info('routes=' + routes.length),
  'astro:config:done': ({ logger }) => logger.info('config:done'),
  'astro:build:start': ({ logger }) => logger.info('build:start'),
  'astro:build:setup': ({ target, logger }) => logger.info('build:setup ' + target),
  'astro:build:ssr': ({ logger }) => logger.info('build:ssr'),
  'astro:build:generated': ({ dir, logger }) => logger.info('build:generated ' + last(dir)),
  'astro:build:done': ({ dir, logger }) => logger.info('build:done ' + last(dir)),
} };
%s
"""
ORDER_ASTRO_STATIC = ORDER_ASTRO % "export default { devToolbar: { enabled: false }, integrations: [demo] };"
ORDER_ASTRO_SERVER = ("import node from '@astrojs/node';\n" + ORDER_ASTRO % "export default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }, integrations: [demo] };")
ORDER_BLOOD = """namespace site.integrations.order

fn leaf(p: str) -> str { std.path.file_name(p) ?? "" }

pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) { api.log("config:setup") }
pub fn route_setup(mut api: bloodstro.islands.IntegrationApi) { api.log("route:setup ${api.route}") }
pub fn routes_resolved(mut api: bloodstro.islands.IntegrationApi) { api.log("routes=${api.routes.len()}") }
pub fn config_done(mut api: bloodstro.islands.IntegrationApi) { api.log("config:done") }
pub fn build_start(mut api: bloodstro.islands.IntegrationApi) { api.log("build:start") }
pub fn build_setup(mut api: bloodstro.islands.IntegrationApi) { api.log("build:setup ${api.target}") }
pub fn build_ssr(mut api: bloodstro.islands.IntegrationApi) { api.log("build:ssr") }
pub fn build_generated(mut api: bloodstro.islands.IntegrationApi) { api.log("build:generated ${leaf(api.out_dir)}") }
pub fn build_done(mut api: bloodstro.islands.IntegrationApi) { api.log("build:done ${leaf(api.out_dir)}") }
"""
ORDER_BLOOD_CONFIG = BLOOD_CONFIG.replace("site.integrations.demo", "site.integrations.order")
ORDER_B_PAGE = "<html><head><title>B</title></head><body><p>B</p></body></html>\n"


def hook_messages(log):
    """Astro dev can emit JSON while Astro build and Bloodstro use text."""
    for line in log.splitlines():
        if line.startswith("{"):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict) and entry.get("label") == "demo" and isinstance(entry.get("message"), str):
                yield entry["message"].strip()
            continue
        match = re.search(r"\[(?:demo|integration)\]\s+(.*)", line)
        if match:
            yield match.group(1).strip()


def order_messages(log):
    """`[demo]`/`[integration]` lines in order; Astro runs route:setup and routes:resolved a second time with its internal
    routes (dropped: repeats), and sorts routes its own way (the route:setup block is compared sorted)."""
    out, seen = [], set()
    for msg in hook_messages(log):
        if msg in seen and (msg.startswith("route:setup") or msg.startswith("routes=")):
            continue
        if msg.startswith("routes=") and any(x.startswith("routes=") for x in out):
            continue
        seen.add(msg)
        out.append(msg)
    i = 0
    while i < len(out):
        if out[i].startswith("route:setup"):
            j = i
            while j < len(out) and out[j].startswith("route:setup"):
                j += 1
            out[i:j] = sorted(out[i:j])
            i = j
        else:
            i += 1
    return out

BLOOD_ROBOTS = """namespace site.integrations.robots_route

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    http.Response.text(200, "User-agent: *\\nAllow: /\\n")
}
"""

ASTRO_CONFIG = """const demo = {
  name: 'demo',
  hooks: {
    'astro:config:setup': ({ injectRoute, injectScript, logger, command }) => {
      injectRoute({ pattern: '/robots.txt', entrypoint: './integrations/robots.js', prerender: true });
      injectScript('head-inline', "window.__integ = 'head'");
      injectScript('page', "window.__page = 2");
      logger.info('setup ' + (command === 'dev' ? 'development' : 'production'));
    },
    'astro:routes:resolved': ({ routes, logger }) => { logger.info('routes=' + routes.length); },
    'astro:build:start': ({ logger }) => logger.info('build starting'),
    'astro:build:done': ({ dir, pages, logger }) => {
      writeFileSync(new URL('build-done.txt', dir), pages.map(p => '/' + p.pathname.replace(/\\/$/, '')).join(','));
      logger.info('done');
    },
  },
};
import { writeFileSync } from 'node:fs';
export default { devToolbar: { enabled: false }, site: 'https://fixture.test', integrations: [demo] };
"""

ASTRO_DEV_CONFIG = """export default { devToolbar: { enabled: false }, integrations: [{ name: 'demo', hooks: {
  'astro:config:setup': ({ addMiddleware, logger }) => { addMiddleware({ entrypoint: new URL('./integrations/mw.js', import.meta.url).pathname, order: 'pre' }); logger.info('setup'); },
  'astro:server:setup': ({ logger }) => logger.info('server setup'),
  'astro:server:start': ({ logger }) => logger.info('server start'),
  'astro:server:done': ({ logger }) => logger.info('server done'),
} }] };
"""

ASTRO_MW = "export const onRequest = async (ctx, next) => { const r = await next(); r.headers.set('x-from-mw', '1'); return r; };\n"

BLOOD_DEV_CONFIG = BLOOD_CONFIG.replace("site.integrations.demo", "site.integrations.dev")

BLOOD_DEV = """namespace site.integrations.dev

pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) {
    api.add_middleware("integrations/mw.blood", "pre")
    api.log("setup")
}

pub fn server_setup(mut api: bloodstro.islands.IntegrationApi) { api.log("server setup") }
pub fn server_start(mut api: bloodstro.islands.IntegrationApi) { api.log("server start") }
pub fn server_done(mut api: bloodstro.islands.IntegrationApi) { api.log("server done") }
"""

BLOOD_MW = """namespace site.middleware

pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {
    ctx.add_header("x-from-mw", "1")
}
"""

ASTRO_ROBOTS = 'export function GET() { return new Response("User-agent: *\\nAllow: /\\n"); }\n'

ASTRO_FAIL_CONFIG = """export default { devToolbar: { enabled: false }, integrations: [{ name: 'bad', hooks: {
  'astro:config:setup': ({ logger }) => { throw new Error('boom from integration'); } } }] };
"""

BLOOD_FAIL = """namespace site.integrations.bad

pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) {
    api.fail("boom from integration")
}
"""


def write_files(d, files):
    shutil.rmtree(d, ignore_errors=True)
    for rel, text in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)


def astro_build(name, files):
    d = os.path.join(TMP, name)
    write_files(d, dict(files, **{"package.json": '{"name":"twin","type":"module"}'}))
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
    return d, r.returncode, r.stdout + r.stderr


def blood_build(name, files):
    d = os.path.join(TMP, name)
    write_files(d, files)
    r = None
    for attempt in range(6):
        if attempt:
            time.sleep(4)
        r = subprocess.run([BIN, "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
        if r.returncode == 0 or "superseded" not in (r.stdout + r.stderr):
            break
    return d, r.returncode, r.stdout + r.stderr


def read(d, rel):
    p = os.path.join(d, rel)
    return open(p, errors="replace").read() if os.path.exists(p) else None


def concurrent_runners():
    """Exercise parallel first builds without a seed or a pre-existing store."""
    from pathlib import Path
    root = Path(TMP) / "bi-cold-runners"
    store = root / "store"
    env = dict(ENV, BLOODSTRO_STORE=str(store), BLOODSTRO_NO_SEED="1", BLOOD_JOBS="1")
    projects = [root / name for name in ("left", "right")]
    for d in projects:
        config = BLOOD_CONFIG.replace("        output: .Static", "        output: .Static\n        base: docs_base()")
        config += 'fn docs_base() -> str { "/' + d.name + '" }\n'
        write_files(str(d), {"bloodstro.config.blood": config, "integrations/demo.blood": BLOOD_DEMO,
                             "integrations/robots_route.blood": BLOOD_ROBOTS, "src/pages/index.bstro": INDEX_BSTRO})

    def sync(d):
        return subprocess.run([BIN, "sync"], cwd=d, env=env, capture_output=True, text=True, timeout=600)

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(sync, projects))
    failed = [r.stderr[-400:] for r in results if r.returncode]
    if failed:
        return False, repr(failed)
    owners = {p.read_text().strip() for p in (store / "db").glob("*/.bs-owner")}
    expected = {str(d / ".bloodstro" / kind) for d in projects for kind in ("integ", "cfgeval")}
    missing = expected - owners
    if missing:
        return False, "missing project database owners: " + repr(sorted(missing))
    shutil.rmtree(root, ignore_errors=True)
    return True, "two projects, four distinct compiler databases"


def head_scripts(html, dist):
    """The JS that every <head> script contributes, in order, whitespace and semicolons removed (Astro bundles
    `page` scripts into /_astro/page.<hash>.js, Bloodstro inlines them as module scripts)."""
    head = re.search(r"<head>(.*?)</head>", html, re.S)
    out = []
    for m in re.finditer(r"<script([^>]*)>(.*?)</script>", head.group(1) if head else "", re.S):
        attrs, body = m.group(1), m.group(2)
        src = re.search(r'src="([^"]+)"', attrs)
        if src:
            body = read(dist, src.group(1).lstrip("/")) or ""
        out.append(re.sub(r"[\s;]+", "", body))
    return out


def messages(log):
    """Hook log messages, in order, from `[demo] msg` (Astro) or `[integration] msg` (Bloodstro) lines. Astro calls
    `routes:resolved` a second time with its internal routes (`routes=5`); only the first call is compared."""
    out = []
    for msg in hook_messages(log):
        if msg.startswith("routes=") and any(x.startswith("routes=") for x in out):
            continue
        out.append(msg)
    return out


class IntegrationSuite:
    def __init__(self):
        self.site = Site("build-integrations", {}, output="static")
        self.mode = "preview"

    def rec(self, name, astro, expected, fn):
        try:
            ok, actual = fn()
        except Exception as e:  # noqa
            ok, actual = False, "exception: %r" % (e,)
        record(AREA, name, astro, expected, ok, actual, "fixture %s" % os.path.join(TMP, "bi-*"), SUSPECT)

    def run(self):
        names = []

        def t(name, astro, expected, fn):
            names.append(name)
            self.rec(name, astro, expected, fn)

        ad, arc, alog = astro_build("bi-astro", {"astro.config.mjs": ASTRO_CONFIG, "integrations/robots.js": ASTRO_ROBOTS,
                                                  "src/pages/index.astro": INDEX_ASTRO})
        bd, brc, blog = blood_build("bi-blood", {"bloodstro.config.blood": BLOOD_CONFIG, "integrations/demo.blood": BLOOD_DEMO,
                                                  "integrations/robots_route.blood": BLOOD_ROBOTS, "src/pages/index.bstro": INDEX_BSTRO})

        def built():
            return arc == 0 and brc == 0, "astro rc=%d %s | bloodstro rc=%d %s" % (arc, tail(alog, 200), brc, tail(blog, 400))

        def route():
            a, b = read(ad, "dist/robots.txt"), read(bd, "dist/robots.txt")
            return built()[0] and a is not None and a == b, "astro=%r ours=%r" % (a, b)
        t("injectRoute: the injected endpoint is built at its pattern", "`injectRoute({ pattern, entrypoint })`: adds a route to the project",
          "dist/robots.txt equals the one Astro writes for the same integration", route)

        def scripts():
            a = head_scripts(read(ad, "dist/index.html") or "", os.path.join(ad, "dist"))
            b = head_scripts(read(bd, "dist/index.html") or "", os.path.join(bd, "dist"))
            return built()[0] and a == b and len(a) == 2, "astro=%r ours=%r" % (a, b)
        t("injectScript: page and head-inline scripts land in every <head>, in Astro's order",
          "`injectScript('page' | 'head-inline', content)`: page scripts load as a module, head-inline is an inline <script>",
          "the same two scripts (page module, then head-inline) with the same JS", scripts)

        def order():
            a, b = messages(alog), messages(blog)
            return built()[0] and a == b and len(a) == 4, "astro=%r ours=%r" % (a, b)
        t("hooks run in Astro's order with the same context", "config:setup (mode), routes:resolved (route count), build:start, build:done",
          "log lines `setup production`, `routes=2`, `build starting`, `done` in that order", order)

        def done_file():
            a, b = read(ad, "dist/build-done.txt"), read(bd, "dist/build-done.txt")
            na = sorted(x for x in (a or "").split(",")) if a is not None else None
            nb = sorted(x for x in (b or "").split(",")) if b is not None else None
            return built()[0] and na is not None and na == nb, "astro=%r ours=%r" % (a, b)
        t("build:done sees the output directory and every route", "`astro:build:done({ dir, pages })`: dir is the output, pages the built pages",
          "a file written into the output lists the same routes (`/`, `/robots.txt`)", done_file)

        def failing():
            _, arc2, alog2 = astro_build("bi-astro-fail", {"astro.config.mjs": ASTRO_FAIL_CONFIG, "src/pages/index.astro": INDEX_ASTRO})
            fcfg = BLOOD_CONFIG.replace("site.integrations.demo", "site.integrations.bad")
            _, brc2, blog2 = blood_build("bi-blood-fail", {"bloodstro.config.blood": fcfg, "integrations/bad.blood": BLOOD_FAIL,
                                                           "src/pages/index.bstro": INDEX_BSTRO})
            ok = arc2 != 0 and brc2 != 0 and "boom from integration" in alog2 and "boom from integration" in blog2
            for n in ("bi-astro-fail", "bi-blood-fail"):
                if ok:
                    shutil.rmtree(os.path.join(TMP, n), ignore_errors=True)
            return ok, "astro rc=%d ours rc=%d %s" % (arc2, brc2, tail(blog2, 300))
        t("an integration that fails stops the build with its message", "an error thrown in a hook fails `astro build`",
          "non-zero exit and the message in the output", failing)

        def missing():
            cfg = BLOOD_CONFIG.replace("site.integrations.demo", "site.integrations.nope")
            d, rc, log = blood_build("bi-blood-missing", {"bloodstro.config.blood": cfg, "src/pages/index.bstro": INDEX_BSTRO})
            ok = rc != 0 and "site.integrations.nope" in log
            if ok:
                shutil.rmtree(d, ignore_errors=True)
            return ok, "rc=%d %s" % (rc, tail(log, 300))
        t("a listed integration without a module is an error naming it", "an integration that cannot be loaded fails the build with its name",
          "non-zero exit, message names site.integrations.nope", missing)

        def no_cost():
            # without `integrations:` nothing is built or written
            d, rc, log = blood_build("bi-blood-none", {"bloodstro.config.blood": BLOOD_CONFIG.replace('        integrations: ["site.integrations.demo"]\n', ""),
                                                      "src/pages/index.bstro": INDEX_BSTRO})
            ok = rc == 0 and not os.path.exists(os.path.join(d, ".bloodstro/integ")) and not os.path.exists(os.path.join(d, ".bloodstro/injected"))
            if ok:
                shutil.rmtree(d, ignore_errors=True)
            return ok, "rc=%d integ=%s" % (rc, os.path.exists(os.path.join(d, ".bloodstro/integ")))
        t("a project without integrations builds no runner", "no integrations: no hooks run",
          "build succeeds, no .bloodstro/integ and no .bloodstro/injected", no_cost)

        t("parallel cold config and integration runners", "Bloodstro project isolation",
          "each helper has its own compile database and garbage collection owner", concurrent_runners)

        def add_recipe():
            d = os.path.join(TMP, "bi-add")
            write_files(d, {"bloodstro.config.blood": BLOOD_CONFIG.replace('        integrations: ["site.integrations.demo"]\n', ""),
                            "src/pages/index.bstro": INDEX_BSTRO})
            r = subprocess.run([BIN, "add", "robots"], cwd=d, env=ENV, capture_output=True, text=True, timeout=120)
            r2 = subprocess.run([BIN, "add", "robots"], cwd=d, env=ENV, capture_output=True, text=True, timeout=120)
            cfgt = read(d, "bloodstro.config.blood") or ""
            b = subprocess.run([BIN, "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            body = read(d, "dist/robots.txt")
            ok = (r.returncode == 0 and r2.returncode == 0 and cfgt.count("site.integrations.robots") == 1 and b.returncode == 0
                  and body == "User-agent: *\nAllow: /\n")
            if ok:
                shutil.rmtree(d, ignore_errors=True)
            return ok, "add rc=%d/%d entries=%d build rc=%d robots=%r %s" % (r.returncode, r2.returncode, cfgt.count("site.integrations.robots"), b.returncode, body, tail(b.stderr, 200))
        t("add <integration> installs a recipe and lists it once", "`astro add <integration>` installs it and adds it to `integrations` in the config",
          "files in integrations/, one entry in the config (second run changes nothing), the next build serves /robots.txt", add_recipe)

        def mw_chain():
            """addMiddleware pre and post around the project's own middleware: Astro runs pre, project, post; each appends
            its name to the x-chain header on the way out (so the outermost runs last)."""
            astro_cfg = ("import node from '@astrojs/node';\nexport default { devToolbar: { enabled: false }, output: 'server', adapter: node({ mode: 'standalone' }), integrations: [{ name: 'chain', hooks: {\n"
                         "  'astro:config:setup': ({ addMiddleware }) => { addMiddleware({ entrypoint: new URL('./integrations/pre.js', import.meta.url), order: 'pre' }); addMiddleware({ entrypoint: new URL('./integrations/post.js', import.meta.url), order: 'post' }); } } }] };\n")
            mwjs = "export const onRequest = async (ctx, next) => { const r = await next(); r.headers.set('x-chain', (r.headers.get('x-chain') ? r.headers.get('x-chain') + ',' : '') + '%s'); return r; };\n"
            ad = os.path.join(TMP, "bi-astro-chain")
            write_files(ad, {"astro.config.mjs": astro_cfg, "package.json": '{"name":"twin","type":"module"}', "src/pages/index.astro": INDEX_ASTRO,
                             "integrations/pre.js": mwjs % "pre", "integrations/post.js": mwjs % "post", "src/middleware.js": mwjs % "project"})
            link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(ad, "node_modules"))
            ar = subprocess.run(["node_modules/.bin/astro", "build"], cwd=ad, env=ENV, capture_output=True, text=True, timeout=300)
            port = next_port()
            ap = subprocess.Popen(["node", "dist/server/entry.mjs"], cwd=ad, env=dict(ENV, PORT=str(port), HOST="127.0.0.1"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            try:
                ah = ""
                for _ in range(100):
                    r = subprocess.run(["curl", "-s", "-i", "--max-time", "3", "http://127.0.0.1:%d/" % port], capture_output=True, text=True)
                    if r.stdout.startswith("HTTP/1.1 200"):
                        ah = re.search(r"(?im)^x-chain: *(.*?)\r?$", r.stdout)
                        ah = ah.group(1) if ah else ""
                        break
                    time.sleep(0.2)
            finally:
                try:
                    os.killpg(ap.pid, signal.SIGTERM)
                except Exception:  # noqa
                    pass
            bmw = """namespace %s

pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {
    ctx.add_header("x-chain", "%s")
}
"""
            bcfg = BLOOD_CONFIG.replace("output: .Static", "output: .Server").replace("site.integrations.demo", "site.integrations.chain")
            bmod = """namespace site.integrations.chain

pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) {
    api.add_middleware("integrations/pre.blood", "pre")
    api.add_middleware("integrations/post.blood", "post")
}
"""
            bd = os.path.join(TMP, "bi-blood-chain")
            d, rc, log = blood_build("bi-blood-chain", {"bloodstro.config.blood": bcfg, "integrations/chain.blood": bmod, "src/pages/index.bstro": INDEX_BSTRO,
                                                        "integrations/pre.blood": bmw % ("site.integrations.pre", "pre"), "integrations/post.blood": bmw % ("site.integrations.post", "post"),
                                                        "src/middleware.blood": bmw % ("site.middleware", "project")})
            bh = ""
            if rc == 0:
                s2 = Site("bi-blood-chain", {}, output="server")
                s2.dir, s2.build_ok = d, True
                if s2.start():
                    try:
                        r = s2.get("/")
                        bh = ",".join(v.strip() for k, v in re.findall(r"(?im)^(x-chain): *(.*?)\r?$", r.raw_head))
                    finally:
                        s2.stop()
            ok = ar.returncode == 0 and rc == 0 and ah != "" and bh == ah
            if ok:
                shutil.rmtree(ad, ignore_errors=True)
                shutil.rmtree(d, ignore_errors=True)
            return ok, "astro x-chain=%r ours=%r (astro rc=%d %s | ours rc=%d %s)" % (ah, bh, ar.returncode, tail(ar.stderr, 150), rc, tail(log, 300))
        t("addMiddleware pre/post chain around the project middleware in Astro's order", "`addMiddleware({ order: 'pre' | 'post' })`: pre middleware run before src/middleware, post after",
          "the response passes the handlers in the same order on Astro and here (x-chain header lists the same names in the same order)", mw_chain)

        def before_hydration():
            """injectScript('before-hydration'): Astro puts it in the hydration bundle, so it runs on pages with islands,
            before they hydrate, and pages without islands do not get it."""
            isl = os.path.join(lib.REPO_ROOT, "bloodstro-demo", "src", "islands") + "/"
            mod = """namespace site.integrations.bh

pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) {
    api.inject_script(.BeforeHydration, "window.__bh = (window.__bh || 0) + 1")
}
"""
            files = {"bloodstro.config.blood": BLOOD_CONFIG.replace("site.integrations.demo", "site.integrations.bh"), "integrations/bh.blood": mod,
                     "src/pages/index.bstro": INDEX_BSTRO,
                     "src/pages/isl.bstro": '---\nimport Counter from "../islands/Counter.bstro"\n---\n<html><head><title>I</title></head><body><Counter client:load start={1} /></body></html>\n',
                     "src/islands/Counter.bstro": open(isl + "Counter.bstro").read(), "src/islands/Counter.island.blood": open(isl + "Counter.island.blood").read(),
                     "src/styles/demo.css": ""}
            d, rc, log = blood_build("bi-blood-bh", files)
            plain = read(d, "dist/index.html") or ""
            page = read(d, "dist/isl/index.html") or ""
            m = re.search(r'"__before":"(/_bs/bs-before\.[0-9a-f]+\.js)"', page)
            body = read(d, "dist" + m.group(1)) if m else None
            ok = (rc == 0 and "__bh" not in plain and "bs-before" not in plain and m is not None and body is not None and "window.__bh" in body
                  and "window.__bh" not in page)
            if ok:
                shutil.rmtree(d, ignore_errors=True)
            return ok, "rc=%d plain has it=%s island page manifest=%s module=%r %s" % (rc, "__bh" in plain, bool(m), (body or "")[:60], tail(log, 300))
        t("injectScript before-hydration reaches pages with islands only, through the loader", "Astro bundles before-hydration scripts with hydration: island pages only, before the islands hydrate",
          "no trace on the page without islands; the island page's manifest names /_bs/bs-before.<hash>.js holding the script", before_hydration)

        def dev_run(argv, cwd, port, ready_wait=240):
            """Starts a dev server, fetches `/`, stops it with SIGTERM; returns (log, headers of /)."""
            f = open(os.path.join(cwd, "dev-%d.log" % port), "w")
            p = subprocess.Popen(argv + ["--port", str(port)], cwd=cwd, env=ENV, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
            hdr = ""
            try:
                t_end = time.time() + ready_wait
                while time.time() < t_end and p.poll() is None:
                    r = subprocess.run(["curl", "-s", "-i", "--max-time", "5", "http://127.0.0.1:%d/" % port], capture_output=True, text=True)
                    if r.stdout.startswith("HTTP/1.1 200") or r.stdout.startswith("HTTP/1.0 200"):
                        hdr = r.stdout.split("\r\n\r\n")[0].lower()
                        break
                    if r.stdout.startswith("HTTP/1.1 500"):
                        break
                    time.sleep(0.5)
            finally:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                    p.wait(10)
                except Exception:  # noqa
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except Exception:
                        pass
            f.flush()
            return open(os.path.join(cwd, "dev-%d.log" % port), errors="replace").read(), hdr

        def dev_hooks():
            adir = os.path.join(TMP, "bi-astro-dev")
            write_files(adir, {"astro.config.mjs": ASTRO_DEV_CONFIG, "integrations/mw.js": ASTRO_MW, "src/pages/index.astro": INDEX_ASTRO,
                               "package.json": '{"name":"twin","type":"module"}'})
            link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(adir, "node_modules"))
            bdir = os.path.join(TMP, "bi-blood-dev")
            write_files(bdir, {"bloodstro.config.blood": BLOOD_DEV_CONFIG, "integrations/dev.blood": BLOOD_DEV, "integrations/mw.blood": BLOOD_MW,
                               "src/pages/index.bstro": INDEX_BSTRO})
            alog2, ah = dev_run([os.path.join(adir, "node_modules/.bin/astro"), "dev", "--ignore-lock", "--host", "127.0.0.1"], adir, next_port())
            blog2, bh = dev_run([BIN, "dev"], bdir, next_port())
            a, b = messages(alog2), messages(blog2)
            # Astro does not log `server done` when the dev process is killed by SIGTERM; ours runs it on a clean stop
            ok = a == b[:3] and b == ["setup", "server setup", "server start", "server done"] and "x-from-mw: 1" in ah and "x-from-mw: 1" in bh
            if ok:
                shutil.rmtree(adir, ignore_errors=True)
                shutil.rmtree(bdir, ignore_errors=True)
            return ok, "astro=%r hdr=%s | ours=%r hdr=%s log=%s" % (a, "x-from-mw: 1" in ah, b, "x-from-mw: 1" in bh, tail(blog2, 300))
        t("dev: server hooks run in order and an injected middleware answers", "astro:config:setup (addMiddleware pre), astro:server:setup, astro:server:start, astro:server:done",
          "log `setup`, `server setup`, `server start` as in Astro, then `server done` on stop; the injected middleware's header is on /", dev_hooks)

        def all_hooks(server):
            kind = "server" if server else "static"
            acfg = ORDER_ASTRO_SERVER if server else ORDER_ASTRO_STATIC
            bcfg = ORDER_BLOOD_CONFIG.replace("output: .Static", "output: .Server") if server else ORDER_BLOOD_CONFIG
            nm = "bi-hooks-" + kind
            _, arc3, alog3 = astro_build(nm + "-astro", {"astro.config.mjs": acfg, "src/pages/index.astro": INDEX_ASTRO,
                                                        "src/pages/b.astro": "---\n---\n" + ORDER_B_PAGE})
            _, brc3, blog3 = blood_build(nm + "-blood", {"bloodstro.config.blood": bcfg, "integrations/order.blood": ORDER_BLOOD,
                                                         "src/pages/index.bstro": INDEX_BSTRO, "src/pages/b.bstro": ORDER_B_PAGE})
            a, b = order_messages(alog3), order_messages(blog3)
            if server:  # Astro lists its internal routes (/_image, /_server-islands/[name]) in a server build; ours lists the project's routes
                a = [("routes=2" if x.startswith("routes=") else x) for x in a]
            want = ["config:setup", "route:setup /", "route:setup /b", "routes=2", "config:done", "build:start", "build:setup server"]
            ok = arc3 == 0 and brc3 == 0 and a == b and a[:7] == want
            if server:
                ok = ok and "build:ssr" in a and not any(x.startswith("build:generated") for x in a) and a[-1] == "build:done client"
            else:
                ok = ok and "build:ssr" not in a and a[-2:] == ["build:generated dist", "build:done dist"]
            if ok:
                for n in ("-astro", "-blood"):
                    shutil.rmtree(os.path.join(TMP, nm + n), ignore_errors=True)
            return ok, "astro rc=%d %r | ours rc=%d %r %s" % (arc3, a, brc3, b, tail(blog3, 300) if brc3 else "")
        t("static build: route:setup, build:setup, build:generated run in Astro's order with the same context", "astro:config:setup, astro:route:setup (each route), astro:routes:resolved, astro:config:done, astro:build:start, astro:build:setup (target server), astro:build:generated (dir), astro:build:done",
          "hook log lines equal to the Astro twin's for a two-page site", lambda: all_hooks(False))
        t("server build: build:ssr runs after build:setup; build:generated is skipped without prerendered pages", "astro:build:ssr runs for server output only (with @astrojs/node)",
          "hook log lines equal to the Astro twin's (@astrojs/node standalone), including build:ssr", lambda: all_hooks(True))

        if all(r["ok"] for r in RESULTS if r["area"] == AREA and r["name"] in names):
            for dd in (ad, bd):
                shutil.rmtree(dd, ignore_errors=True)
        lib._cleanup(self.site, AREA, names)


def suites():
    return [IntegrationSuite()]
