"""rt: U8 config `security.actionBodySizeLimit` and `security.serverIslandBodySizeLimit` — 413 CONTENT_TOO_LARGE on
oversized action bodies, 413 on oversized server-island POST bodies, and bodies larger than Astro's 1 MiB default
accepted when the configured limits are raised; every case compared with a live Astro 7.5.3 node server."""
import atexit, json, os, shutil, signal, socket, subprocess, time
from lib import *

REF = ("astro/dist/core/config/schemas/base.d.ts (security.actionBodySizeLimit, security.serverIslandBodySizeLimit, "
       "default 1024*1024); astro/dist/actions/runtime/server.js parseRequestBody + readBodyWithLimit -> ActionError "
       "CONTENT_TOO_LARGE (413, client.js:21); astro/dist/core/server-islands/endpoint.js getRequestData -> 413 Response")

ISL = "---\nstruct Props { n: u64 }\nlet { n } = props\n---\n<b>{n}</b>\n"
PAGE = ("---\nimport Card from \"../components/Card.bstro\"\nexport prerender = false\n---\n"
        "<html><body><Card server:defer n={1}><p slot=\"fallback\">fb</p></Card></body></html>\n")
ACTIONS = """namespace site.actions

@derive(std.Json)
pub struct LikeIn {
    pub id: str
    pub n: u64
}

@derive(std.Json)
pub struct LikeOut {
    pub id: str
    pub likes: u64
}

pub fn server(mut ctx: bloodstro.rt.Ctx, name: str) -> bloodstro.rt.ActionResult {
    match name {
        "like" => bloodstro.rt.action<LikeIn, LikeOut>(mut ctx, .Json, { _c, i => .Ok(LikeOut { id: i.id.clone(), likes: i.n + 1 }) }),
        _ => bloodstro.rt.action_not_found(),
    }
}
"""
J = {"Content-Type": "application/json"}


def astro_config(action_limit, si_limit):
    return ("import node from '@astrojs/node';\nexport default { output: 'server', "
            "adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }, "
            "security: { actionBodySizeLimit: %d, serverIslandBodySizeLimit: %d } };\n" % (action_limit, si_limit))


ASTRO_ACTIONS_TS = """import { defineAction } from 'astro:actions';
import { z } from 'astro/zod';
export const server = {
  like: defineAction({
    input: z.object({ id: z.string(), n: z.number() }),
    handler: async ({ id, n }) => ({ id, likes: n + 1 }),
  }),
};
"""


class AstroLimits:
    def __init__(self, tag, action_limit, si_limit, port):
        self.tag = tag
        self.dir = os.path.join(TMP, "astro-rt-sec-limits-" + tag)
        self.port = port
        self.proc = None
        self.log = ""
        self.action_limit = action_limit
        self.si_limit = si_limit

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    req = Site.req

    def ensure(self):
        if self.proc is not None:
            return self.proc.poll() is None
        shutil.rmtree(self.dir, ignore_errors=True)
        for d in ["src/pages", "src/actions", "src/components"]:
            os.makedirs(os.path.join(self.dir, d), exist_ok=True)
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(astro_config(self.action_limit, self.si_limit))
        open(os.path.join(self.dir, "src/actions/index.ts"), "w").write(ASTRO_ACTIONS_TS)
        open(os.path.join(self.dir, "src/components/Card.astro"), "w").write("<b>{Astro.props.n}</b>\n")
        open(os.path.join(self.dir, "src/pages/isl.astro"), "w").write(
            "---\nimport Card from '../components/Card.astro';\nexport const prerender = false;\n---\n<Card server:defer n={1} />\n")
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.dir, env=ENV, capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            self.log = r.stdout + r.stderr
            return False
        try:
            check_port_free(self.port)
        except PortInUse as e:
            self.log = str(e)
            return False
        self.proc = subprocess.Popen(["node", "dist/server/entry.mjs"], cwd=self.dir, env=dict(ENV, HOST="127.0.0.1", PORT=str(self.port)),
                                     stdout=open(os.path.join(self.dir, "server.log"), "w"), stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(200):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        self.log = open(os.path.join(self.dir, "server.log")).read()
        return False

    def stop(self):
        if self.proc is not None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(5)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
            self.proc = None


ASTROS = {}


def get_astro(tag, al, sil):
    if tag not in ASTROS:
        port = fixed_port(__name__, 0 if tag == "small" else 1)
        ASTROS[tag] = AstroLimits(tag, al, sil, port)
        atexit.register(ASTROS[tag].stop)
    return ASTROS[tag]


def suite_for(tag, al, sil):
    extra = ("        action_body_size_limit: %d\n        server_island_body_size_limit: %d" % (al, sil))
    s = Site("rt-sec-limits-" + tag, {
        "src/components/Card.bstro": ISL,
        "src/pages/isl.bstro": PAGE,
        "src/actions.blood": ACTIONS,
    }, output="server", config_extra=extra)
    su = Suite(s, "rt_sec_limits", "rt/src/config.blood action_body_size_limit, server_island_body_size_limit; actions.blood; server_islands.blood")
    A = get_astro(tag, al, sil)
    pfx = "[%s limits] " % tag

    NO_EXPECT = ["-H", "Expect:"]

    def compare(label, method, path, data, want_status, body_fn=None):
        def check(s):
            if not A.ensure():
                return False, "Astro server failed: " + A.log[-400:]
            av = A.req(path, method=method, headers=J, data=data, args=NO_EXPECT)
            bv = s.req(path, method=method, headers=J, data=data, args=NO_EXPECT)
            ok = av.status == want_status and bv.status == want_status
            msg = "b=%d a=%d" % (bv.status, av.status)
            if body_fn is not None:
                b_ok, b_msg = body_fn(bv, av)
                ok = ok and b_ok
                msg += " " + b_msg
            return ok, msg
        su.t(pfx + label, REF, "status %d on both Bloodstro and live Astro" % want_status, check)

    under_id_len = 1_400_000 if tag == "big" else max(10, min(100, al // 4))
    body_under = json.dumps({"id": "a" * under_id_len, "n": 4})
    body_over = json.dumps({"id": "a" * (al + 100), "n": 4})

    def action_err(bv, av):
        try:
            j = json.loads(av.text)
            et = (j.get("error") or {}).get("code", "")
        except Exception:
            et = av.text[:80]
        has_msg = ("Request body exceeds %d bytes" % (al if al else 1048576)) in bv.text
        return "CONTENT_TOO_LARGE" in bv.text and has_msg, "b_err=%r a_err=%r" % (bv.text[:80], et)

    compare("action body under limit: 200", "POST", "/_actions/like", body_under, 200)
    compare("action body over limit: 413 CONTENT_TOO_LARGE with limit message" if tag == "small" else "action body over limit: 413",
            "POST", "/_actions/like", body_over, 413, action_err if tag == "small" else None)

    si_over = json.dumps({"p": "a" * (sil + 100)})
    compare("server island POST body over limit: 413", "POST", "/_server-islands/Card", si_over, 413)

    def si_small_bad(s):
        if not A.ensure():
            return False, "Astro server failed"
        av = A.req("/_server-islands/Card", method="POST", headers=J, data=json.dumps({"encryptedComponentExport": "bad"}), args=NO_EXPECT)
        bv = s.req("/_server-islands/Card", method="POST", headers=J, data='{"p":"bad"}', args=NO_EXPECT)
        return av.status == 400 and bv.status == 400, "b=%d a=%d" % (bv.status, av.status)
    su.t(pfx + "server island small bad POST body is still 400 (not 413)", REF, "400 on both for body under limit", si_small_bad)

    if tag == "big":
        def large_not_transport_rejected(s):
            r = s.get("/isl")
            return r.status == 200 and "<p" in r.text, "/isl status %d" % r.status
        su.t(pfx + "site with raised limits serves pages normally", REF, "200 on /isl", large_not_transport_rejected)
    return su


def suites():
    return [suite_for("small", 512, 256), suite_for("big", 2097152, 2097152)]
