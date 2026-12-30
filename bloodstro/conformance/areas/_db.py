"""Shared helpers for the db_* areas: a private workspace of bloodstro/db under the run directory, the `bsdb` tool binary built
from it, and the real @astrojs/db 0.21.3 install (~/.cache/bs-db/astro-db) used as reference. Astro 7 removed the
integration, so the last published release is the only reference there is."""
import os, subprocess
import lib
from lib import ENV

HOME = os.path.expanduser("~")
TOOLS = os.path.join(HOME, ".cache", "bs-db")
CACHE = lib.run_path("db")
os.makedirs(CACHE, exist_ok=True)
WS = os.path.join(CACHE, "ws")
# one private store root (BLOODSTRO_STORE layout); the db unit tests use its unit/ database
STORE_ROOT = os.path.join(CACHE, "store")
STORE = os.path.join(STORE_ROOT, "unit")
ASTRO_DB = os.path.abspath(os.environ.get("ASTRO_DB_DIR") or os.path.join(TOOLS, "astro-db"))
BSDB = os.path.join(CACHE, "bsdb")
SRC = os.path.join(lib.REPO_ROOT, "bloodstro", "db")
BSRUN = os.environ.get("BSRUN") or "/usr/bin/env"
HERE = os.path.dirname(os.path.abspath(__file__))


class _Stub:
    mode = "build"
    name = "db"


def sync():
    """Copies the db sources into the private workspace; its workspace.blood is the one scripts/build.sh writes."""
    os.makedirs(WS, exist_ok=True)
    subprocess.run(["rsync", "-a", "--delete", "--exclude", "out", "--exclude", "scripts", SRC + "/", WS + "/db/"], check=True)
    sh = open(os.path.join(SRC, "scripts", "build.sh")).read()
    ws = sh.split("<<'W'\n", 1)[1].split("\nW\n", 1)[0] + "\n"
    p = os.path.join(WS, "workspace.blood")
    if not os.path.exists(p) or open(p).read() != ws:
        open(p, "w").write(ws)
        if os.path.exists(os.path.join(WS, "package.lock")):
            os.remove(os.path.join(WS, "package.lock"))
        subprocess.run(["blood", "pkg", "lock"], cwd=WS, env=ENV, capture_output=True)


def build_tool():
    """Builds bsdb from the current sources; returns (ok, log)."""
    sync()
    r = subprocess.run([BSRUN, "blood", "--db", STORE, "build", "bsdb.main", "-o", BSDB], cwd=WS, env=ENV,
                       capture_output=True, text=True, timeout=1500)
    return r.returncode == 0, r.stdout + r.stderr


def blood_test(filt=None):
    sync()
    cmd = [BSRUN, "blood", "--db", STORE, "test"] + (["-k", filt] if filt else [])
    r = subprocess.run(cmd, cwd=WS, env=ENV, capture_output=True, text=True, timeout=1500)
    return r.returncode == 0, r.stdout + r.stderr


def astro_ref(script, *args):
    r = subprocess.run(["node", os.path.join(HERE, script), ASTRO_DB, *args], capture_output=True, text=True, timeout=300)
    return r.returncode == 0, r.stdout, r.stderr


def tool(*args, env=None, cwd=None, inp=None):
    e = dict(ENV)
    for k in ("BLOODSTRO_DB_REMOTE_URL", "DATABASE_URL", "BLOODSTRO_DB_APP_TOKEN"):
        e.pop(k, None)
    e.update(BLOODSTRO_STORE=STORE_ROOT, BLOODSTRO_HOME=os.path.dirname(SRC))
    e.update({k: v for k, v in (env or {}).items() if v != ""})
    r = subprocess.run([BSRUN, BSDB, *args], capture_output=True, text=True, timeout=1500, env=e, cwd=cwd, input=inp)
    return r.returncode, r.stdout, r.stderr


def project(name, config=None, seed=None):
    """A fixture project dir under the run directory with db/config.blood (+ db/seed.blood); the sample from
    runner/src by default."""
    d = os.path.join(CACHE, "proj", name)
    os.makedirs(os.path.join(d, "db"), exist_ok=True)
    open(os.path.join(d, "db", "config.blood"), "w").write(config if config is not None else open(os.path.join(SRC, "runner/src/config.blood")).read())
    seed_p = os.path.join(d, "db", "seed.blood")
    text = seed if seed is not None else open(os.path.join(SRC, "runner/src/seed.blood")).read()
    open(seed_p, "w").write(text)
    return d


def dump(path):
    """Everything observable in a SQLite file: the schema rows and every table's rows."""
    import sqlite3
    c = sqlite3.connect(path)
    out = []
    schema = c.execute("select type, name, tbl_name, sql from sqlite_master order by name").fetchall()
    for r in schema:
        out.append(("schema",) + tuple(r))
    for (t,) in c.execute("select name from sqlite_master where type='table' order by name").fetchall():
        for r in c.execute('select * from "%s" order by rowid' % t).fetchall():
            out.append((t,) + tuple(r))
    c.close()
    return out


# the bloodstro CLI the db fixtures build with: $BLOODSTRO_DB_CLI, else the
# conformance CLI
def cli():
    c = os.environ.get("BLOODSTRO_DB_CLI") or os.environ.get("BLOODSTRO") or os.path.join(HERE, "..", "out", "bloodstro")
    # the framework copy next to a private CLI (cli/out/bloodstro -> <fw>/db) gets the current db sources
    fw = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(c))))
    if os.path.isdir(os.path.join(fw, "db")) and os.path.abspath(fw) != os.path.dirname(SRC):
        subprocess.run(["rsync", "-a", "--delete", "--exclude", "out", SRC + "/", os.path.join(fw, "db") + "/"], check=True)
    return c


def site(name, files, output="static", prepare=True, **kw):
    """A lib.Site fixture whose build first runs `bsdb prepare` (the db hook of `bloodstro build`) when prepare=True; the
    hook belongs to the CLI."""
    import lib
    lib.BIN = cli()

    class DbSite(lib.Site):
        def build(self):
            self.generate()
            if prepare:
                rc, out, err = tool("prepare", "--root", self.dir)
                if rc != 0:
                    self.build_log = out + err
                    self.build_ok = False
                    return False
            return self._build_only()

        def _build_only(self):
            import time
            t0 = time.time()
            r = subprocess.run([lib.BIN, "build", *self.build_args], cwd=self.dir, env=dict(ENV, BLOODSTRO_STORE=os.environ.get("BLOODSTRO_STORE", STORE_ROOT)),
                               capture_output=True, text=True, timeout=1500)
            self.build_log = (r.stdout or "") + (r.stderr or "")
            self.build_ms = int((time.time() - t0) * 1000)
            self.build_ok = r.returncode == 0
            return self.build_ok

    return DbSite(name, files, output=output, **kw)
