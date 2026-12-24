"""Demo: the server output built from a clean checkout. `git archive HEAD` of bloodstro-demo and bloodstro (plus the gitignored
built router assets extras/assets/dist, as a fresh clone gets them from extras/scripts/build-assets.sh) into
~/.cache/bs-demo/clean, `scripts/build.sh server` with the CLI under test, then every page of the twin's static sitemap and
every on-demand page is fetched from the server binary: each must answer 200 (redirect pages 301), and the home page must
show the parity rows and the benchmarks. This catches files that only exist in a working tree."""
import json, os, re, shutil, signal, socket, subprocess, time
from lib import *
import _demo

C = os.path.join(_demo.WS, "clean")
PORT = _demo.PORTS[2]
ONDEMAND = ["/cookies", "/island", "/session", "/cache", "/live", "/cache/now", "/api/time.json"]


class CleanSite(Site):
    def __init__(self):
        super().__init__("clean", {}, output="server")
        self.dir = os.path.join(C, "bloodstro-demo")
        self.port = PORT

    def generate(self):
        shutil.rmtree(C, ignore_errors=True)
        os.makedirs(C)
        a = subprocess.run("git -C %s archive HEAD bloodstro-demo bloodstro | tar -x -C %s" % (_demo.DEV, C), shell=True, capture_output=True, text=True)
        if a.returncode:
            raise RuntimeError(a.stderr)
        subprocess.run(["rsync", "-a", _demo.DEV + "/bloodstro/extras/assets/dist/", os.path.join(C, "bloodstro/extras/assets/dist") + "/"], check=True)

    def build(self):
        self.generate()
        env = dict(ENV, BLOODSTRO=BIN, BLOODSTRO_HOME=os.path.join(C, "bloodstro"))
        t0 = time.time()
        r = subprocess.run(["bash", "scripts/build.sh", "server"], cwd=self.dir, env=env, capture_output=True, text=True, timeout=1500)
        self.build_log, self.build_ok, self.build_ms = r.stdout + r.stderr, r.returncode == 0, int((time.time() - t0) * 1000)
        return self.build_ok

    def start(self):
        if not self.build_ok:
            return False
        self.proc = subprocess.Popen([os.path.join(self.dir, "dist", "server"), "--port", str(self.port)], cwd=self.dir, env=ENV,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        return False


def suites():
    s = CleanSite()
    su = Suite(s, "demo_clean", "committed files only: bloodstro-demo, bloodstro (git archive HEAD)")
    tw = _demo.AstroTwin()

    def pages(site):
        if not tw.build():
            return False, "twin did not build: " + tail(tw.log)
        sm = open(os.path.join(tw.dist, "sitemap-0.xml")).read()
        paths = sorted(set(re.sub(r"^https://fieldnotes\.example", "", u) or "/" for u in re.findall(r"<loc>([^<]+)</loc>", sm)))
        paths += ["/docs", "/docs/guides/routing", "/sitemap-index.xml", "/sitemap-0.xml", "/rss.xml", "/api/posts.json", "/posts/callouts-in-mdx"] + ONDEMAND
        bad = []
        for p in paths:
            r = site.req(p)
            want = 301 if p.startswith("/posts/") else 200
            if r.status != want:
                bad.append((p, r.status))
        return len(paths) > 60 and not bad, "%d paths, bad=%r" % (len(paths), bad[:10])
    su.t("every sitemap page, docs page and on-demand page answers from the clean server build", "", "200 everywhere (301 for /posts/*)", pages)

    def home(site):
        t = _demo.main_text(site.get("/").text)
        par = json.load(open(os.path.join(C, "bloodstro-demo/src/data/parity.json")))
        want = "%d/%d checks pass" % (par["passed"], par["total"])
        return want in t and all(p["title"] in t for p in par["pages"]) and "13.2 s" in t, "want %r; got %r" % (want, t[t.find("Parity"):t.find("Parity") + 300])
    su.t("home page of the clean server build shows the parity rows and the benchmarks", "", "committed parity.json and bench.json, every row", home)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
