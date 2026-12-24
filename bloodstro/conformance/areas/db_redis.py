"""db: session driver "redis" (item 10; needs db/patches/gen-redis-session.py in gen and db/patches/rt-session-redis.py in rt).
A site that does not use the database at all keeps its sessions in Redis (a private Redis 8 on 4468, ~/.cache/bs-db/redis.sh):
the login cookie is replayed after the server restarts, the session is a key with an expiry, logout deletes it, a forged cookie
gets nothing, and an unreachable Redis does not take pages down. Astro reference: sessions with a persistent driver
(docs.astro.build/en/guides/sessions/, driver redis)."""
import os, subprocess
from lib import record
import _db
from db_session import EP, WHO, cookie_of

AREA = "db_redis"
DOC = "docs.astro.build/en/guides/sessions/ (driver redis: sessions survive restarts and are shared)"
RSH = os.path.join(_db.CACHE, "redis.sh")
URL = "redis://127.0.0.1:4468/0"

CONFIG = '''namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config {
        site: "https://fixture.test"
        output: .Server
        session: bloodstro.rt.SessionConfig { enabled: true, driver: "redis", secure_cookie: .Some(false) }
    }
}
'''

PAGE = '''---
export prerender = false
---
<html><body>ok</body></html>
'''


def cli(*a):
    r = subprocess.run([RSH, "cli", *a], capture_output=True, text=True, timeout=20)
    return r.stdout.strip()


class Suite:
    site = _db._Stub()

    def run(self):
        import lib
        from db_remote import RSite
        lib.BIN = _db.cli()
        files = {"bloodstro.config.blood": CONFIG, "src/pages/index.bstro": PAGE, "src/pages/api/login.blood": EP, "src/pages/api/whoami.blood": WHO}
        s = RSite("db-redis", files, output="server", mode="preview")
        s.extra = {"BLOODSTRO_REDIS_URL": URL}
        s.generate()
        if not s.build():
            record(AREA, "fixture builds (CLI with gen-redis-session.py + rt-session-redis.py)", DOC, "ok", False, s.build_log[-1500:])
            return
        subprocess.run([RSH, "start"], capture_output=True)
        try:
            cli("flushall")
            self.go(s)
        finally:
            s.stop()
            subprocess.run([RSH, "stop"], capture_output=True)

    def go(self, s):
        if not s.start():
            record(AREA, "server starts", DOC, "listening", False, open(os.path.join(s.dir, "server.log")).read()[-300:])
            return
        r = s.req("/api/login?user=ada", method="POST", data="")
        ck = cookie_of(r)
        r2 = s.get("/api/whoami", headers={"Cookie": ck} if ck else None)
        record(AREA, "login sets the session cookie; the next request reads the session", DOC, "user=ada",
               r.status == 200 and ck is not None and r2.text.strip() == "user=ada", "%s cookie=%r %r" % (r.status, ck, r2.text[:80]))
        keys = [k for k in cli("keys", "bloodstro:session:*").split("\n") if k]
        ttl = int(cli("ttl", keys[0]) or "-9") if keys else -9
        val = cli("get", keys[0]) if keys else ""
        record(AREA, "the session is one Redis key with an expiry (ttl 604800)", DOC, "1 key, ttl <= 604800, value has ada",
               len(keys) == 1 and 0 < ttl <= 604800 and "ada" in val, "%r ttl=%s %r" % (keys, ttl, val))
        s.stop()
        started = s.start()
        r3 = s.get("/api/whoami", headers={"Cookie": ck} if ck else None) if started else None
        record(AREA, "the session survives a server restart", DOC, "user=ada after restart",
               started and r3 is not None and r3.text.strip() == "user=ada", "started=%s %r" % (started, r3.text[:80] if r3 else None))
        forged = ck.split("=", 1)[0] + "=" + "0" * 32 + "." + "x" * 20 if ck else "bs-session=forged"
        r4 = s.get("/api/whoami", headers={"Cookie": forged})
        record(AREA, "a forged session cookie gets no session", DOC, "user=none", r4.text.strip() == "user=none", r4.text[:80])
        r5 = s.req("/api/login?out=1", method="POST", data="", headers={"Cookie": ck} if ck else None)
        r6 = s.get("/api/whoami", headers={"Cookie": ck} if ck else None)
        left = [k for k in cli("keys", "bloodstro:session:*").split("\n") if k]
        record(AREA, "logout deletes the key and the old cookie reads nothing", DOC, "user=none, 0 keys",
               r5.status == 200 and r6.text.strip() == "user=none" and not left, "%s %r keys=%r" % (r5.status, r6.text[:80], left))
        # Redis down: pages keep answering, sessions just do not stick (logged)
        s.stop()
        s.extra = {"BLOODSTRO_REDIS_URL": "redis://127.0.0.1:1/0"}
        started = s.start()
        try:
            r7 = s.get("/") if started else None
            r8 = s.req("/api/login?user=bob", method="POST", data="") if started else None
            log = open(os.path.join(s.dir, "server.log")).read()
            record(AREA, "with Redis unreachable pages still answer; the failed session write is logged", DOC, "200, 200, logged",
                   started and r7.status == 200 and r8.status == 200 and "cannot write to redis" in log, "%s %s %r" % (r7.status if r7 else None, r8.status if r8 else None, log[-160:]))
        finally:
            s.stop()


def suites():
    return [Suite()]
