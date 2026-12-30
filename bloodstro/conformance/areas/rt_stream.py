"""rt: streamed on-demand pages, measured against a live Astro 7.5.3 @astrojs/node server. A page whose body holds a
component that waits 500 ms: Astro sends the response head and the document before that component right away and the
rest when the wait ends. Measured on a raw socket: time to the first body chunk, time to the last, and whether the
first chunk already holds the <head> and not the slow part (Bloodstro's first chunk ends at </head>, after a 10 ms
grace window in which a quick page is answered whole). The layout case (the slow component inside a layout's slot):
Astro renders slots lazily, so the layout's <head> leaves first; Bloodstro defers such slot bodies until the layout
returned (Slots.start_lazy). A streamed CSV endpoint sends a heading, an intermediate row and a final row
at roughly 0 ms, 250 ms and 500 ms. The raw socket records each partial body and its arrival time."""
import os, re, socket, time
from lib import *
import rt_headers
from rt_headers import AstroServer as _HeadersAstro

DOC = "Astro streams on-demand pages (@astrojs/runtime/dist/internal/server/render/page.js renderPage, streaming.js renderStreaming)"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))
WAIT_MS = 500

ASTRO = {
    "src/pages/data.csv.ts": """export const prerender = false;
export function GET() {
  const enc = new TextEncoder();
  const body = new ReadableStream({
    async start(controller) {
      controller.enqueue(enc.encode("sku,price\\n"));
      await new Promise(resolve => setTimeout(resolve, %d));
      controller.enqueue(enc.encode("pen,3\\n"));
      await new Promise(resolve => setTimeout(resolve, %d));
      controller.enqueue(enc.encode("mug,14\\n"));
      controller.close();
    }
  });
  return new Response(body, {status: 202, headers: {"Content-Type":"text/csv", "X-Source":"stock"}});
}
""" % (WAIT_MS // 2, WAIT_MS // 2),
    "src/components/Slow.astro": "---\nif (!Astro.url.searchParams.has('quick')) await new Promise((r) => setTimeout(r, %d));\n---\n<p id=\"slow\">slow</p>\n" % WAIT_MS,
    "src/layouts/L.astro": "<html><head><title>layout</title></head><body><slot /></body></html>\n",
    "src/pages/slow.astro": "---\nexport const prerender = false;\nimport Slow from '../components/Slow.astro';\n---\n"
                            "<html><head><title>streamed</title></head><body><h1>before</h1><Slow /><p>after</p></body></html>\n",
    "src/pages/inlayout.astro": "---\nexport const prerender = false;\nimport Slow from '../components/Slow.astro';\nimport L from '../layouts/L.astro';\n---\n"
                                "<L><h1>before</h1><Slow /></L>\n",
    "src/pages/fast.astro": "---\nexport const prerender = false;\n---\n<html><head><title>fast</title></head><body><p>fast</p></body></html>\n",
}
SLOW_BLOOD = '---\nif ctx.query_param("quick") is .None {\nlet f = std.sync.WaitFlag.new()\nlet _ = f.wait_timeout(%du64 * 1_000_000u64)\nf.close()\n}\n---\n<p id="slow">slow</p>\n' % WAIT_MS
BLOOD = {
    "src/pages/data.csv.blood": """namespace site.api.csv
pub const prerender: bool = false
pub fn get(mut ctx: bloodstro.rt.Ctx) -> http.Response needs { bloodstro.rt.Stream } {
    ctx.set_status(202)
    ctx.add_header("X-Source", "stock")
    let stream = ctx.stream_text("text/csv", "sku,price\\n")
    let f = std.sync.WaitFlag.new()
    let _ = f.wait_timeout(%du64 * 1_000_000u64)
    let _ = stream.write("pen,3\\n")
    let _ = f.wait_timeout(%du64 * 1_000_000u64)
    f.close()
    stream.finish("mug,14\\n")
}
""" % (WAIT_MS // 2, WAIT_MS // 2),
    "src/components/Slow.bstro": SLOW_BLOOD,
    "src/layouts/L.bstro": "<html><head><title>layout</title></head><body><slot /></body></html>\n",
    "src/pages/slow.bstro": "---\nimport Slow from \"../components/Slow.bstro\"\nexport prerender = false\n---\n"
                            "<html><head><title>streamed</title></head><body><h1>before</h1><Slow /><p>after</p></body></html>\n",
    "src/pages/inlayout.bstro": "---\nimport Slow from \"../components/Slow.bstro\"\nimport L from \"../layouts/L.bstro\"\nexport prerender = false\n---\n"
                                "<L><h1>before</h1><Slow /></L>\n",
    "src/pages/fast.bstro": "---\nexport prerender = false\n---\n<html><head><title>fast</title></head><body><p>fast</p></body></html>\n",
}


class AstroServer(_HeadersAstro):
    def __init__(self):
        super().__init__()
        self.dir = os.path.join(TMP, "astro-rt-stream")
        self.port = ASTRO_PORT

    def build(self):
        # rt_headers' build writes its module's ASTRO files: lend it this area's
        saved = rt_headers.ASTRO
        rt_headers.ASTRO = ASTRO
        try:
            return super().build()
        finally:
            rt_headers.ASTRO = saved


def timed_get(port, path, arrivals=None):
    """GET over a raw socket: (ms to the first body byte, ms to the end, first body chunk, whole body, head)."""
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    t0 = time.monotonic()
    s.sendall(("GET %s HTTP/1.1\r\nHost: localhost:%d\r\nConnection: close\r\n\r\n" % (path, port)).encode())
    raw, first_ms, first_chunk, head_end = b"", None, b"", -1
    while True:
        d = s.recv(65536)
        if not d:
            break
        raw += d
        if head_end < 0 and b"\r\n\r\n" in raw:
            head_end = raw.index(b"\r\n\r\n") + 4
        if head_end >= 0 and arrivals is not None and len(raw) > head_end:
            data = raw[head_end:]
            if b"chunked" in raw[:head_end].lower():
                data = dechunk(data, partial=True)
            arrivals.append(((time.monotonic() - t0) * 1000, data))
        if head_end >= 0 and first_ms is None and len(raw) > head_end:
            first_ms = (time.monotonic() - t0) * 1000
            first_chunk = raw[head_end:]
    total_ms = (time.monotonic() - t0) * 1000
    s.close()
    head = raw[:head_end].decode("latin-1") if head_end >= 0 else ""
    body = raw[head_end:] if head_end >= 0 else b""
    if "chunked" in head.lower():
        body, first_chunk = dechunk(body), dechunk(first_chunk, partial=True)
    return first_ms or total_ms, total_ms, first_chunk.decode("utf-8", "replace"), body.decode("utf-8", "replace"), head


def dechunk(b, partial=False):
    out, i = b"", 0
    while i < len(b):
        j = b.find(b"\r\n", i)
        if j < 0:
            break
        n = int(b[i:j].split(b";")[0] or b"0", 16)
        if n == 0:
            break
        out += b[j + 2:j + 2 + n]
        i = j + 2 + n + 2
    return out


def shape(first_ms, total_ms, first):
    """What a streamed slow page looks like: head and the part before the slow component early, the rest after the wait."""
    early = first_ms < WAIT_MS * 0.4
    has_head = "<title>" in first
    before_slow = 'id="slow"' not in first
    return "early first chunk=%s, first chunk has <head>=%s, slow part later=%s, whole response waits=%s" % (
        early, has_head, before_slow, total_ms >= WAIT_MS * 0.9)


class StreamSuite:
    def __init__(self):
        # A memory session driver keeps the fixture on one worker, so warming a
        # route and requesting it again exercises the same runtime state.
        self.site = Site("rt-stream", BLOOD, output="server",
                         config_extra="        session: bloodstro.rt.SessionConfig { enabled: true }")
        self.astro = AstroServer()

    def run(self):
        s, a = self.site, self.astro
        a_ok = a.build() and a.start()
        started = s.build() and s.start()
        area = "rt_stream"
        try:
            if not (a_ok and started):
                record(area, "servers up", DOC, "both up", False, "astro up=%s %s | blood %s" % (a_ok, tail(a.log, 300), tail(s.build_log, 600)))
                return
            for path, what in [("/slow", "page with its own <head>, slow component in the body"),
                               ("/inlayout", "slow component inside a layout's slot")]:
                # Warm the same route with a quick response. Historical render
                # times must never suppress streaming on the slow request.
                for server in (a, s):
                    for _ in range(3):
                        _, quick_ms, _, _, _ = timed_get(server.port, path + "?quick=1")
                        if quick_ms >= WAIT_MS * .4:
                            raise AssertionError("quick request took %.0fms on port %d" % (quick_ms, server.port))
                af, at, afirst, abody, _ = timed_get(a.port, path)
                bf, bt, bfirst, bbody, bhead = timed_get(s.port, path)
                theirs, ours = shape(af, at, afirst), shape(bf, bt, bfirst)
                record(area, "%s: %s streams like Astro" % (path, what), DOC + " (live server)", theirs, ours == theirs == shape(0, WAIT_MS, "<title>"),
                       "%s (first chunk %.0f ms vs Astro %.0f ms; end %.0f ms vs %.0f ms)" % (ours, bf, af, bt, at),
                       "fixture %s vs %s" % (s.dir, a.dir), "rt/src/stream.blood stream_flush, serve_streaming; gen patch 08")
                record(area, "%s: streamed body equals Astro's" % path, DOC, canon(abody), canon(bbody) == canon(abody), canon(bbody),
                       "fixture %s" % s.dir, "rt/src/stream.blood StreamEx.pull")
            a_chunks, b_chunks = [], []
            af, at, afirst, abody, ahead = timed_get(a.port, "/data.csv", a_chunks)
            bf, bt, bfirst, bbody, bhead = timed_get(s.port, "/data.csv", b_chunks)

            def endpoint(first_ms, total_ms, first, head):
                return (first_ms < WAIT_MS * .4, total_ms >= WAIT_MS * .9, first,
                        head.split()[1], "content-type: text/csv" in head.lower(),
                        "x-source: stock" in head.lower(), "transfer-encoding: chunked" in head.lower())

            expected = endpoint(af, at, afirst, ahead)
            actual = endpoint(bf, bt, bfirst, bhead)
            record(area, "/data.csv: endpoint prefix before slow work, status, headers and chunking",
                   "Astro endpoint returning a ReadableStream (live server)", str(expected),
                   actual == expected == (True, True, "sku,price\n", "202", True, True, True),
                   "%r (first %.0f ms, last %.0f ms)" % (actual, bf, bt), "fixture %s" % s.dir, "Ctx.stream_text")
            def middle_time(chunks):
                return next((ms for ms, data in chunks if data == b"sku,price\npen,3\n"), None)

            am, bm = middle_time(a_chunks), middle_time(b_chunks)
            record(area, "/data.csv: intermediate write arrives before the handler returns",
                   "Astro endpoint returning a ReadableStream (live server)", str(am),
                   all(ms is not None and WAIT_MS * .4 <= ms < WAIT_MS * .85 for ms in (am, bm)),
                   str(bm), "fixture %s" % s.dir, "TextStream.write")
            record(area, "/data.csv: complete streamed text matches Astro", DOC, repr(abody),
                   abody == bbody == "sku,price\npen,3\nmug,14\n", repr(bbody), "fixture %s" % s.dir, "TextStream.finish")
            # a page without a wait: one whole document either way
            af, at, _, abody, _ = timed_get(a.port, "/fast")
            bf, bt, _, bbody, _ = timed_get(s.port, "/fast")
            record(area, "/fast: page without a wait is whole and quick", DOC, canon(abody), canon(bbody) == canon(abody) and bt < 200,
                   "%s (%.0f ms)" % (canon(bbody), bt), "fixture %s" % s.dir, "rt/src/stream.blood")
        finally:
            s.stop()
            a.stop()


def suites():
    return [StreamSuite()]
