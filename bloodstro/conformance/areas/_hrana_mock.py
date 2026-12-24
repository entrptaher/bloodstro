"""A libSQL-compatible HTTP server for tests: the Hrana-over-HTTP `POST /v2/pipeline` protocol (execute, sequence, close,
batons that keep a stream open across requests) on top of a real SQLite file (sqlite3). sqld itself is not installable
here, so the protocol is implemented from the Hrana spec; the Bloodstro client is the thing under test."""
import json, sqlite3, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def arg_value(a):
    t = a.get("type")
    if t == "null":
        return None
    if t == "integer":
        return int(a["value"])
    if t == "float":
        return float(a["value"])
    if t == "text":
        return a["value"]
    raise ValueError("unsupported arg type " + str(t))


def cell(v):
    if v is None:
        return {"type": "null"}
    if isinstance(v, int):
        return {"type": "integer", "value": str(v)}
    if isinstance(v, float):
        return {"type": "float", "value": v}
    return {"type": "text", "value": str(v)}


class State:
    def __init__(self, path, token):
        self.path, self.token = path, token
        self.streams = {}
        self.lock = threading.Lock()
        self.log = []

    def conn(self):
        c = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
        return c


def make_server(path, token, port):
    st = State(path, token)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.path != "/v2/pipeline":
                self.send_response(404); self.end_headers(); return
            if st.token and self.headers.get("Authorization") != "Bearer " + st.token:
                self.send_response(401); self.end_headers(); return
            req = json.loads(body)
            st.log.append(req)
            baton = req.get("baton")
            with st.lock:
                conn = st.streams.pop(baton) if baton else st.conn()
            results, closed = [], False
            for r in req["requests"]:
                t = r["type"]
                try:
                    if t == "execute":
                        s = r["stmt"]
                        cur = conn.execute(s["sql"], [arg_value(a) for a in s.get("args", [])])
                        cols = [{"name": d[0]} for d in (cur.description or [])]
                        rows = [[cell(v) for v in row] for row in cur.fetchall()] if cur.description else []
                        results.append({"type": "ok", "response": {"type": "execute", "result": {
                            "cols": cols, "rows": rows, "affected_row_count": max(cur.rowcount, 0) if not cur.description else 0,
                            "last_insert_rowid": str(cur.lastrowid) if cur.lastrowid else None}}})
                    elif t == "sequence":
                        conn.executescript(r["sql"])
                        results.append({"type": "ok", "response": {"type": "sequence"}})
                    elif t == "close":
                        closed = True
                        results.append({"type": "ok", "response": {"type": "close"}})
                    else:
                        results.append({"type": "error", "error": {"message": "unsupported request " + t}})
                except sqlite3.Error as e:
                    results.append({"type": "error", "error": {"message": str(e), "code": "SQLITE_ERROR"}})
            new_baton = None
            if closed or not conn.in_transaction:
                if closed or True:
                    pass
            if closed:
                conn.close()
            elif conn.in_transaction:
                new_baton = uuid.uuid4().hex
                with st.lock:
                    st.streams[new_baton] = conn
            else:
                conn.close()
            out = json.dumps({"baton": new_baton, "base_url": None, "results": results}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    srv.state = st
    return srv
