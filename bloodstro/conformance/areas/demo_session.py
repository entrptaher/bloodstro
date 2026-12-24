"""Demo: `/session`, a visit counter in a server-side session (rt cf6f430). Server builds of the demo (file driver) and of the
Astro twin (@astrojs/node default session driver) are driven with curl: the count grows per request of one session, a
regenerated session keeps its data under a new id, a destroyed session starts over, the cookie holds only an id with the same
attributes (names differ: `bs-session` / `astro-session`), and an unknown or tampered id starts a fresh session."""
import re
from lib import *
import _demo
from demo_cookies import SsrDemo, SsrTwin, set_cookies, cookie_facts

DOC = "docs.astro.build/en/guides/sessions/"


def count(r):
    m = re.search(r'class="ck-n">(\d+)<', r.text)
    return m.group(1) if m else None


class Client:
    """One browser: keeps the session cookie between requests."""
    def __init__(self, get, name):
        self.get, self.name, self.jar = get, name, ""

    def visit(self, path):
        r = self.get(path, self.jar)
        for sc in set_cookies(r.raw_head):
            n, v, a = cookie_facts(sc)
            if n == self.name:
                self.jar = "" if (a.get("max-age") == "0" or "1970" in a.get("expires", "") or not v) else "%s=%s" % (n, v)
        return r


def suites():
    s = SsrDemo()
    tw = SsrTwin()
    su = Suite(s, "demo_session", "bloodstro-demo/src/pages/session.bstro, rt/src/gate.blood sessions, rt/src/ctx.blood Session")

    def clients(site):
        ours = Client(lambda p, c: site.req(p, headers={"Cookie": c} if c else None), "bs-session")
        theirs = Client(lambda p, c: tw.get(p, cookie=c or None), "astro-session")
        return ours, theirs

    def need(fn):
        def run(site):
            if not tw.start():
                return False, "Astro server twin did not start: " + tail(tw.t.log)
            return fn(site)
        return run

    def flow(site):
        seq = ["/session", "/session", "/session", "/session?regen=1", "/session", "/session?end=1", "/session", "/session"]
        res = {}
        for c in clients(site):
            ids, counts = [], []
            for p in seq:
                counts.append(count(c.visit(p)))
                ids.append(c.jar.split("=", 1)[1] if c.jar else "")
            res[c.name] = dict(counts=counts, id_changed_on_regen=ids[3] != ids[2] and ids[3] != "", id_kept=ids[4] == ids[3], after_end_new=ids[6] not in ("", ids[4]))
        a, b = res["bs-session"], res["astro-session"]
        return a == b and a["counts"] == ["1", "2", "3", "4", "5", "0", "1", "2"] and a["id_changed_on_regen"] and a["id_kept"] and a["after_end_new"], repr(res)
    su.t("count, regenerate (new id, data kept) and destroy behave the same", DOC + "#interacting-with-session-data",
         "1 2 3 4 5 0 1 2 on both; new id on regen and after end", need(flow))

    def attrs(site):
        out = {}
        for c in clients(site):
            r = c.visit("/session")
            f = [cookie_facts(x) for x in set_cookies(r.raw_head) if x.startswith(c.name + "=")]
            out[c.name] = sorted((k, v) for k, v in f[0][2].items() if k not in ("expires",)) if f else None
            out[c.name + " value"] = f[0][1] if f else None
        a, b = out["bs-session"], out["astro-session"]
        leak = any("visits" in (out[k] or "") or (out[k] or "") == "1" for k in ("bs-session value", "astro-session value"))
        return a == b and a is not None and not leak, repr(out)
    su.t("session cookie: same attributes, holds only an id", DOC + " (astro/dist/core/session: httpOnly, sameSite lax, path /, secure in production)",
         "equal attribute sets", need(attrs))

    def tamper(site):
        ours = site.req("/session", headers={"Cookie": "bs-session=forged.id"})
        theirs = tw.get("/session", cookie="astro-session=forged-id")
        return count(ours) == count(theirs) == "1", "ours=%s astro=%s" % (count(ours), count(theirs))
    su.t("an unknown or forged session id starts a fresh session", DOC, "1 on both", need(tamper))

    def text(site):
        a, b = site.req("/session"), tw.get("/session")
        ta, tb = _demo.main_text(a.text), _demo.main_text(b.text)
        return ta == tb and _demo.head_fields(a.text) == _demo.head_fields(b.text), "ours=%r | astro=%r" % (ta[:200], tb[:200])
    su.t("page text and head fields equal", "Astro twin page", "equal", need(text))

    orig = su.run
    def run():
        try:
            orig()
        finally:
            tw.stop()
    su.run = run
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
