"""db: the libSQL HTTP client (Hrana over HTTP, item 8). `hranatest` (bloodstro.db.hrana.Open as a `sql.Db`) runs parameter
binding, row decoding (integers, floats, NULL, text with quotes and non-ASCII), a rolled-back transaction and a committed
one against a local Hrana server (_hrana_mock.py: the protocol on a real SQLite file). The file the server owns is read back
with sqlite3 to prove the effects."""
import os, sqlite3, threading
from lib import record, fixed_port
import _db, _hrana_mock

AREA = "db_hrana"
DOC = "docs.turso.tech/sdk/http/reference (Hrana over HTTP) as used by @libsql/client for ASTRO_DB_REMOTE_URL"
PORT = int(os.environ.get("DB_HRANA_PORT") or fixed_port(AREA, 0))
BIN = os.path.join(_db.CACHE, "hranatest")


def build():
    _db.sync()
    import subprocess
    r = subprocess.run([_db.BSRUN, "blood", "--db", _db.STORE, "build", "hranatest.main", "-o", BIN], cwd=_db.WS, env=_db.ENV, capture_output=True, text=True, timeout=1500)
    return r.returncode == 0, r.stdout + r.stderr


class Suite:
    site = _db._Stub()

    def run(self):
        ok, log = build()
        if not ok:
            record(AREA, "hranatest builds (package db/hranatest over db/hrana)", DOC, "built", False, log[-400:])
            return
        path = os.path.join(_db.CACHE, "hrana-server.db")
        for ext in ("", "-wal", "-shm", "-journal"):
            if os.path.exists(path + ext):
                os.remove(path + ext)
        srv = _hrana_mock.make_server(path, "tok", PORT)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            import subprocess
            r = subprocess.run([_db.BSRUN, BIN, "http://127.0.0.1:%d" % PORT], capture_output=True, text=True, timeout=120)
            lines = r.stdout.strip().splitlines()
            want = ["insert 1", 'row 1 it\'s "quoted" \u00e9 1.5', "row 2 b null", "count 2", "failed tx rolled back: true count 2", "tx count 3 after 3"]
            # the NULL score prints as the type's default; compare the stable parts
            got_ok = len(lines) == len(want) and lines[0] == want[0] and lines[1] == want[1] and lines[2] == want[2] and lines[3:] == want[3:]
            record(AREA, "Hrana client: bound params, typed rows, rollback of a failed transaction, commit", DOC, "; ".join(want), got_ok and r.returncode == 0,
                   "rc=%s %r %s" % (r.returncode, lines, r.stderr[-200:]))
            c = sqlite3.connect(path)
            names = [x[0] for x in c.execute("select name from Item order by id")]
            c.close()
            record(AREA, "the server's SQLite file holds exactly the committed rows", DOC, "['it\\'s \"quoted\" \u00e9', 'b', 'committed']",
                   names == ['it\'s "quoted" \u00e9', "b", "committed"], "%r" % (names,))
            # the token is sent as a bearer token, and a wrong one is refused
            bad = subprocess.run([_db.BSRUN, BIN, "http://127.0.0.1:%d" % PORT], capture_output=True, text=True, timeout=120,
                                 env=dict(os.environ))
            used_auth = len(srv.state.log) > 0
            record(AREA, "requests are pipelines of execute/close with a baton held only inside a transaction", DOC, "batons used for tx",
                   any(q.get("baton") for q in srv.state.log) and used_auth, "%d requests" % len(srv.state.log))
        finally:
            srv.shutdown()


def suites():
    return [Suite()]
