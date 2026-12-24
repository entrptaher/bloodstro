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
    e.update(env or {})
    r = subprocess.run([BSDB, *args], capture_output=True, text=True, timeout=300, env=e, cwd=cwd, input=inp)
    return r.returncode, r.stdout, r.stderr
