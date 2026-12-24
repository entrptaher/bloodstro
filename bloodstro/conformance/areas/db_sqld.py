"""db: the libSQL remote against a real libSQL server (item 8): sqld 0.24.32 (tursodatabase/libsql release, sha256-checked,
unpacked under ~/.cache/bs-db/sqld; port 4466) with Ed25519 JWT auth. Our Hrana client runs its steps; then the two
implementations share one database: `bloodstro db push/execute` writes, `astro db shell --remote` (@astrojs/db 0.21.3 over
@libsql/client) reads it, `astro db execute --remote` writes and `bloodstro db shell --remote` reads that."""
import json, os, shutil, subprocess, time, socket
from lib import record
import _db, _db_astro, _db_scenario as S, db_hrana

AREA = "db_sqld"
DOC = "docs.astro.build/en/guides/astro-db/#connect-a-libsql-database-for-production (ASTRO_DB_REMOTE_URL, ASTRO_DB_APP_TOKEN)"
DIR = os.path.join(_db.CACHE, "sqld")
PORT = int(os.environ.get("DB_SQLD_PORT", "4466"))
URL = "http://127.0.0.1:%d" % PORT
EXEC_BLOOD = '''namespace db.exec

pub fn run() needs { sql.Db } fails { sql.Error } {
    let _ = bloodstro.db.insert("Comment").set("author", "blood").set("body", "written by bloodstro").exec()?
}
'''
EXEC_TS = '''import { db, Comment } from 'astro:db';
export default async function () {
  await db.insert(Comment).values({ author: 'astro', body: 'written by astro' });
}
'''


def wait_port(port, t=20):
    for _ in range(t * 10):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            return True
        except OSError:
            time.sleep(0.1)
    return False


class Suite:
    site = _db._Stub()

    def run(self):
        sqld = os.path.join(DIR, "sqld")
        if not os.path.exists(sqld) or not os.path.exists(os.path.join(DIR, "pub.pem")):
            record(AREA, "sqld is installed (see docstring)", DOC, "present", False, DIR)
            return
        ok, log = db_hrana.build()
        okt, logt = _db.build_tool()
        if not (ok and okt):
            record(AREA, "tools build", DOC, "ok", False, (log + logt)[-400:])
            return
        data = os.path.join(DIR, "data")
        shutil.rmtree(data, ignore_errors=True)
        token = open(os.path.join(DIR, "token.txt")).read().strip()
        proc = subprocess.Popen([sqld, "--db-path", data, "--http-listen-addr", "127.0.0.1:%d" % PORT, "--auth-jwt-key-file", os.path.join(DIR, "pub.pem")],
                                stdout=open(os.path.join(DIR, "sqld.log"), "w"), stderr=subprocess.STDOUT, start_new_session=True)
        try:
            if not wait_port(PORT):
                record(AREA, "sqld starts", DOC, "listening", False, open(os.path.join(DIR, "sqld.log")).read()[-300:])
                return
            self.go(token)
        finally:
            proc.terminate()
            try:
                proc.wait(10)
            except Exception:
                proc.kill()

    def go(self, token):
        r = subprocess.run([_db.BSRUN, db_hrana.BIN, URL], capture_output=True, text=True, timeout=120, env=dict(_db.ENV, BLOODSTRO_DB_APP_TOKEN=token))
        lines = r.stdout.strip().splitlines()
        want = ["insert 1", 'row 1 it\'s "quoted" \u00e9 1.5', "row 2 b null", "count 2", "failed tx rolled back: true count 2", "tx count 3 after 3"]
        record(AREA, "Hrana client against real sqld: bound params, typed rows, rollback, commit", DOC, "; ".join(want), r.returncode == 0 and lines == want,
               "rc=%s %r %s" % (r.returncode, lines, r.stderr[-200:]))
        rb = subprocess.run([_db.BSRUN, db_hrana.BIN, URL], capture_output=True, text=True, timeout=120, env=dict(_db.ENV, BLOODSTRO_DB_APP_TOKEN="wrong"))
        record(AREA, "a wrong JWT is refused by sqld and the client fails", DOC, "exit 1", rb.returncode == 1, "rc=%s %s" % (rb.returncode, rb.stdout[-100:]))
        # interop with @astrojs/db on the same database
        proj = _db.project("sqld", config=S.CONFIG_BLOOD, seed=S.SEED_BLOOD)
        open(os.path.join(proj, "db", "exec.blood"), "w").write(EXEC_BLOOD)
        env = {"BLOODSTRO_DB_REMOTE_URL": URL, "BLOODSTRO_DB_APP_TOKEN": token}
        rc1, o1, e1 = _db.tool("push", "--root", proj, env=env)
        rc2, o2, e2 = _db.tool("execute", "db/exec.blood", "--remote", "--root", proj, env=env)
        aok, alog = _db_astro.build("q", seed=S.SEED_TS, page="---\n---\n<html><body>x</body></html>\n")
        open(os.path.join(_db_astro.PROJ, "db", "exec.ts"), "w").write(EXEC_TS)
        aenv = dict(os.environ, ASTRO_DB_REMOTE_URL=URL, ASTRO_DB_APP_TOKEN=token)
        a = subprocess.run(["node", "node_modules/.bin/astro", "db", "shell", "--remote", "--query", "select author, body from Comment order by _id"],
                           cwd=_db_astro.PROJ, capture_output=True, text=True, timeout=300, env=aenv)
        record(AREA, "astro db shell --remote reads the row that bloodstro db execute --remote wrote (same sqld)", DOC, "author blood",
               rc1 == 0 and rc2 == 0 and a.returncode == 0 and "written by bloodstro" in a.stdout,
               "push=%s exec=%s astro rc=%s %s %s" % (rc1, rc2, a.returncode, a.stdout[-200:], (e1 + e2 + a.stderr)[-200:]))
        x = subprocess.run(["node", "node_modules/.bin/astro", "db", "execute", "db/exec.ts", "--remote"], cwd=_db_astro.PROJ, capture_output=True, text=True, timeout=300, env=aenv)
        rc3, o3, e3 = _db.tool("shell", "--remote", "--query", "select author, body from Comment order by _id", "--root", proj, env=env)
        record(AREA, "bloodstro db shell --remote reads the row that astro db execute --remote wrote", DOC, "both rows",
               x.returncode == 0 and rc3 == 0 and "blood\twritten by bloodstro" in o3 and "astro\twritten by astro" in o3,
               "astro exec rc=%s %s | ours rc=%s %r %s" % (x.returncode, (x.stdout + x.stderr)[-200:], rc3, o3, e3[-200:]))
        rc4, o4, e4 = _db.tool("push", "--root", proj, env=env)
        record(AREA, "a second push over HTTP finds the pushed snapshot: up to date", DOC, "up to date", rc4 == 0 and "up to date" in o4, "rc=%s %s" % (rc4, (o4 + e4)[-200:]))


def suites():
    return [Suite()]
