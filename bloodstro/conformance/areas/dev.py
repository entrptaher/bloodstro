"""`bloodstro dev`: live reload over SSE, rebuild latency, error recovery. Timings are measured, not assumed."""
import threading
from lib import *

SUSPECT = "cli/src/main.blood (dev loop), rt/src/server.blood (dev_events_response)"
LIMIT = float(os.environ.get("DEV_RELOAD_LIMIT", "10"))   # seconds from file write to content served
TIMES = {}


def page(txt):
    return "---\nexport prerender = false\n---\n<html><head><title>t</title></head><body><p id=\"v\">%s</p></body></html>\n" % txt


FILES = {
    "src/pages/index.bstro": page("V1"),
    "src/pages/other.bstro": page("OTHER"),
    "public/f.txt": "F1\n",
}


class SSE:
    """EventSource-like client: reconnects when the connection drops (the dev server restarts on rebuild)."""
    def __init__(self, port):
        self.port = port
        self.events = []     # (monotonic time, event name, data)
        self.head = b""
        self.connects = 0
        self.stop = False
        self.t = threading.Thread(target=self.loop, daemon=True)
        self.t.start()

    def loop(self):
        while not self.stop:
            try:
                sock = socket.create_connection(("127.0.0.1", self.port), timeout=2)
                sock.sendall(("GET /_bs/dev HTTP/1.1\r\nHost: localhost:%d\r\nAccept: text/event-stream\r\n\r\n" % self.port).encode())
            except OSError:
                time.sleep(0.1)
                continue
            self.connects += 1
            buf, head = b"", b""
            sock.settimeout(0.2)
            while not self.stop:
                try:
                    d = sock.recv(4096)
                    if not d:
                        break
                    buf += d
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not head and b"\r\n\r\n" in buf:
                    head, _, buf = buf.partition(b"\r\n\r\n")
                    if not self.head:
                        self.head = head
                while head and b"\n\n" in buf.replace(b"\r\n", b"\n"):
                    norm = buf.replace(b"\r\n", b"\n")
                    blk, _, buf = norm.partition(b"\n\n")
                    name, data = "message", ""
                    for ln in blk.decode("utf-8", "replace").split("\n"):
                        if ln.startswith("event:"):
                            name = ln[6:].strip()
                        elif ln.startswith("data:"):
                            data += ln[5:].strip()
                    self.events.append((time.monotonic(), name, data))
            try:
                sock.close()
            except OSError:
                pass
            time.sleep(0.1)

    def close(self):
        self.stop = True

    def wait_change(self, old_id, timeout):
        """First 'build' event whose id differs from old_id (what the injected script reloads on)."""
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            for ev in list(self.events):
                if ev[1] == "build" and ev[2] != old_id:
                    return ev
            time.sleep(0.02)
        return None


def poll(fn, timeout):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        try:
            v = fn()
            if v:
                return time.monotonic() - t0
        except Exception:
            pass
        time.sleep(0.05)
    return None


def write(s, rel, text):
    p = os.path.join(s.dir, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


def suites():
    s = Site("dev", FILES, mode="dev")
    su = Suite(s, "dev", SUSPECT)
    D = "docs.astro.build/en/reference/cli-reference/#astro-dev (dev server refreshes the page when sources change)"
    state = {}

    def live_script(s):
        r = s.get("/")
        return "EventSource" in r.text and "/_bs/dev" in r.text, r.text[:300]
    su.t("dev: page includes the live reload client", D, "EventSource('/_bs/dev') script", live_script)
    su.t("dev: page content is served", D, "V1", lambda s: ('id="v">V1<' in s.get("/").text, s.get("/").text[:200]))
    su.t("dev: dynamic pages are not cached", D, "no-store/no-cache or no validators that allow 304",
         lambda s: ((lambda r: ("no-cache" in r.h("cache-control") or "no-store" in r.h("cache-control") or "max-age=0" in r.h("cache-control") or (r.h("cache-control") == "" and not r.h("etag") and not r.h("last-modified")), "cache-control %r etag %r" % (r.h("cache-control"), r.h("etag"))))(s.get("/"))))

    def sse_head(s):
        c = SSE(s.port)
        state["a"] = c
        poll(lambda: c.head, 5)
        time.sleep(0.5)
        h = c.head.decode("latin-1").lower()
        return "200" in h.split("\r\n")[0] and "text/event-stream" in h, h[:200]
    su.t("dev: /_bs/dev answers 200 text/event-stream", "SSE: WHATWG HTML section 9.2 (text/event-stream)", "200 + event-stream", sse_head)
    su.t("dev: first event is 'build' with an id", "contract: dev pushes build id on connect", "event build + data",
         lambda s: ((lambda ev: (ev is not None and ev[1] == "build" and ev[2] != "", repr(state["a"].events[:2])))(state["a"].events[0] if state["a"].events else None)))
    su.t("dev: Cache-Control no-cache on the event stream", "SSE: WHATWG HTML section 9.2.4", "no-cache", lambda s: ("no-cache" in state["a"].head.decode("latin-1").lower() or "no-store" in state["a"].head.decode("latin-1").lower(), state["a"].head.decode("latin-1")))

    def edit_cycle(s):
        a = state["a"]
        b = SSE(s.port)
        state["b"] = b
        time.sleep(0.7)
        id0 = a.events[0][2] if a.events else None
        t0 = time.monotonic()
        write(s, "src/pages/index.bstro", page("V2"))
        ev = a.wait_change(id0, 40)
        ev_b = b.wait_change(id0, 5)
        if ev is None:
            return False, "no SSE event within 40 s of editing index.bstro"
        t_event = ev[0] - t0
        r = s.get("/")
        TIMES["edit_to_event_s"] = round(t_event, 2)
        state["evt"] = (ev, ev_b, id0)
        fresh = 'id="v">V2<' in r.text
        TIMES["edit_to_event_fresh"] = fresh
        t_content = poll(lambda: 'id="v">V2<' in s.get("/").text, 40)
        TIMES["edit_to_content_s"] = round((time.monotonic() - t0), 2) if t_content is not None else None
        return t_event <= LIMIT, "edit->SSE event %.2f s; page fetched at event time %s; edit->content %.2f s (limit %.0f s)" % (
            t_event, "fresh" if fresh else "STALE", (time.monotonic() - t0) if t_content is not None else -1, LIMIT)
    su.t("dev: edit a page -> SSE 'build' event within %.0f s" % LIMIT, D + "; contract: edit to served about 1 s", "event <= limit", edit_cycle)
    su.t("dev: the page is already rebuilt when the event arrives (no reload race)", "reload must show the new content", "V2 served at event time",
         lambda s: (TIMES.get("edit_to_event_fresh") is True, "fresh=%r timings=%r" % (TIMES.get("edit_to_event_fresh"), TIMES)))
    su.t("dev: build id in the event changes after an edit", "client reloads when id differs", "id != first id",
         lambda s: ((lambda ev, evb, id0: (ev[2] != id0 and ev[2] != "", "first %r new %r" % (id0, ev[2])))(*state["evt"]) if "evt" in state else (False, "no edit event")))
    su.t("dev: second SSE client gets the same event", "multiple tabs", "both clients notified",
         lambda s: ((lambda ev, evb, id0: (evb is not None and evb[2] == ev[2], "a=%r b=%r" % (ev[2], evb)))(*state["evt"]) if "evt" in state else (False, "no edit event")))
    su.t("dev: edit to content visible", D, "V2", lambda s: (TIMES.get("edit_to_content_s") is not None, "edit->content %r s" % TIMES.get("edit_to_content_s")))

    def idle_quiet(s):
        a = state["a"]
        n = len(a.events)
        time.sleep(4)
        return len(a.events) == n, "%d extra events while idle: %r" % (len(a.events) - n, a.events[n:])
    su.t("dev: no spurious events while nothing changes", D, "0 events in 4 s", idle_quiet)

    def edit_public(s):
        n = len(state["a"].events)
        t0 = time.monotonic()
        write(s, "public/f.txt", "F2\n")
        t = poll(lambda: s.get("/f.txt").text == "F2\n", 30)
        return t is not None and (time.monotonic() - t0) <= LIMIT, "public edit visible after %s s" % (None if t is None else round(time.monotonic() - t0, 2))
    su.t("dev: edit a public/ file -> served within limit", D, "F2", edit_public)

    def add_page(s):
        t0 = time.monotonic()
        write(s, "src/pages/added.bstro", page("ADDED"))
        t = poll(lambda: 'id="v">ADDED<' in s.get("/added").text, 60)
        return t is not None and (time.monotonic() - t0) <= LIMIT * 2, "new page served after %s s" % (None if t is None else round(time.monotonic() - t0, 2))
    su.t("dev: add a page -> routed and served", D, "ADDED within 2x limit", add_page)

    def del_page(s):
        t0 = time.monotonic()
        os.remove(os.path.join(s.dir, "src/pages/added.bstro"))
        t = poll(lambda: s.get("/added").status == 404, 60)
        return t is not None, "deleted page 404 after %s s" % (None if t is None else round(time.monotonic() - t0, 2))
    su.t("dev: delete a page -> 404", D, "404", del_page)

    def broken(s):
        write(s, "src/pages/index.bstro", "---\nexport prerender = false\nlet x: u64 = \"not a number\"\n---\n<p id=\"v\">{x}</p>\n")
        time.sleep(1)
        def shows_error():
            r = s.get("/")
            body = re.sub(r"<script>.*?</script>", "", r.text, flags=re.S)
            return r.status >= 500 or "error" in body.lower() or "not a number" in body or "mismatch" in body.lower()
        t = poll(shows_error, 30)
        r = s.get("/")
        state["err"] = (r.status, r.text[:300])
        return t is not None and s.alive(), "after a compile error the browser still gets: status %d body %r (poll result %r)" % (r.status, re.sub(r"<script>.*?</script>", "", r.text, flags=re.S)[:200], t)
    su.t("dev: compile error is reported in the response, server stays up", D + " (error overlay)", "error shown, server alive", broken)
    su.t("dev: the error response names the file", D, "index.bstro in the error text", lambda s: ("index" in state.get("err", (0, ""))[1], repr(state.get("err"))))

    def recover(s):
        n = len(state["a"].events)
        t0 = time.monotonic()
        write(s, "src/pages/index.bstro", page("V3"))
        t = poll(lambda: 'id="v">V3<' in s.get("/").text, 60)
        return t is not None, "recovered after %s s" % (None if t is None else round(time.monotonic() - t0, 2))
    su.t("dev: fixing the error recovers without restarting dev", D, "V3 served", recover)

    def burst(s):
        t0 = time.monotonic()
        for i in range(5):
            write(s, "src/pages/index.bstro", page("B%d" % i))
            time.sleep(0.05)
        t = poll(lambda: 'id="v">B4<' in s.get("/").text, 60)
        return t is not None, "burst of 5 saves converged to the last one after %s s" % (None if t is None else round(time.monotonic() - t0, 2))
    su.t("dev: burst of 5 quick saves converges to the last content", D, "B4", burst)

    def finish(s):
        for k in ("a", "b"):
            if k in state:
                state[k].close()
        return True, "timings: %r" % TIMES
    su.t("dev: measured timings recorded", "contract: report real timings", "numbers present", finish)
    return [su]
