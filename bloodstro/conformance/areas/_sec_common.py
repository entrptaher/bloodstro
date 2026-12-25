"""Shared fixtures for the security_* conformance areas (not an area itself: leading underscore)."""
import http.server
import os
import struct
import threading
import zlib

SEC_PATCHED = os.environ.get("SEC_PATCHED", "") == "1"


def make_png(w, h):
    rows = b""
    for y in range(h):
        rows += b"\x00" + b"".join(bytes([(x * 7 + y * 3) % 256, (x * 3) % 256, (y * 5) % 256]) for x in range(w))

    def ch(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b""))


PNG_A = make_png(20, 10)
PNG_SECRET = make_png(9, 9)
PNG_EVIL = make_png(33, 33)
SVG_XSS = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><script>alert(1)</script></svg>'
SECRET_BODY = b"MOCK_METADATA_SECRET_BODY_8821"


class MockServer:
    """Local HTTP server recording every request path; serves PNGs, an SVG, and 302 redirects to private targets."""

    def __init__(self, port, redirect_target_port=None):
        self.port = port
        self.target_port = redirect_target_port or port
        self.hits = []
        self.lock = threading.Lock()
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, code, body, ctype="text/plain", extra=None):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                for k, v in (extra or []):
                    self.send_header(k, v)
                self.end_headers()
                try:
                    self.wfile.write(body)
                except BrokenPipeError:
                    pass

            def do_GET(self):
                with outer.lock:
                    outer.hits.append(self.path)
                p = self.path.split("?", 1)[0]
                if p in ("/img/a.png", "/a.png", "/img/pic.png"):
                    return self.reply(200, PNG_A, "image/png")
                if p == "/secret.png":
                    return self.reply(200, PNG_SECRET, "image/png")
                if p == "/evil/img/secret.png":
                    return self.reply(200, PNG_EVIL, "image/png")
                if p.endswith(".svg"):
                    return self.reply(200, SVG_XSS, "image/svg+xml")
                if p in ("/redir-priv", "/img/redir-priv"):
                    loc = "http://127.0.0.1:%d/secret.png" % outer.target_port
                    return self.reply(302, b"", extra=[("Location", loc)])
                if p in ("/redir-meta", "/img/redir-meta"):
                    return self.reply(302, b"", extra=[("Location", "http://169.254.169.254/latest/meta-data/iam/security-credentials/")])
                return self.reply(200, SECRET_BODY)

        class Srv(http.server.ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        self.srv = Srv(("127.0.0.1", port), H)
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def count(self, prefix=None):
        with self.lock:
            if prefix is None:
                return len(self.hits)
            return sum(1 for h in self.hits if h.startswith(prefix))

    def stop(self):
        try:
            self.srv.shutdown()
            self.srv.server_close()
        except Exception:
            pass
