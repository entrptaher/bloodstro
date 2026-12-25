"""rt: ZERO-GAPS #53 bounded sweep of expired file-session files on session_write (at most once per 10 min per host via
the shared .bs-sweep marker mtime; mtime+ttl expiry; only <hex id>.json regular files touched)."""
import os, time
from lib import *

EP = """namespace site.api.s

pub const prerender: bool = false

pub fn get(mut ctx: bloodstro.rt.Ctx) -> http.Response {
    let v = ctx.query_param("v") ?? "1"
    ctx.session.set("v", v)
    http.Response.text(200, "v=${ctx.session.get("v") ?? "-"}")
}
"""
FILES = {"src/pages/api/s.blood": EP}

SWEEP_REF = ("Astro unstorage fs-lite driver (unstorage/drivers/fs-lite.cjs: no sweep; astro/dist/core/session/runtime.js:311 "
             "checks value.expires lazily on read only). Bloodstro keeps files bounded: sweep at most once per 600s by mtime+ttl")


def cookie_of(r, name="bs-session"):
    for l in r.raw_head.split("\r\n"):
        if l.lower().startswith("set-cookie:") and l.split(":", 1)[1].strip().startswith(name + "="):
            return l.split(":", 1)[1].strip().split(";", 1)[0].split("=", 1)[1]
    return None


def suites():
    extra = ('        session: bloodstro.rt.SessionConfig { enabled: true, driver: "file", ttl_seconds: 3600 }')
    s = Site("rt-sec-session", FILES, output="server", config_extra=extra)
    su = Suite(s, "rt_sec_session", "rt/src/gate.blood sweep_session_dir, sweep_sessions_if_due")

    def expired_removed_live_kept_non_session_kept(s):
        r1 = s.req("/api/s?v=one")
        cookie = cookie_of(r1)
        if not cookie:
            return False, "first session write sent no cookie"
        d = os.path.join(s.dir, ".bloodstro", "sessions")
        now = time.time()
        old_id = "0123456789abcdef0123456789abcdef"
        short_id = "abc123"
        upper_id = "FEDCBA9876543210FEDCBA9876543210"
        nonhex_id = "zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz"
        expired = os.path.join(d, old_id + ".json")
        non_session = os.path.join(d, "notes.json")
        short_f = os.path.join(d, short_id + ".json")
        upper_f = os.path.join(d, upper_id + ".json")
        nonhex_f = os.path.join(d, nonhex_id + ".json")
        subdir = os.path.join(d, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.json")
        for p in [expired, non_session, short_f, upper_f, nonhex_f]:
            open(p, "w").write('{"exp":1,"keys":[],"vals":[]}')
            os.utime(p, (now - 7200, now - 7200))
        os.makedirs(subdir)
        os.utime(subdir, (now - 7200, now - 7200))
        marker = os.path.join(d, ".bs-sweep")
        if os.path.exists(marker):
            os.utime(marker, (now - 700, now - 700))

        r2 = s.req("/api/s?v=two", headers={"Cookie": "bs-session=" + cookie})
        after = sorted(os.listdir(d))
        expired_gone = not os.path.exists(expired)
        others_kept = all(os.path.exists(p) for p in [non_session, short_f, upper_f, nonhex_f, subdir])
        kept = s.req("/api/s?v=read", headers={"Cookie": "bs-session=" + cookie})
        return (r2.status == 200 and expired_gone and others_kept and "v=" in kept.text), (
            "r2=%d expired_gone=%s others_kept=%s dir=%r" % (r2.status, expired_gone, others_kept, after))

    su.t("session_write sweeps expired session files once due, keeps fresh sessions and non-session files",
         SWEEP_REF, "expired <32hex>.json removed; notes/short/upper/nonhex/dir kept; session cookie still works",
         expired_removed_live_kept_non_session_kept)

    def rate_limited(s):
        r1 = s.req("/api/s?v=again")
        cookie = cookie_of(r1)
        d = os.path.join(s.dir, ".bloodstro", "sessions")
        now = time.time()
        fresh_exp = os.path.join(d, "11112222333344445555666677778888.json")
        open(fresh_exp, "w").write('{"exp":1,"keys":[],"vals":[]}')
        os.utime(fresh_exp, (now - 7200, now - 7200))
        marker = os.path.join(d, ".bs-sweep")
        os.utime(marker, (now - 60, now - 60))
        s.req("/api/s?v=next", headers={"Cookie": "bs-session=" + cookie})
        kept_before_due = os.path.exists(fresh_exp)
        os.utime(marker, (now - 700, now - 700))
        s.req("/api/s?v=next2", headers={"Cookie": "bs-session=" + cookie})
        gone_after_due = not os.path.exists(fresh_exp)
        return (kept_before_due and gone_after_due), "kept at +60s: %s, gone after 700s: %s" % (kept_before_due, gone_after_due)
    su.t("session sweep is rate-limited by the shared marker to at most once per interval",
         SWEEP_REF, "file survives a write 60s after the last sweep, removed once 700s have passed", rate_limited)

    return [su]
