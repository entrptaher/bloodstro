import os, subprocess, shutil
BIN=os.path.expanduser("~/.cache/bs-build/tree/bloodstro/cli/out/bloodstro")
g=os.path.expanduser("~/.cache/bs-build/conf/gcdbg"); shutil.rmtree(g, ignore_errors=True); os.makedirs(g)
env=dict(os.environ, BLOODSTRO_STORE=os.path.join(g,"store"), BLOODSTRO_GC_INTERVAL_S="0", BLOODSTRO_SEED=os.path.expanduser("~/.cache/bs-build/seed"), PATH=os.path.expanduser("~/.blood/bin:")+os.environ["PATH"])
def run(a,cwd):
    r=subprocess.run([BIN,*a],cwd=cwd,env=env,capture_output=True,text=True,timeout=900); return r
for p in ("a","b"):
    run(["new",os.path.join(g,p)],g); run(["build"],os.path.join(g,p))
dbs=lambda: sorted(os.listdir(os.path.join(g,"store","db")))
info=run(["info"],os.path.join(g,"a")).stdout
print("info Store:", "Store            " in info, "database(s)" in info); print(info[-400:])
shutil.rmtree(os.path.join(g,"b"))
dry=run(["cache","prune","--dry-run"],g); print("dry b/.bloodstro:", "b/.bloodstro" in dry.stderr)
pr=run(["cache","prune"],g); print("project gone:", "project gone" in pr.stderr)
os.rename(os.path.join(g,"a"),os.path.join(g,"a-moved"))
run(["new",os.path.join(g,"c")],g); auto=run(["build"],os.path.join(g,"c"))
print("auto msg:", "store: removed unused database" in auto.stderr); print([l for l in auto.stderr.splitlines() if "store" in l.lower()][:5])
lru=run(["cache","prune","--max-size","1M"],g); print("lru:", "least recently used" in lru.stderr, len(dbs()))
bad=run(["cache","prune","--max-size","lots"],g); print("bad rc", bad.returncode)
