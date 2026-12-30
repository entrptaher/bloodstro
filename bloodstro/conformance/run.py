#!/usr/bin/env python3
"""Runs all conformance areas in parallel (fixtures build concurrently). A full run writes RESULTS.md and FAILURES.md here;
an ONLY=<areas> run writes them to out/ (partial runs must not overwrite the top-level files). Browser checks are SKIPs
(counted separately) unless BS_VISUAL=1 and Playwright Chromium are there (lib.browser_ready).

Hermetic: everything a run writes (fixtures, CLI workspace, compile store, locks, logs, TMPDIR) lives in
~/.cache/bs-conformance-runs/$CONF_RUN_ID (default <pid>-<timestamp>), removed when the run has no failure; ports come from a
per-area block shifted by $CONF_PORT_OFFSET and are checked up front (owner pid named). See lib.py."""
import importlib, os, sys, time, collections, subprocess, shutil
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "areas"))
import lib

HERE = lib.HERE
# CONF_FW=<git rev>: run that revision's suite from the snapshot (lib.py), results to this checkout's out/.
if lib.FW_MODE != "worktree" and not HERE.startswith(lib.RUN_DIR + os.sep):
    os.environ["CONF_OUT"] = os.environ.get("CONF_OUT") or os.path.join(HERE, "out")
    snap = os.path.join(lib.FW_DIR, "conformance", "run.py")
    sys.stdout.flush()
    os.execv(sys.executable, [sys.executable, snap] + sys.argv[1:])
only = [x for x in os.environ.get("ONLY", "").split(",") if x]
jobs = int(os.environ.get("JOBS", "1"))
# Only a full run owns (and wipes) the default work directory.
if not only:
    shutil.rmtree(lib.TMP, ignore_errors=True)
os.makedirs(lib.TMP, exist_ok=True)
areas = sorted(f[:-3] for f in os.listdir(os.path.join(HERE, "areas")) if f.endswith(".py") and not f.startswith("_"))
open(os.path.join(lib.RUN_DIR, "run.pid"), "w").write("%d\n" % os.getpid())   # prune_old_runs never removes a live run
lib.prune_old_runs()
for a in only:
    if a not in areas:
        print("warning: ONLY names no area: %s (areas are the file names in areas/)" % a, file=sys.stderr)
import _demo as _demomod

def _serial_key(a, m, ms):
    # Demo suites share workspaces. The i18n suites share an Astro port and the
    # inferSize suites bind the same pair of mock origins across output modes.
    # The DB suites share the CLI workspace, schema fixtures and local services.
    if a.startswith("db_"):
        return "_db"
    if a in ("rt_i18n", "content_infersize"):
        return a
    if any(v is _demomod for v in vars(m).values()):
        return "_demo"
    for s in ms:
        if isinstance(s.site, _demomod.DemoSite):
            return "_demo"
    return None

suites = []
sgroups = collections.OrderedDict()
for a in areas:
    if only and a not in only:
        continue
    m = importlib.import_module(a)
    ms = m.suites()
    k = _serial_key(a, m, ms)
    if k is not None:
        sgroups.setdefault(k, []).extend(ms)
    else:
        suites += ms
# Up front: every port of every selected area must be free (an owner pid is named), instead of a mysterious failure later.
if os.environ.get("CONF_PORT_CHECK", "1") != "0":
    sel = [a for a in areas if not only or a in only]
    taken = lib.listeners()
    busy = []
    for a in sel:
        b = lib.area_base(a)
        for pt in range(b, b + lib.PORTS_PER_AREA):
            if pt in taken:
                busy.append("port %d (area %s) is in use by %s" % (pt, a, lib.port_owner(pt)))
    if busy:
        print("conformance: ports are not free:\n  " + "\n  ".join(busy) +
              "\nStop the owner or set another CONF_PORT_OFFSET (multiples of %d; now %d; run %s)." %
              (lib.PORT_SPAN_ALL, lib.PORT_OFFSET, lib.RUN_ID), file=sys.stderr)
        shutil.rmtree(lib.RUN_DIR, ignore_errors=True)
        sys.exit(3)
print("conformance run %s: dir %s, ports %d-%d" % (lib.RUN_ID, lib.RUN_DIR, lib.PORT_ROOT + lib.PORT_OFFSET,
      lib.PORT_ROOT + lib.PORT_OFFSET + lib.PORTS_PER_AREA * len(lib._AREAS) - 1), flush=True)
import hermetic_audit
_n, _bad = hermetic_audit.static_audit()
lib.record("hermetic", "no area names a location outside its run directory that hermetic_audit.DECLARED does not declare",
           "n/a (suite infrastructure)", "0 undeclared", not _bad, "%d literals checked, undeclared: %s" % (_n, _bad[:5]),
           "python3 conformance/hermetic_audit.py", "conformance/hermetic_audit.py DECLARED")
t0 = time.time()
# dev-mode suites are timing sensitive: run them after the parallel batch
par = [s for s in suites if s.site.mode != "dev"]
seq = [s for s in suites if s.site.mode == "dev"]
with ThreadPoolExecutor(jobs) as ex:
    list(ex.map(lambda s: s.run(), par))
for ms in sgroups.values():
    for s in ms:
        s.run()
for s in seq:
    s.run()
elapsed = time.time() - t0

def _atomic(path, text):
    """Declared outputs are replaced atomically (two runs finishing together never leave a torn file)."""
    tmp = "%s.%s.tmp" % (path, lib.RUN_ID)
    open(tmp, "w").write(text)
    os.replace(tmp, path)


R = lib.RESULTS
by = collections.OrderedDict()
for r in sorted(R, key=lambda r: (r["area"], r["name"])):
    by.setdefault(r["area"], []).append(r)
nskip = sum(1 for r in R if r.get("skip"))
npass = sum(r["ok"] for r in R)
nfail = len(R) - npass - nskip
RES = lambda r: "PASS" if r["ok"] else ("SKIP" if r.get("skip") else "**FAIL**")
# Only a full run writes the top-level RESULTS.md / FAILURES.md; ONLY= runs write to out/ (partial runs
# must not overwrite them).
OUT = os.environ.get("CONF_OUT") or (HERE if not only else os.path.join(HERE, "out"))
os.makedirs(OUT, exist_ok=True)
ver = subprocess.run([lib.BIN], capture_output=True, text=True).stdout.split("\n")[0]
def cell(s): return str(s).replace("|", "\\|").replace("\n", " ")
out = ["# Bloodstro conformance results", "",
       "Generated by `conformance/run.sh` on %s. CLI: `%s`. Runtime %.0f s. Astro reference: 7.5.3 (`astro-compare` twin)." %
       (time.strftime("%Y-%m-%d %H:%M:%S"), ver, elapsed), "",
       "**%d pass, %d fail, %d skipped, %d total**" % (npass, nfail, nskip, len(R)), "", "## Pass count per area", "",
       "| area | pass | fail | skipped | total |", "|---|---|---|---|---|"]
for a, rs in by.items():
    p = sum(x["ok"] for x in rs)
    k = sum(1 for x in rs if x.get("skip"))
    out.append("| %s | %d | %d | %d | %d |" % (a, p, len(rs) - p - k, k, len(rs)))
out.append("| **all** | **%d** | **%d** | **%d** | **%d** |" % (npass, nfail, nskip, len(R)))
out += ["", "## All tests", ""]
for a, rs in by.items():
    out += ["### " + a, "", "| result | test | Astro behavior (source) | expected | actual |", "|---|---|---|---|---|"]
    for r in rs:
        out.append("| %s | %s | %s | %s | %s |" % (RES(r), cell(r["name"]), cell(r["astro"]),
                                                  cell(r["expected"]), cell(r["actual"][:200])))
    out.append("")
_atomic(os.path.join(OUT, "RESULTS.md"), "\n".join(out))
f = ["# Conformance failures", "", "%d fail, %d skipped (need a browser: BS_VISUAL=1), %d pass of %d. Each entry: repro, expected, actual, suspected file." % (nfail, nskip, npass, len(R)), ""]
for r in R:
    if r["ok"] or r.get("skip"):
        continue
    f += ["## [%s] %s" % (r["area"], r["name"]), "", "- Astro behavior: " + r["astro"], "- Repro: " + (r["repro"] or "see fixture"),
          "- Expected: " + r["expected"], "- Actual: `%s`" % r["actual"].replace("`", "'")[:500], "- Suspected: " + (r["suspect"] or "?"), ""]
_atomic(os.path.join(OUT, "FAILURES.md"), "\n".join(f))
print("\n== %d pass, %d fail, %d skipped ==" % (npass, nfail, nskip))
for a, rs in by.items():
    k = sum(1 for x in rs if x.get("skip"))
    print("  %-14s %d/%d%s" % (a, sum(x["ok"] for x in rs), len(rs) - k, (" (+%d skipped)" % k) if k else ""))
if os.environ.get("KEEP_RUN_DIR"):
    print("run directory kept: %s" % lib.RUN_DIR)
elif nfail:
    # keep what a repro needs (failed fixtures in tmp/, logs/), drop the bulky caches (store, CLI workspace, snapshot)
    lib.shrink_run_dir(lib.RUN_DIR)
    print("run directory kept for the repro (fixtures, logs): %s" % lib.RUN_DIR)
else:
    shutil.rmtree(lib.RUN_DIR, ignore_errors=True)
sys.exit(1 if nfail else 0)
