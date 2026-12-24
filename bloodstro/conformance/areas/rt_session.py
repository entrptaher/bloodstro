"""rt: ctx.session (memory and file drivers, signed cookie id), against Astro's session API."""
import glob, os, re
from lib import *

DOC = "docs.astro.build/en/guides/sessions/"

EP = """namespace site.api.s

pub const prerender: bool = false

pub fn get(mut ctx: bloodstro.rt.Ctx) -> http.Response {
    let op = ctx.query_param("op") ?? "get"
    let k = ctx.query_param("k") ?? "k"
    let v = ctx.query_param("v") ?? "1"
    if op == "set" { ctx.session.set(k, v) }
    if op == "del" { ctx.session.delete(k) }
    if op == "regen" { ctx.session.regenerate() }
    if op == "destroy" { ctx.session.destroy() }
    http.Response.text(200, "v=${ctx.session.get(k) ?? "-"} keys=${std.text.join(ctx.session.keys(), ",")}")
}
"""

FILES = {"src/pages/api/s.blood": EP}


def set_cookies(r):
    out = []
    for l in r.raw_head.split("\r\n"):
        if l.lower().startswith("set-cookie:"):
            out.append(l.split(":", 1)[1].strip())
    return out


def cookie_of(r, name="bs-session"):
    for c in set_cookies(r):
        if c.startswith(name + "="):
            return c.split(";", 1)[0].split("=", 1)[1], c
    return None, None


def suite_for(driver):
    extra = "        session: bloodstro.rt.SessionConfig { enabled: true%s }" % (', driver: "file"' if driver == "file" else "")
    s = Site("rt-session-" + driver, FILES, output="server", config_extra=extra)
    su = Suite(s, "rt_session", "rt/src/gate.blood (State.load_session/save_session), rt/src/ctx.blood (Session)")
    tag = "[%s] " % driver

    def call(s, op, k="k", v="1", cookie=None):
        h = {"Cookie": "bs-session=%s" % cookie} if cookie else None
        return s.req("/api/s?op=%s&k=%s&v=%s" % (op, k, v), headers=h)

    def first_set(s):
        r = call(s, "set", v="hello")
        val, raw = cookie_of(r)
        ok = (r.status == 200 and r.text == "v=hello keys=k" and val is not None and "." in val
              and "HttpOnly" in raw and "SameSite=Lax" in raw and "Path=/" in raw and "; Secure" in raw
              and "Max-Age" not in raw and "Expires" not in raw)
        return ok, "status %d body %r set-cookie %r" % (r.status, r.text, raw)
    su.t(tag + "session.set creates the session and sends an HttpOnly SameSite=Lax Path=/ Secure browser-session cookie with a signed id",
         "astro/dist/core/session/runtime.js: {sameSite: lax, secure: production, path: /, httpOnly: true}, no maxAge",
         "bs-session=<id>.<tag>; Path=/; HttpOnly; Secure; SameSite=Lax (no Max-Age)", first_set)

    def persists(s):
        val, _ = cookie_of(call(s, "set", k="name", v="ada"))
        r = call(s, "get", k="name", cookie=val)
        return r.text == "v=ada keys=name", r.text
    su.t(tag + "the value is read back by the next request that sends the cookie", DOC, "v=ada", persists)

    def anonymous(s):
        r = call(s, "get")
        return r.text == "v=- keys=" and not set_cookies(r), "body %r cookies %r" % (r.text, set_cookies(r))
    su.t(tag + "a read without a cookie sees nothing and sets no cookie", DOC, "v=-, no Set-Cookie", anonymous)

    def tampered(s):
        val, _ = cookie_of(call(s, "set", v="secret"))
        idp, sig = val.rsplit(".", 1)
        bad_sig = idp + "." + ("0" if sig[0] != "0" else "1") + sig[1:]
        other_id = ("a" if idp[0] != "a" else "b") + idp[1:]
        res = []
        for bad in (bad_sig, other_id + "." + sig, idp, "x" + val, ""):
            res.append(call(s, "get", cookie=bad).text)
        return all(t == "v=- keys=" for t in res), "bodies %r" % res
    su.t(tag + "a tampered, unsigned or foreign cookie id gets an empty session", "docs: the cookie only holds the session id; ids cannot be guessed",
         "v=- for 5 bad cookies", tampered)

    def forged_unknown(s):
        # a validly shaped id that was never issued has no data even when sent without a signature
        r = call(s, "get", cookie="0123456789abcdef0123456789abcdef.00")
        return r.text == "v=- keys=", r.text
    su.t(tag + "an id that was never issued has no data", DOC, "v=-", forged_unknown)

    def update_and_delete(s):
        val, _ = cookie_of(call(s, "set", k="a", v="1"))
        call(s, "set", k="b", v="2", cookie=val)
        keys = call(s, "get", k="a", cookie=val).text
        call(s, "del", k="a", cookie=val)
        after = call(s, "get", k="a", cookie=val).text
        b = call(s, "get", k="b", cookie=val).text
        return keys == "v=1 keys=a,b" and after == "v=- keys=b" and b == "v=2 keys=b", "%r %r %r" % (keys, after, b)
    su.t(tag + "several keys share a session, delete removes one key", DOC, "keys a,b then b", update_and_delete)

    def regenerate(s):
        val, _ = cookie_of(call(s, "set", k="u", v="x"))
        r = call(s, "regen", k="u", cookie=val)
        new, raw = cookie_of(r)
        old_sees = call(s, "get", k="u", cookie=val).text
        new_sees = call(s, "get", k="u", cookie=new).text if new else "no cookie"
        ok = new is not None and new != val and old_sees == "v=- keys=" and new_sees == "v=x keys=u"
        return ok, "new %r old sees %r new sees %r" % (new, old_sees, new_sees)
    su.t(tag + "session.regenerate moves the data to a new id and drops the old one", DOC, "new cookie, old id empty, data kept", regenerate)

    def destroy(s):
        val, _ = cookie_of(call(s, "set", k="u", v="x"))
        r = call(s, "destroy", k="u", cookie=val)
        _, raw = cookie_of(r)
        after = call(s, "get", k="u", cookie=val).text
        ok = raw is not None and "Max-Age=0" in raw and after == "v=- keys="
        return ok, "set-cookie %r after %r" % (raw, after)
    su.t(tag + "session.destroy expires the cookie and removes the data", DOC, "Max-Age=0 cookie, data gone", destroy)

    if driver == "file":
        def all_workers(s):
            # the fixture starts with no .bs-key, so the workers create it at the same moment; every worker must
            # end with the same key or a cookie issued by one is refused by another
            bad = []
            for i in range(12):
                val, _ = cookie_of(call(s, "set", k="w", v=str(i)))
                for _ in range(4):
                    t = call(s, "get", k="w", cookie=val).text
                    if t != "v=%d keys=w" % i:
                        bad.append(t)
            return not bad, "mismatches %r" % bad[:5]
        su.t(tag + "a cookie from one worker process is valid in every worker (one site key on first start)", DOC,
             "48 reads see their own value", all_workers)

        def on_disk(s):
            val, _ = cookie_of(call(s, "set", k="u", v="disk"))
            sid = val.split(".")[0]
            files = glob.glob(os.path.join(s.dir, ".bloodstro", "sessions", "*.json"))
            names = [os.path.basename(f) for f in files]
            content = open(os.path.join(s.dir, ".bloodstro", "sessions", sid + ".json")).read() if sid + ".json" in names else ""
            return sid + ".json" in names and "disk" in content, "files %r content %r" % (names, content[:100])
        su.t(tag + "the file driver keeps one JSON file per session id", DOC + "#drivers", "<id>.json holds the value", on_disk)
    return su


def suites():
    return [suite_for("memory"), suite_for("file")]
