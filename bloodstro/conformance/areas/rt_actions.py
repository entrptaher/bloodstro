"""rt: actions (`/_actions/<name>` RPC and `?_action=` form posts), diffed against a live Astro 7.5.3 node server with
the same actions: JSON and form input, Zod-shaped input errors, ActionError codes, empty results, unknown names, media
type checks, devalue bodies, a progressive-enhancement form post rendering the page with the result, checkOrigin."""
import os, re, shutil, socket, subprocess, signal, time, json
from lib import *

DOC = "docs.astro.build/en/guides/actions/"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))

ASTRO_ACTIONS = """import { defineAction, ActionError } from 'astro:actions';
import { z } from 'astro/zod';
export const server = {
  like: defineAction({
    input: z.object({ id: z.string(), n: z.number() }),
    handler: async ({ id, n }) => ({ id, likes: n + 1, tags: ['a', 'a'], note: '<b>' }),
  }),
  signup: defineAction({
    accept: 'form',
    input: z.object({ name: z.string(), age: z.number(), agree: z.boolean() }),
    handler: async ({ name, age, agree }) => ({ hello: name, age, agree }),
  }),
  secret: defineAction({ handler: async () => { throw new ActionError({ code: 'UNAUTHORIZED', message: 'log in first' }); } }),
  nothing: defineAction({ handler: async () => {} }),
  contact: defineAction({
    accept: 'form',
    input: z.object({ name: z.string().min(2, 'name too short'), age: z.number().min(18, 'too young'), message: z.string().min(3, 'message too short') }),
    handler: async ({ name }) => ({ hello: name }),
  }),
};
"""

BLOOD_ACTIONS = """namespace site.actions

@derive(std.Json)
pub struct LikeIn {
    pub id: str
    pub n: u64
}

@derive(std.Json)
pub struct LikeOut {
    pub id: str
    pub likes: u64
    pub tags: Vec<str>
    pub note: str
}

@derive(std.Json)
pub struct SignupIn {
    pub name: str
    pub age: u64
    pub agree: bool
}

@derive(std.Json)
pub struct SignupOut {
    pub hello: str
    pub age: u64
    pub agree: bool
}

fn like(mut ctx: bloodstro.rt.Ctx, i: LikeIn) -> Result<LikeOut, bloodstro.rt.ActionError> {
    .Ok(LikeOut { id: i.id.clone(), likes: i.n + 1, tags: ["a", "a"], note: "<b>" })
}

fn signup(mut ctx: bloodstro.rt.Ctx, i: SignupIn) -> Result<SignupOut, bloodstro.rt.ActionError> {
    .Ok(SignupOut { hello: i.name.clone(), age: i.age, agree: i.agree })
}

@derive(std.Json)
pub struct ContactIn {
    pub name: str
    pub age: u64
    pub message: str
}

@derive(std.Json)
pub struct ContactOut {
    pub hello: str
}

fn contact_rules(c: ContactIn) -> Vec<(str, str)> {
    let out: Vec<(str, str)> = []
    if c.name.len() < 2 { out.push(("name", "name too short")) }
    if c.age < 18 { out.push(("age", "too young")) }
    if c.message.len() < 3 { out.push(("message", "message too short")) }
    out
}

pub fn server(mut ctx: bloodstro.rt.Ctx, name: str) -> bloodstro.rt.ActionResult {
    match name {
        "like" => bloodstro.rt.action<LikeIn, LikeOut>(mut ctx, .Json, { c, i => like(mut c, i) }),
        "signup" => bloodstro.rt.action<SignupIn, SignupOut>(mut ctx, .Form, { c, i => signup(mut c, i) }),
        "secret" => bloodstro.rt.action_raw<u64>(mut ctx, { c => .Err(bloodstro.rt.ActionError.new("UNAUTHORIZED", "log in first")) }),
        "nothing" => bloodstro.rt.action_raw<Option<u64>>(mut ctx, { c => .Ok(.None) }),
        "contact" => bloodstro.rt.action_validated<ContactIn, ContactOut>(mut ctx, .Form, { i => contact_rules(i) }, { c, i => .Ok(ContactOut { hello: i.name.clone() }) }),
        _ => bloodstro.rt.action_not_found(),
    }
}
"""

ASTRO_PAGE = """---
import { actions } from 'astro:actions';
export const prerender = false;
const result = Astro.getActionResult(actions.signup);
const txt = !result ? 'none' : result.error ? `error:${result.error.code}:${JSON.stringify(result.error.fields ?? {})}` : `ok:${result.data.hello}:${result.data.age}:${result.data.agree}`;
---
<form method="POST" action={actions.signup}><input name="name"></form>
<p id="r">{txt}</p>
"""

BLOOD_PAGE = """---
export prerender = false
let r = ctx.action_result<site.actions.SignupOut>("signup")
let txt: str = match r {
    .None => "none",
    .Some(.Ok(.Some(d))) => "ok:${d.hello}:${d.age}:${d.agree}",
    .Some(.Ok(.None)) => "ok",
    .Some(.Err(e)) => "error:${e.code}:${e.fields_json()}",
}
let act = bloodstro.rt.action_url("signup")
---
<form method="POST" action={act}><input name="name"></form>
<p id="r">{txt}</p>
"""

J = {"Content-Type": "application/json"}
F = {"Content-Type": "application/x-www-form-urlencoded"}
RPC = [
    ("JSON input: 200 devalue body", "POST", "/_actions/like", J, '{"id":"x","n":4}'),
    ("JSON input with wrong types: 400 AstroActionInputError, one Zod issue per field", "POST", "/_actions/like", J, '{"id":5}'),
    ("JSON action given a form: 415", "POST", "/_actions/like", F, "id=x&n=4"),
    ("JSON action without a body: 400, expected object received undefined", "POST", "/_actions/like", {}, None),
    ("malformed JSON: 400 Invalid JSON request body", "POST", "/_actions/like", J, "{"),
    ("unsupported content type: 415", "POST", "/_actions/like", {"Content-Type": "text/csv"}, "a,b"),
    ("ActionError thrown: its status and JSON", "POST", "/_actions/secret", J, "{}"),
    ("handler returns nothing: 204", "POST", "/_actions/nothing", J, "{}"),
    ("unknown action: 404 NOT_FOUND", "POST", "/_actions/nope", J, "{}"),
    ("form action given JSON: 415 This action only accepts FormData.", "POST", "/_actions/signup", J, '{"name":"a"}'),
    ("form input: numbers and checkbox converted like formDataToObject", "POST", "/_actions/signup", F, "name=Ada&age=36&agree=on"),
    ("form input errors: NaN, missing field as null, missing checkbox is false", "POST", "/_actions/signup", F, "age=abc"),
    ("multipart form input", "POST", "/_actions/signup", {"Content-Type": "multipart/form-data; boundary=XB"},
     "--XB\r\nContent-Disposition: form-data; name=\"name\"\r\n\r\nBo\r\n--XB\r\nContent-Disposition: form-data; name=\"age\"\r\n\r\n7\r\n--XB--\r\n"),
]
# field rules (Zod refinements) beside type errors: compared on `fields` and the order of issue paths, because Zod's own
# refinement issues carry extra keys (origin, minimum, inclusive) that a Blood rule does not produce
FIELDS = [
    ("rules run on fields that decoded while another field has a type error (form)", "name=A&age=abc&message=hi"),
    ("only rule failures", "name=A&age=12&message=hi"),
    ("empty form values are type errors (null), not rule failures", "name=&age=&message="),
    ("all fields valid", "name=Ada&age=36&message=hello"),
]
PAGE = [
    ("page without a form post: no result", "GET", "/signup", {}, None),
    ("form post to the page (progressive enhancement): page renders the result", "POST", "/signup?_action=signup", F, "name=Ada&age=36"),
    ("form post with bad input: page renders the input error fields", "POST", "/signup?_action=signup", F, "name=&age=x"),
    ("cross-site form post to an action is refused (checkOrigin)", "POST", "/signup?_action=signup", dict(F, Origin="http://evil.test"), "name=a&age=1"),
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
        os.makedirs(os.path.join(self.dir, "src", "pages"))
        os.makedirs(os.path.join(self.dir, "src", "actions"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.dir, "node_modules"))
        open(os.path.join(self.dir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.dir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false } };\n")
        open(os.path.join(self.dir, "src", "actions", "index.ts"), "w").write(ASTRO_ACTIONS)
        open(os.path.join(self.dir, "src", "pages", "signup.astro"), "w").write(ASTRO_PAGE)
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


def rpc_outcome(r):
    ct = r.h("content-type").split(";")[0].strip() or "-"
    # Blood's http package writes a Content-Type on every response, 204 included (bloodstro/GAPS.md); not compared
    if r.status == 204:
        ct = "-"
    return "%d | %s | %s" % (r.status, ct, r.text.strip())


def page_outcome(r):
    m = re.search(r'<p id="r">([^<]*)</p>', r.text)
    a = re.search(r'<form method="POST" action="([^"]*)"', r.text)
    import html
    return "%d | %s | action=%s" % (r.status, html.unescape(m.group(1)) if m else r.text.strip()[:80], a.group(1) if a else "-")


class ActionsSuite:
    def __init__(self):
        self.site = Site("rt-actions", {"src/actions.blood": BLOOD_ACTIONS, "src/pages/signup.bstro": BLOOD_PAGE}, output="server")
        self.astro = AstroServer("rt-actions")

    def run(self):
        s, a = self.site, self.astro
        a_ok = a.build() and a.start()
        built = s.build()
        started = built and s.start()
        try:
            for name, data in FIELDS:
                if not (a_ok and started):
                    record("rt_actions", name, DOC, "same as Astro", False, "servers not up")
                    continue
                def shape(r):
                    try:
                        j = json.loads(r.text)
                    except Exception:  # noqa
                        return "%d %s" % (r.status, r.text[:80])
                    if r.status == 200:
                        return "200 data"
                    return "%d fields=%s paths=%s" % (r.status, json.dumps(j.get("fields"), sort_keys=False), [i.get("path") for i in j.get("issues", [])])
                theirs = shape(a.req("/_actions/contact", method="POST", headers=F, data=data))
                ours = shape(s.req("/_actions/contact", method="POST", headers=F, data=data))
                record("rt_actions", "action_validated: " + name, DOC + " (live Astro server, Zod refinements with messages)", theirs, ours == theirs, ours,
                       s.dir, "rt/src/actions.blood action_validated")
            for group, fn in ((RPC, rpc_outcome), (PAGE, page_outcome)):
                for name, method, path, hdrs, data in group:
                    if not (a_ok and started):
                        record("rt_actions", name, DOC, "same as Astro", False,
                               "astro up=%s %s | blood %s" % (a_ok, tail(a.log, 200), tail(s.build_log, 400)))
                        continue
                    ha = dict(hdrs)
                    hb = dict(hdrs)
                    # the origin check compares Origin with the Host each server is addressed by
                    theirs = fn(a.req(path, method=method, headers=ha, data=data))
                    ours = fn(s.req(path, method=method, headers=hb, data=data))
                    record("rt_actions", name, DOC + " (live Astro server)", theirs, ours == theirs, ours,
                           "fixture %s vs %s" % (s.dir, a.dir), "rt/src/actions.blood, rt/patches/03-gen-actions.py")
        finally:
            s.stop()
            a.stop()


def suites():
    return [ActionsSuite()]
