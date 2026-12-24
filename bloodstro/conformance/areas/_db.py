"""Shared helpers for the db_* areas: a private workspace of bloodstro/db (~/.cache/bs-db/ws), the `bsdb` tool binary built
from it, and the real @astrojs/db 0.21.3 install (~/.cache/bs-db/astro-db) used as reference. Astro 7 removed the
integration, so the last published release is the only reference there is."""
import os, subprocess, shutil
from lib import ENV

HOME = os.path.expanduser("~")
CACHE = os.path.join(HOME, ".cache", "bs-db")
WS = os.path.join(CACHE, "ws")
STORE = os.path.join(CACHE, "store")
ASTRO_DB = os.path.join(CACHE, "astro-db")
BSDB = os.path.join(CACHE, "bsdb")
SRC = "/home/ubuntu/dev/bloodstro/db"
BSRUN = "/home/ubuntu/dev/_work/bin/bsrun"
HERE = os.path.dirname(os.path.abspath(__file__))


class _Stub:
    mode = "build"
    name = "db"


def sync():
    os.makedirs(WS, exist_ok=True)
    subprocess.run(["rsync", "-a", "--delete", SRC + "/", WS + "/db/"], check=True)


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
    e.update(BLOODSTRO_STORE=os.path.join(CACHE, "pstore"), BLOODSTRO_HOME=os.path.dirname(SRC))
    e.update(env or {})
    r = subprocess.run([BSRUN, BSDB, *args], capture_output=True, text=True, timeout=1500, env=e, cwd=cwd, input=inp)
    return r.returncode, r.stdout, r.stderr


def project(name, config=None, seed=None):
    """A fixture project dir under ~/.cache/bs-db/proj/<name> with db/config.blood (+ db/seed.blood); the sample from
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
