"""Helpers for areas that diff against real Astro 7.5.3 (compiler-agent): a scratch Astro project built from a file map,
optionally served by @astrojs/node. Not an area (leading underscore)."""
import os, shutil, signal, socket, subprocess, time
from lib import *


def astro_project(name, files, config):
    d = os.path.join(TMP, "astro-" + name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
    open(os.path.join(d, "astro.config.mjs"), "w").write(config)
    for rel, text in files.items():
        fp = os.path.join(d, rel)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        open(fp, "wb" if isinstance(text, bytes) else "w").write(text)
    return d


def astro_build(d):
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout + r.stderr


NODE_CFG = ("import node from '@astrojs/node';\nexport default { output: 'server', adapter: node({ mode: 'standalone' }), "
            "devToolbar: { enabled: false }%s };\n")


class AstroServer:
    """A built Astro project served by @astrojs/node on `port` (use lib.fixed_port)."""
    def __init__(self, name, files, port, config=None, extra=""):
        self.name, self.files, self.port = name, files, port
        self.config = config or (NODE_CFG % extra)
        self.dir = os.path.join(TMP, "astro-" + name)
        self.proc, self.log = None, ""

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.port

    req = Site.req

    def build(self):
        d = astro_project(self.name, self.files, self.config)
        rc, self.log = astro_build(d)
        return rc == 0

    def start(self):
        try:
            socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
            self.log = "port %d is already in use by %s" % (self.port, port_owner(self.port))
            return False
        except OSError:
            pass
        self.proc = subprocess.Popen(["node", "dist/server/entry.mjs"], cwd=self.dir, env=dict(ENV, HOST="127.0.0.1", PORT=str(self.port)),
                                     stdout=open(os.path.join(self.dir, "server.log"), "w"), stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(200):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        return False

    def stop(self):
        if self.proc:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except Exception:
                pass
            try:
                self.proc.wait(5)
            except Exception:
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:
                    pass
            self.proc = None
