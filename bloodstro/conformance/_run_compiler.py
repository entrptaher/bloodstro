#!/usr/bin/env python3
"""Runs only the compiler_*.py areas; writes nothing into RESULTS.md/FAILURES.md (those belong to run.py).
  BLOODSTRO=<binary> CONF_TMP=/tmp/bs-compiler-conf python3 conformance/_run_compiler.py [area ...]   (SITE=substring limits to matching fixtures)"""
import importlib, os, sys, shutil
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.join(here, "areas"))
os.environ.setdefault("CONF_TMP", os.path.expanduser("~/.cache/bs-compiler/conf"))
import lib
shutil.rmtree(lib.TMP, ignore_errors=True)
os.makedirs(lib.TMP)
want = sys.argv[1:]
areas = sorted(f[:-3] for f in os.listdir(os.path.join(here, "areas")) if f.startswith("compiler_") and f.endswith(".py"))
for a in areas:
    if want and a not in want:
        continue
    for s in importlib.import_module(a).suites():
        if os.environ.get("SITE") and os.environ["SITE"] not in s.site.name:
            continue
        s.run()
R = lib.RESULTS
bad = [r for r in R if not r["ok"]]
print("\n== compiler areas: %d pass, %d fail ==" % (len(R) - len(bad), len(bad)))
if not bad:
    shutil.rmtree(lib.RUN_DIR, ignore_errors=True)   # hermetic run directory (lib.py); kept on failure for the repro
sys.exit(1 if bad else 0)
