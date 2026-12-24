"""rt: route cache (Astro 7 `cache` + `routeRules`, memory provider), diffed against a live Astro 7.5.3 node server.
Each scenario sends the same request sequence to both servers and compares, per response: status, X-Astro-Cache,
whether the body is the one of the previous response (a cached copy) and the cache headers a client sees."""
import os, re, shutil, socket, subprocess, signal, time
from lib import *

DOC = "docs.astro.build/en/guides/route-caching/ + astro/dist/core/cache/memory-provider.js"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))

# page id -> (astro frontmatter, blood frontmatter, status)
PAGES = {
    "p": ("Astro.cache.set({ maxAge: 2, swr: 3, tags: ['p'] });", "ctx.cache_set(2, 3)\nctx.cache_tag(\"p\")"),
    "r/a": ("", ""),                                    # rule /r/[x]: maxAge 2, swr 0, tags r
    "r/b": ("Astro.cache.set({ maxAge: 30 });", "ctx.cache_set(30, 0)"),   # page overrides the rule's maxAge, keeps its tag
    "off": ("Astro.cache.set(false);", "ctx.cache_disable()"),             # rule /off matches, page disables
    "ck": ("Astro.cache.set({ maxAge: 60 }); Astro.cookies.set('a', '1');",
           "ctx.cache_set(60, 0)\nlet _ = ctx.set_cookie(\"a\", \"1\", bloodstro.rt.cookies.CookieOptions {})"),
    "vary": ("Astro.cache.set({ maxAge: 60 }); Astro.response.headers.set('Vary', 'Accept-Language');",
             "ctx.cache_set(60, 0)\nctx.add_header(\"Vary\", \"Accept-Language\")"),
    "vc": ("Astro.cache.set({ maxAge: 60 }); Astro.response.headers.set('Vary', 'Cookie');",
           "ctx.cache_set(60, 0)\nctx.add_header(\"Vary\", \"Cookie\")"),
    "nf": ("Astro.cache.set({ maxAge: 60 }); Astro.response.status = 404;", "ctx.cache_set(60, 0)\nctx.set_status(404)"),
    "q": ("Astro.cache.set({ maxAge: 60 });", "ctx.cache_set(60, 0)"),
    "t": ("Astro.cache.set({ tags: ['t'] });", "ctx.cache_tag(\"t\")"),     # tags only: never stored
    "none": ("", ""),
}
# Scenarios that cache a page with maxAge 2 / swr 3 get a page of their own (p1, p2, p3, pt, pp, all tagged with the id).
# A shared /p let the entry of one scenario age into the next one: on a loaded machine the two servers disagreed about
# whether it was still fresh, stale or gone (rt-agent, ZERO-GAPS #14), and Astro's background revalidation after a
# STALE answer lands after the response.
for _id in ("p1", "p2", "p3", "pt", "pp"):
    PAGES[_id] = (PAGES["p"][0].replace("tags: ['p']", "tags: ['%s']" % _id),
                  PAGES["p"][1].replace('cache_tag("p")', 'cache_tag("%s")' % _id))

ASTRO_RULES = "{ '/r/[x]': { maxAge: 2, tags: ['r'] }, '/off': { maxAge: 60 }, '/api/time': { maxAge: 2, swr: 3 }, '/api/t.json': { maxAge: 2, swr: 30 } }"
BLOOD_CACHE = ("        cache: bloodstro.rt.CacheConfig { enabled: true, rules: [bloodstro.rt.CacheRule { pattern: \"/r/[x]\", max_age: 2, tags: [\"r\"] }, "
               "bloodstro.rt.CacheRule { pattern: \"/off\", max_age: 60 }, bloodstro.rt.CacheRule { pattern: \"/api/time\", max_age: 2, swr: 3 }, bloodstro.rt.CacheRule { pattern: \"/api/t.json\", max_age: 2, swr: 30 }] }")


def astro_page(pid):
    return ("---\nexport const prerender = false;\n%s\nconst id = crypto.randomUUID();\n---\n<p id=\"id\">%s</p>\n"
            % (PAGES[pid][0], "{id}"))


def blood_page(pid):
    return ("---\nexport prerender = false\n%s\nlet id = \"r${ctx.request_id}\"\n---\n<p id=\"id\">{id}</p>\n"
            % PAGES[pid][1])


ASTRO_INV = ("export const prerender = false;\nexport const GET = async (ctx) => {\n"
             "  const t = ctx.url.searchParams.get('tag'); const p = ctx.url.searchParams.get('path');\n"
             "  if (t) await ctx.cache.invalidate({ tags: [t] }); if (p) await ctx.cache.invalidate({ path: p });\n"
             "  return new Response('ok'); };\n")
BLOOD_INV = ("namespace site.api.inv\n\npub const prerender: bool = false\n\n"
             "pub fn get(mut ctx: bloodstro.rt.Ctx) -> http.Response {\n"
             "    if ctx.query_param(\"tag\") is .Some(t) { ctx.cache_invalidate_tag(t) }\n"
             "    if ctx.query_param(\"path\") is .Some(p) { ctx.cache_invalidate_path(p) }\n"
             "    http.Response.text(200, \"ok\")\n}\n")

ASTRO_TIME = "export const prerender = false;\nexport const GET = () => new Response('<p id=\"id\">' + crypto.randomUUID() + '</p>');\n"
BLOOD_TIME = ("namespace site.api.time\n\npub const prerender: bool = false\n\n"
              "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n    http.Response.text(200, \"<p id=\\\"id\\\">r${ctx.request_id}</p>\")\n}\n")

# scenarios: name -> list of steps; a step is (path, headers) or ("sleep", seconds)
SCEN = [
    ("page maxAge: MISS then HIT with the same body", [("/p1", {}), ("/p1", {}), ("/p1", {})]),
    ("after maxAge, within swr: STALE copy", [("/p2", {}), ("sleep", 2.6), ("/p2", {})]),
    ("after maxAge + swr: rendered again", [("/p3", {}), ("sleep", 5.6), ("/p3", {})]),
    ("routeRules entry caches a page that sets nothing", [("/r/a", {}), ("/r/a", {})]),
    ("page cache.set overrides the rule maxAge, rule tags stay (tag invalidation drops it)",
     [("/r/b", {}), ("sleep", 2.6), ("/r/b", {}), ("/api/inv?tag=r", {}), ("/r/b", {})]),
    ("cache.set(false) wins over a matching rule", [("/off", {}), ("/off", {})]),
    ("Set-Cookie responses are not cached", [("/ck", {}), ("/ck", {})]),
    ("Vary: Accept-Language keys entries by the header", [("/vary", {"Accept-Language": "fr"}), ("/vary", {"Accept-Language": "de"}),
                                                          ("/vary", {"Accept-Language": "fr"}), ("/vary", {"Accept-Language": "de"})]),
    ("Vary: Cookie is never cached", [("/vc", {}), ("/vc", {})]),
    ("a 404 page with a body is cached like any status", [("/nf", {}), ("/nf", {})]),
    ("tracking params are ignored and the query is sorted", [("/q?b=1&a=2&utm_source=x", {}), ("/q?a=2&b=1&fbclid=9", {}), ("/q?a=3", {})]),
    ("tags without maxAge are not stored", [("/t", {}), ("/t", {})]),
    ("no options: no cache headers", [("/none", {}), ("/none", {})]),
    ("tag invalidation", [("/pt", {}), ("/api/inv?tag=pt", {}), ("/pt", {}), ("/pt", {})]),
    ("path invalidation is exact (path plus normalized query)", [("/q?a=9", {}), ("/api/inv?path=/q", {}), ("/q?a=9", {}),
                                                                 ("/api/inv?path=/q?a=9", {}), ("/q?a=9", {})]),
    ("endpoint under a rule: MISS, HIT, STALE after maxAge, then the refreshed copy",
     [("/api/time", {}), ("/api/time", {}), ("sleep", 2.6), ("/api/time", {}), ("/api/time", {})]),
    ("endpoint with an extension (/api/t.json), long swr: the HIT after STALE is the refreshed body",
     [("/api/t.json", {}), ("/api/t.json", {}), ("sleep", 2.6), ("/api/t.json", {}), ("/api/t.json", {}), ("/api/t.json", {})]),
    ("HIT responses are not stored again (one X-Astro-Cache header, age keeps counting)",
     [("/q?z=1", {}), ("/q?z=1", {}), ("/q?z=1", {}), ("/q?z=1", {})]),
    ("POST is never served from the cache", [("/pp", {}), ("POST /pp", {})]),
]


class AstroServer:
    def __init__(self, name):
        self.dir = os.path.join(TMP, "astro-" + name)
        self.port = ASTRO_PORT
        self.proc = None
        self.log = ""

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    req = Site.req

    def build(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(os.path.join(self.dir, "src", "pages", "api"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nimport { memoryCache } from 'astro/config';\n"
            "export default { site: 'https://fixture.test', output: 'server', adapter: node({ mode: 'standalone' }), "
            "devToolbar: { enabled: false }, cache: { provider: memoryCache() }, routeRules: %s };\n" % ASTRO_RULES)
        for pid in PAGES:
            p = os.path.join(self.dir, "src", "pages", pid + ".astro")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(astro_page(pid))
        open(os.path.join(self.dir, "src", "pages", "api", "inv.ts"), "w").write(ASTRO_INV)
        open(os.path.join(self.dir, "src", "pages", "api", "time.ts"), "w").write(ASTRO_TIME)
        open(os.path.join(self.dir, "src", "pages", "api", "t.json.ts"), "w").write(ASTRO_TIME)
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.dir, env=ENV, capture_output=True, text=True, timeout=600)
        self.log = r.stdout + r.stderr
        return r.returncode == 0

    def start(self):
        try:
            socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
            self.log = "port %d is already in use by %s (set another CONF_PORT_OFFSET)" % (self.port, port_owner(self.port))
            return False
        except OSError:
            pass
        self.proc = subprocess.Popen(["node", "dist/server/entry.mjs"], cwd=self.dir, env=dict(ENV, HOST="127.0.0.1", PORT=str(self.port)),
                                     stdout=open(os.path.join(self.dir, "server.log"), "w"), stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(200):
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
                self.proc.wait(5)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
            self.proc = None


def body_id(r):
    m = re.search(r'<p id=\\?"id\\?">([^<]*)</p>', r.text)
    return m.group(1) if m else None


def run_steps(server, steps):
    """One string per response: status, X-Astro-Cache, same-body-as-a-previous-response, client-visible cache headers."""
    out, seen = [], []
    for st in steps:
        if st[0] == "sleep":
            time.sleep(st[1])
            continue
        path, h = st
        method = "GET"
        if path.startswith("POST "):
            method, path = "POST", path[5:]
            h = dict(h, **{"Content-Type": "application/json"})
        r = server.req(path, method=method, headers=h, data="{}" if method == "POST" else None)
        if path.startswith("/api/inv"):
            continue
        bid = body_id(r)
        same = bid is not None and bid in seen
        if bid:
            seen.append(bid)
        extra = ",".join(k for k in ("cdn-cache-control", "cache-tag", "age") if r.h(k))
        # POST: only the cache header is compared (page POST handling is checked in rt_actions)
        status = "POST" if method == "POST" else str(r.status)
        # every X-Astro-Cache line (Resp.h keeps only the first)
        xs = [l.split(":", 1)[1].strip() for l in r.raw_head.split("\r\n") if l.lower().startswith("x-astro-cache:")]
        out.append("%s %s %s %s" % (status, ",".join(xs) or "-", "copy" if same else "fresh", extra or "-"))
    return out


class CacheSuite:
    def __init__(self):
        files = {"src/pages/%s.bstro" % p: blood_page(p) for p in PAGES}
        files["src/pages/api/inv.blood"] = BLOOD_INV
        files["src/pages/api/time.blood"] = BLOOD_TIME
        # the same shape as bloodstro-demo's /api/time.json (Response.json, needs Clock), under a before/after middleware
        files["src/pages/api/t.json.blood"] = ("namespace site.api.t\n\npub const prerender: bool = false\n\n"
            "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Clock } {\n"
            "    let ms = std.sys.Clock.wall().ns.to_u64() / 1_000_000\n"
            "    http.Response.json(200, \"<p id=\\\"id\\\">r${ctx.request_id}</p>$ms\")\n}\n")
        files["src/middleware.blood"] = ("namespace site.middleware\n\npub fn before(mut ctx: bloodstro.rt.Ctx) -> Option<http.Response> {\n    .None\n}\n\n"
            "pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {\n    ctx.add_header(\"X-Powered-By\", \"bloodstro\")\n}\n")
        # the server runs one worker per core; they share the cache through dist/.bs-cache.json (gate.blood cache_mutate)
        self.site = Site("rt-cache", files, output="server", config_extra=BLOOD_CACHE, build_args=())
        self.astro = AstroServer("rt-cache")

    def run(self):
        s, a = self.site, self.astro
        a_ok = a.build() and a.start()
        built = s.build()
        if built:
            s.mode = "preview"
        started = built and s.start()
        try:
            for name, steps in SCEN:
                if not (a_ok and started):
                    record("rt_cache", name, DOC, "same as Astro", False, "astro up=%s %s | blood %s" % (a_ok, tail(a.log, 200), tail(s.build_log, 300)))
                    continue
                # both servers run the sequence at the same time, so sleeps age both caches alike
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(2) as ex:
                    fa, fs = ex.submit(run_steps, a, steps), ex.submit(run_steps, s, steps)
                    theirs, ours = fa.result(), fs.result()
                record("rt_cache", name, DOC + " (live Astro server)", " | ".join(theirs), ours == theirs, " | ".join(ours),
                       "fixture %s vs %s" % (s.dir, a.dir), "rt/src/gate.blood (cache_*), rt/src/ctx.blood")
            if started:
                # dev: Astro uses a no-op cache
                record("rt_cache", "dev server never caches (NoopAstroCache in development)", DOC, "no X-Astro-Cache in dev",
                       *self.dev_check(s))
        finally:
            s.stop()
            a.stop()

    def dev_check(self, s):
        s.stop()
        p = subprocess.Popen([BIN, "dev", "--port", str(s.port)], cwd=s.dir, env=ENV, stdout=open(os.path.join(s.dir, "dev.log"), "w"),
                             stderr=subprocess.STDOUT, start_new_session=True)
        s.proc = p
        try:
            up = False
            for _ in range(1800):
                try:
                    socket.create_connection(("127.0.0.1", s.port), timeout=0.2).close()
                    up = True
                    break
                except OSError:
                    time.sleep(0.1)
            if not up:
                return False, "dev did not start"
            rs = []
            # dev answers before its first build finishes (about 10 s cold); wait up to 60 s for the page
            for _ in range(120):
                r = s.req("/p")
                if r.status == 200:
                    rs.append(r)
                    if len(rs) == 2:
                        break
                else:
                    time.sleep(0.5)
            got = [r.h("x-astro-cache") or "-" for r in rs]
            return len(rs) == 2 and got == ["-", "-"] and body_id(rs[0]) != body_id(rs[1]), "headers %r" % got
        finally:
            s.stop()


def suites():
    return [CacheSuite()]
