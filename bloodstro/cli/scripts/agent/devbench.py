#!/usr/bin/env python3
"""Dev server start (spawn -> first 200 on /) and CSS edit -> new rule served, Bloodstro dev vs Astro dev, HTTP only.
usage: devbench.py <runs>   (shared-machine profiling numbers)"""
import os, re, signal, subprocess, sys, time, urllib.request, statistics, uuid

RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
ENV = dict(os.environ, PATH=os.path.expanduser("~/.blood/bin") + ":" + os.environ["PATH"])
ENV["ESBUILD"] = next(iter(__import__("glob").glob(os.path.expanduser("~/.npm/_npx/*/node_modules/esbuild/bin/esbuild"))), "")
BS = os.path.expanduser("~/.cache/bs-build/tree/bloodstro/cli/out/bloodstro")
SITES = {
    "bloodstro": dict(dir=os.path.expanduser("~/.cache/bs-build/perf/site"), port=4433,
                      cmd=lambda p: [BS, "dev", "--port", str(p), "--ignore-lock"], css="src/styles/global.css"),
    "astro": dict(dir=os.path.expanduser("~/.cache/bs-build/astro-head"), port=4434,
                  cmd=lambda p: ["./node_modules/.bin/astro", "dev", "--port", str(p), "--host", "127.0.0.1"], css="src/styles/global.css"),
}
ENV["BLOODSTRO_SEED"] = os.path.expanduser("~/.cache/bs-build/seed")
ENV["BLOODSTRO_STORE"] = os.path.expanduser("~/.cache/bs-build/perf/cache/store")
ENV["XDG_CACHE_HOME"] = os.path.expanduser("~/.cache/bs-build/perf/xdg")


def get(url, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def css_urls(site, port):
    _, html = get(f"http://127.0.0.1:{port}/")
    if site == "astro":
        # Vite dev serves the stylesheet as a module at its source path
        return [f"http://127.0.0.1:{port}/src/styles/global.css"]
    return [f"http://127.0.0.1:{port}{u}" for u in re.findall(r'<link rel="stylesheet" href="(/[^"]+\.css)"', html)]


def measure(name):
    s = SITES[name]
    css = os.path.join(s["dir"], s["css"])
    orig = open(css, "rb").read()
    out = {"start_s": [], "css_s": []}
    for _ in range(RUNS):
        p = subprocess.Popen(s["cmd"](s["port"]), cwd=s["dir"], env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        t0 = time.perf_counter()
        try:
            while time.perf_counter() - t0 < 180:
                if get(f"http://127.0.0.1:{s['port']}/", 2)[0] == 200:
                    break
                time.sleep(0.02)
            out["start_s"].append(time.perf_counter() - t0)
            time.sleep(1)
            tok = "bsdev" + uuid.uuid4().hex[:10]
            with open(css, "ab") as f:
                f.write(f"\n.{tok} {{ color: red }}\n".encode())
            t1 = time.perf_counter()
            while time.perf_counter() - t1 < 120:
                if any(tok in get(u, 2)[1] for u in css_urls(name, s["port"])):
                    break
                time.sleep(0.02)
            out["css_s"].append(time.perf_counter() - t1)
        finally:
            open(css, "wb").write(orig)
            try:
                os.killpg(p.pid, signal.SIGTERM); p.wait(10)
            except Exception:
                os.killpg(p.pid, signal.SIGKILL)
            time.sleep(1)
    return {k: (round(statistics.median(v), 3), [round(x, 3) for x in v]) for k, v in out.items()}


for n in ("bloodstro", "astro"):
    print(n, measure(n), flush=True)
