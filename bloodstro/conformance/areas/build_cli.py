"""Build/CLI: Astro 7.5.3 CLI flags and commands (`astro --help`, docs.astro.build/en/reference/cli-reference/):
`--root <path>`, `--config <path>`, `--host [address]`, `--open`, `astro info`, `astro sync`, `astro create-key`,
`build --force`, `build --timings`, `--verbose`, `--silent`, `--mode <mode>`, `build --outDir <dir>`; compile store GC (`bloodstro cache prune`, automatic pruning,
store size in `info`), `dev`/`preview` `--background`, `stop`, `status`, `logs [--follow]`, `--force`, `--ignore-lock`
and `--allowed-hosts` (Astro 7.5.3 cli/server.js, core/dev/lockfile.js, Vite allowedHosts), which Astro does not need (its cache stays small) but our per-project databases do. Each check runs the real CLI."""
import json, stat
from lib import *
import lib

SUSPECT = "cli/src/main.blood (flags, info, sync), cli/src/dev.blood (dev listener)"
AREA = "build_cli"
CITE = "docs.astro.build/en/reference/cli-reference/"

FILES = {
    "src/pages/index.bstro": "---\nlet n: u64 = 2\n---\n<html><body><p id=\"v\">HOME {n}</p></body></html>\n",
    "src/pages/blog.bstro": "<html><body><p>BLOG</p></body></html>\n",
}


def wait_port(host, port, secs=60, proc=None):
    """Polls until the port accepts; gives up at once when `proc` (a Proc) has exited, so a CLI that rejects
    the flags fails the check instead of waiting out the timeout."""
    t = time.time() + secs
    while time.time() < t:
        if proc is not None and not proc.alive():
            return False
        try:
            socket.create_connection((host, port), timeout=0.2).close()
            return True
        except OSError:
            time.sleep(0.1)
    return False


def refused(host, port):
    try:
        socket.create_connection((host, port), timeout=0.5).close()
        return False
    except OSError:
        return True


def get_body(host, port, path="/"):
    r = subprocess.run(["curl", "-s", "--max-time", "10", "http://%s:%d%s" % (host, port, path)], capture_output=True, text=True)
    return r.stdout


def lan_ip():
    r = subprocess.run(["hostname", "-I"], capture_output=True, text=True)
    for ip in r.stdout.split():
        if re.match(r"^\d+\.\d+\.\d+\.\d+$", ip) and not ip.startswith("127."):
            return ip
    return ""


class Proc:
    """A CLI server process (`dev`/`preview`) in its own session, stopped with the whole group."""

    def __init__(self, args, cwd, env=None):
        self.log = os.path.join(cwd, "cli-%d.log" % abs(hash(tuple(args))))
        self.f = open(self.log, "w")
        self.p = subprocess.Popen([BIN, *args], cwd=cwd, env=env or ENV, stdout=self.f, stderr=subprocess.STDOUT,
                                  start_new_session=True)

    def alive(self):
        return self.p.poll() is None

    def text(self):
        self.f.flush()
        return open(self.log).read()

    def stop(self):
        try:
            os.killpg(self.p.pid, signal.SIGTERM)
            self.p.wait(8)
        except Exception:  # noqa: also reaps the child, so no zombie stays behind
            try:
                os.killpg(self.p.pid, signal.SIGKILL)
            except Exception:
                pass
        # the CLI's own children (the site server) may outlive it for a moment and keep the port bound: the next check
        # on the same port then fails with "I/O error" (bind). Wait until the whole process group is gone.
        t = time.time() + 5
        while time.time() < t:
            try:
                os.killpg(self.p.pid, 0)
            except OSError:
                return
            time.sleep(0.05)
        try:
            os.killpg(self.p.pid, signal.SIGKILL)
        except OSError:
            pass


class CliSuite:
    def __init__(self):
        self.site = Site("build-cli", FILES, output="static")
        self.mode = "preview"

    def rec(self, name, astro, expected, fn):
        try:
            ok, actual = fn()
        except Exception as e:  # noqa
            ok, actual = False, "exception: %r" % (e,)
        record(AREA, name, astro, expected, ok, actual, "fixture %s" % self.site.dir, SUSPECT)

    def run(self):
        s = self.site
        s.generate()
        d = s.dir
        other = os.path.join(TMP, "build-cli-cwd")
        os.makedirs(other, exist_ok=True)
        names = []

        def t(name, astro, expected, fn):
            names.append(name)
            self.rec(name, astro, expected, fn)

        # --root: build a project from another working directory
        def root_build():
            r = subprocess.run([BIN, "build", "--root=" + d], cwd=other, env=ENV, capture_output=True, text=True, timeout=900)
            idx = os.path.join(d, "dist", "index.html")
            ok = r.returncode == 0 and os.path.exists(idx) and "HOME 2" in open(idx).read() and not os.path.exists(os.path.join(other, "dist"))
            return ok, "rc=%d dist=%s %s" % (r.returncode, os.path.exists(idx), tail(r.stderr, 300))
        t("--root=<path> builds that project from another cwd", "`--root <path>`: Specify the folder to run the command in",
          "exit 0, <root>/dist/index.html has HOME 2, nothing written in cwd", root_build)

        # info
        def info():
            r = subprocess.run([BIN, "info", "--root", d], cwd=other, env=ENV, capture_output=True, text=True, timeout=60)
            o = r.stdout
            rows = ["Bloodstro        v", "Blood            blood ", "System           Linux (", "Output           static",
                    "Adapter          none", "Integrations     "]
            return r.returncode == 0 and all(x in o for x in rows), o
        t("info lists versions, system, output, adapter, integrations", "`astro info`: Astro/Node versions, System, Output, Adapter, Integrations",
          "rows Bloodstro/Blood/System/Output static/Adapter none/Integrations, 17-column labels", info)

        # sync: generated sources without compiling
        def sync():
            gen = os.path.join(d, ".bloodstro", "gen", "site", "routes.blood")
            binp = os.path.join(d, ".bloodstro", "bin", "site")
            if os.path.exists(gen):
                os.remove(gen)
            before = os.stat(binp).st_mtime_ns if os.path.exists(binp) else 0
            with open(os.path.join(d, "src/pages/new.bstro"), "w") as f:
                f.write("<p>NEW</p>\n")
            t0 = time.time()
            r = subprocess.run([BIN, "sync"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
            ms = int((time.time() - t0) * 1000)
            after = os.stat(binp).st_mtime_ns if os.path.exists(binp) else 0
            routes = open(gen).read() if os.path.exists(gen) else ""
            os.remove(os.path.join(d, "src/pages/new.bstro"))
            ok = r.returncode == 0 and "new" in routes and before == after and "synced 3 routes" in r.stderr
            return ok, "rc=%d %s gen=%s bin unchanged=%s %d ms" % (r.returncode, r.stderr.strip()[-200:], bool(routes), before == after, ms)
        t("sync regenerates sources/types without compiling", "`astro sync`: generates types for all Astro modules, no build",
          "exit 0, .bloodstro/gen updated with the new route, site binary untouched", sync)

        def sync_error():
            with open(os.path.join(d, "src/pages/bad.bstro"), "w") as f:
                f.write("<p>{</p>\n")
            r = subprocess.run([BIN, "sync"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
            os.remove(os.path.join(d, "src/pages/bad.bstro"))
            return r.returncode != 0 and "bad.bstro" in r.stderr, "rc=%d %s" % (r.returncode, r.stderr[-200:])
        t("sync fails on a syntax error with the file name", "`astro sync` exits non-zero on invalid files",
          "non-zero exit, error names bad.bstro", sync_error)

        # create-key
        def create_key():
            import base64
            r1 = subprocess.run([BIN, "create-key"], cwd=other, env=ENV, capture_output=True, text=True, timeout=30)
            r2 = subprocess.run([BIN, "create-key"], cwd=other, env=ENV, capture_output=True, text=True, timeout=30)
            k = [l.split("=", 1)[1] for l in r1.stdout.splitlines() if l.startswith("BLOODSTRO_KEY=")]
            k2 = [l.split("=", 1)[1] for l in r2.stdout.splitlines() if l.startswith("BLOODSTRO_KEY=")]
            ok = r1.returncode == 0 and len(k) == 1 and len(base64.b64decode(k[0])) == 32 and k2 and k2[0] != k[0] and "BLOODSTRO_KEY" in r1.stderr
            return ok, "rc=%d stdout=%r" % (r1.returncode, r1.stdout[-120:])
        t("create-key prints a fresh 256-bit key", "`astro create-key`: Generates a key to encrypt props passed to server islands (ASTRO_KEY=<base64 32 bytes>)",
          "stdout BLOODSTRO_KEY=<base64 of 32 bytes>, different each run, stderr says how to use it", create_key)

        # add (Astro `astro add <integration>` edits the config; the recipes live in cli/src/adapters.blood)
        def add_cmd():
            ad = os.path.join(TMP, "cli-add")
            shutil.rmtree(ad, ignore_errors=True)
            os.makedirs(ad)
            cfg = os.path.join(ad, "bloodstro.config.blood")
            open(cfg, "w").write("namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n"
                                 "        site: \"https://x.test\"\n        output: .Static\n    }\n}\n")
            def run(*a):
                return subprocess.run([BIN, "add", *a], cwd=ad, env=ENV, capture_output=True, text=True, timeout=60)
            r0 = run()
            rs = run("standalone")
            c1 = open(cfg).read()
            rt = run("static")
            c2 = open(cfg).read()
            rp = run("prefetch"); c3 = open(cfg).read()
            rp2 = run("prefetch"); c4 = open(cfg).read()
            rr = run("robots"); rr2 = run("robots"); c5 = open(cfg).read()
            ok = (r0.returncode == 2 and "usage" in r0.stderr
                  and rs.returncode == 0 and "output: .Server" in c1
                  and rt.returncode == 0 and "output: .Static" in c2 and "output: .Server" not in c2
                  and rp.returncode == 0 and 'prefetch: "hover"' in c3 and c3 == c4
                  and rr.returncode == 0 and rr2.returncode == 0 and c5.count("site.integrations.robots") == 1
                  and os.path.exists(os.path.join(ad, "integrations"))
                  and run("no-such-thing-xyz").returncode != 0)
            if ok:
                shutil.rmtree(ad, ignore_errors=True)
            return ok, "rc %d/%d/%d/%d/%d/%d" % (r0.returncode, rs.returncode, rt.returncode, rp.returncode, rr.returncode, rr2.returncode)
        t("add <name> edits the config, is idempotent, rejects unknown names", "`astro add <integration>`: updates the config file and installs the integration (output adapter, tailwind, ...)",
          "no name exits 2 with usage; standalone/static switch output; prefetch sets the strategy once; robots lists one entry and writes integrations/; unknown name exits non-zero", add_cmd)

        # build phase profile (docs/PARITY_PLAN.md L131): phasemon.py splits a build at its [phase] lines into CPU/RSS per phase,
        # phases_page.py writes the bench page next to Astro's numbers (cli/BUILD_PHASES.md)
        def phase_profile():
            sd = os.path.join(os.environ["BLOODSTRO_HOME"], "cli", "scripts")
            pj = os.path.join(TMP, "cli-phases")
            shutil.rmtree(pj, ignore_errors=True)
            os.makedirs(pj)
            r = subprocess.run(["python3", os.path.join(sd, "phasemon.py"), "--kind", "bloodstro", "--out", os.path.join(pj, "phases-bloodstro-cold.json"),
                                "--", BIN, "build", "--timings"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            j = json.load(open(os.path.join(pj, "phases-bloodstro-cold.json")))
            names = [p["name"] for p in j["phases"]]
            need = ["generate sources", "blood build site", "copy public + assets", "prerender pages", "css output", "deploy files + build:done"]
            cpu_sum = sum(p["cpu_s"] for p in j["phases"])
            wall_sum = sum(p["wall_s"] for p in j["phases"])
            # an Astro log replayed through the same monitor: the phases come from Astro 7.5.3's own build lines
            alog = os.path.join(pj, "astro.log")
            open(alog, "w").write("\n".join([
                "04:54:41 [content] Syncing content", "04:54:41 [types] Generated 944ms", "04:54:41 [build] Collecting build info...",
                "04:54:41 [build] \u2713 Completed in 987ms.", "04:54:42 [vite] \u2713 built in 426ms", " generating static routes ",
                "04:54:45 \u2713 Completed in 3.44s.", " generating optimized images ", "04:54:45 \u2713 Completed in 169ms.",
                "04:54:45 [build] \u2713 Completed in 4.17s.", "04:54:45 [build] 100 page(s) built in 5.17s", "04:54:45 [build] Complete!"]) + "\n")
            ra = subprocess.run(["python3", os.path.join(sd, "phasemon.py"), "--kind", "astro", "--out", os.path.join(pj, "phases-astro-cold.json"),
                                 "--", "cat", alog], capture_output=True, text=True, timeout=60)
            ja = json.load(open(os.path.join(pj, "phases-astro-cold.json")))
            anames = [p["name"] for p in ja["phases"]]
            md = os.path.join(pj, "page.md")
            rp = subprocess.run(["python3", os.path.join(sd, "phases_page.py"), pj, md, os.path.join(pj, "page.json")], capture_output=True, text=True, timeout=60)
            page = open(md).read() if os.path.exists(md) else ""
            ok = (r.returncode == 0 and j["exit"] == 0 and all(n in names for n in need)
                  and all(p["peak_rss_mb"] >= 0 and "cpu_s" in p for p in j["phases"])
                  and j["peak_rss_mb"] > 0 and abs(cpu_sum - j["cpu_s"]) < 0.05 and abs(wall_sum - j["wall_s"]) < 0.05
                  and ra.returncode == 0 and anames[:6] == ["config + content sync + types", "collect build info", "vite server + client bundles",
                                                           "prerender pages", "optimize images", "finish static build"]
                  and rp.returncode == 0 and "| cold |" in page and "### Astro 7.5.3" in page and "| blood build site |" in page)
            if ok:
                shutil.rmtree(pj, ignore_errors=True)
            return ok, "rc=%d phases=%s cpu %.2f vs sum %.2f wall %.2f vs %.2f astro=%s page=%d B %s" % (
                r.returncode, names, j["cpu_s"], cpu_sum, j["wall_s"], wall_sum, anames, len(page), tail(rp.stderr, 200))
        t("build phase profile: CPU and RSS per phase, bench page next to Astro", "`astro build` prints its steps (sync, build info, vite bundles, generating static routes, optimized images, Complete!); Astro has no per-phase CPU/RSS, the page measures both the same way",
          "phasemon.py JSON with every build phase (generate, blood build, prerender, css, deploy) whose CPU and wall sum to the totals, Astro log mapped to its steps, page with both tables", phase_profile)

        # --timings / --verbose / --silent / --force
        def timings():
            r = subprocess.run([BIN, "build", "--timings"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            r2 = subprocess.run([BIN, "build", "--verbose"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            r3 = subprocess.run([BIN, "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            ok = (r.returncode == 0 and "[phase] blood build site" in r.stderr and "[phase] generate sources" in r.stderr
                  and "[phase] blood build site" in r2.stderr and "[phase]" not in r3.stderr)
            return ok, tail(r.stderr, 300)
        t("build --timings and --verbose print phase times", "`astro build --timings`: Print a summary of where the build spent its time",
          "[phase] lines with --timings and --verbose, none without", timings)

        def silent():
            r = subprocess.run([BIN, "build", "--silent"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            idx = os.path.exists(os.path.join(d, "dist", "index.html"))
            with open(os.path.join(d, "src/pages/bad.bstro"), "w") as f:
                f.write("<p>{</p>\n")
            r2 = subprocess.run([BIN, "build", "--silent"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
            os.remove(os.path.join(d, "src/pages/bad.bstro"))
            ok = r.returncode == 0 and (r.stdout + r.stderr).strip() == "" and idx and r2.returncode != 0 and "bad.bstro" in r2.stderr
            return ok, "out=%r err=%r; failing build rc=%d %r" % (r.stdout[-100:], r.stderr[-200:], r2.returncode, r2.stderr[-150:])
        t("--silent prints nothing but errors", "`--silent`: Disable all logging (errors still reported)",
          "a good build prints nothing and writes dist/, a bad one fails and names the file", silent)

        def force():
            stale = os.path.join(d, ".bloodstro", "gen", "site", "c", "stale_leftover.blood")
            os.makedirs(os.path.dirname(stale), exist_ok=True)
            open(stale, "w").write("this is not blood\n")
            r = subprocess.run([BIN, "build", "--force"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            idx = os.path.join(d, "dist", "index.html")
            ok = r.returncode == 0 and not os.path.exists(stale) and os.path.exists(idx) and "HOME 2" in open(idx).read() and "--force" in r.stderr
            return ok, "rc=%d stale gone=%s %s" % (r.returncode, not os.path.exists(stale), tail(r.stderr, 200))
        t("build --force rebuilds from clean caches", "`astro build --force`: Clear the content layer and content collection cache, forcing a full rebuild",
          "a planted broken file in .bloodstro/gen is gone, build succeeds, says what it cleared", force)

        # --mode: .env.<mode> is layered over .env (Astro: --mode, default production for build)
        def mode():
            md = os.path.join(TMP, "build-cli-mode")
            shutil.rmtree(md, ignore_errors=True)
            os.makedirs(os.path.join(md, "src/pages"))
            open(os.path.join(md, "bloodstro.config.blood"), "w").write(
                "namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n"
                "        site: \"https://fixture.test\"\n        output: .Static\n"
                "        env_schema: [bloodstro.rt.env.Field { name: \"GREETING\" }]\n    }\n}\n")
            open(os.path.join(md, ".env"), "w").write("GREETING=base\n")
            open(os.path.join(md, ".env.staging"), "w").write("GREETING=staging\n")
            open(os.path.join(md, "src/pages/index.bstro"), "w").write(
                "---\nlet g = ctx.env_str(\"GREETING\") ?? \"none\"\n---\n<p>G:{g}</p>\n")
            out = []
            for extra in ([], ["--mode", "staging"], []):
                r = subprocess.run([BIN, "build", *extra], cwd=md, env=ENV, capture_output=True, text=True, timeout=900)
                f = os.path.join(md, "dist", "index.html")
                out.append((r.returncode, re.findall(r"G:[a-z]+", open(f).read()) if os.path.exists(f) else tail(r.stderr, 200)))
            ok = [o[1] for o in out] == [["G:base"], ["G:staging"], ["G:base"]] and all(o[0] == 0 for o in out)
            if ok:
                shutil.rmtree(md, ignore_errors=True)
            return ok, out
        t("--mode <mode> loads .env.<mode> for that run", "`--mode`: Specify the mode of the project (build default production); .env.[mode] files are loaded",
          "default build G:base, --mode staging G:staging, next plain build G:base again", mode)

        # build --outDir
        def outdir():
            od = os.path.join(d, "out-alt")
            shutil.rmtree(od, ignore_errors=True)
            r = subprocess.run([BIN, "build", "--outDir", "out-alt"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            f = os.path.join(od, "index.html")
            ok = r.returncode == 0 and os.path.exists(f) and "HOME 2" in open(f).read() and "output: out-alt/" in r.stderr
            shutil.rmtree(od, ignore_errors=True)
            return ok, "rc=%d %s" % (r.returncode, tail(r.stderr, 200))
        t("build --outDir <dir> writes the output there", "`astro build --outDir <directory>`: Specify the output directory for the build",
          "<root>/out-alt/index.html with HOME 2, summary names out-alt/", outdir)

        # store GC: per-project databases of deleted projects are pruned; LRU trimming to --max-size
        def store_gc():
            g = os.path.join(TMP, "build-cli-gc")
            shutil.rmtree(g, ignore_errors=True)
            os.makedirs(g)
            env = dict(ENV, BLOODSTRO_STORE=os.path.join(g, "store"), BLOODSTRO_GC_INTERVAL_S="0")
            seed = os.path.join(lib.REPO_ROOT, "bloodstro", "cli", "out", "seed")
            if os.path.exists(os.path.join(seed, "toolchain")):
                env["BLOODSTRO_SEED"] = seed
            else:
                env["BLOODSTRO_OWN_DB"] = "1"
            log = []
            def run(args, cwd):
                r = subprocess.run([BIN, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=900)
                log.append("%s rc=%d %s" % (" ".join(args), r.returncode, r.stderr.strip()[-160:]))
                return r
            for p in ("a", "b"):
                run(["new", os.path.join(g, p)], g)
                run(["build"], os.path.join(g, p))
            dbs = lambda: sorted(os.listdir(os.path.join(g, "store", "db"))) if os.path.isdir(os.path.join(g, "store", "db")) else []
            n0 = len(dbs())
            info = run(["info"], os.path.join(g, "a")).stdout
            shutil.rmtree(os.path.join(g, "b"))
            dry = run(["cache", "prune", "--dry-run"], g)
            n_dry = len(dbs())
            pr = run(["cache", "prune"], g)
            n1 = len(dbs())
            os.rename(os.path.join(g, "a"), os.path.join(g, "a-moved"))
            run(["new", os.path.join(g, "c")], g)
            auto = run(["build"], os.path.join(g, "c"))
            n2 = len(dbs())
            lru = run(["cache", "prune", "--max-size", "1M"], g)
            n3 = len(dbs())
            bad = run(["cache", "prune", "--max-size", "lots"], g)
            ok = (n0 >= 2 and "Store            " in info and "database(s)" in info and n_dry == n0
                  and "b/.bloodstro" in dry.stderr and n1 == n0 // 2 and "project gone" in pr.stderr
                  and "store: removed database" in auto.stderr and "(project gone: " in auto.stderr and n2 == n1 and n3 == 0
                  and "least recently used" in lru.stderr and bad.returncode == 2)
            if ok:
                shutil.rmtree(g, ignore_errors=True)
            return ok, "dbs %d/%d/%d/%d/%d; %s" % (n0, n_dry, n1, n2, n3, " | ".join(log)[-900:])
        t("cache prune and automatic pruning keep the compile store bounded", "Astro keeps node_modules/.astro small; Bloodstro's per-project compile databases need GC",
          "info shows the store; dry run lists the deleted project's database and keeps it; prune removes it; a build prunes the moved project's; --max-size 1M trims LRU to empty; bad size exits 2",
          store_gc)

        # static output + an on-demand page: Astro 7.5.3 fails the build (NoAdapterInstalled) and names the route
        def static_on_demand():
            sd = os.path.join(TMP, "build-cli-ondemand")
            shutil.rmtree(sd, ignore_errors=True)
            os.makedirs(os.path.join(sd, "src/pages/api"))
            cfg = lambda out: ("namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n"
                               "        site: \"https://fixture.test\"\n        output: .%s\n    }\n}\n" % out)
            open(os.path.join(sd, "bloodstro.config.blood"), "w").write(cfg("Static"))
            open(os.path.join(sd, "src/pages/index.bstro"), "w").write("<p>static</p>\n")
            open(os.path.join(sd, "src/pages/live.bstro"), "w").write("---\nexport prerender = false\n---\n<p>live</p>\n")
            r = subprocess.run([BIN, "build"], cwd=sd, env=ENV, capture_output=True, text=True, timeout=900)
            page_err = r.returncode != 0 and "src/pages/live.bstro" in r.stderr and "output: .Server" in r.stderr
            no_dist = not os.path.exists(os.path.join(sd, "dist", "index.html"))
            # an on-demand endpoint is refused the same way
            os.remove(os.path.join(sd, "src/pages/live.bstro"))
            open(os.path.join(sd, "src/pages/api/now.json.blood"), "w").write(
                "namespace site.api_now\npub const prerender: bool = false\npub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
                "    http.Response.text(200, \"now\")\n}\n")
            r2 = subprocess.run([BIN, "build"], cwd=sd, env=ENV, capture_output=True, text=True, timeout=900)
            ep_err = r2.returncode != 0 and "now.json.blood" in r2.stderr
            # with output: .Server the same project builds
            open(os.path.join(sd, "bloodstro.config.blood"), "w").write(cfg("Server"))
            r3 = subprocess.run([BIN, "build"], cwd=sd, env=ENV, capture_output=True, text=True, timeout=900)
            srv_ok = r3.returncode == 0 and os.path.exists(os.path.join(sd, "dist", "server"))
            ok = page_err and no_dist and ep_err and srv_ok
            if ok:
                shutil.rmtree(sd, ignore_errors=True)
            return ok, "page: rc=%d %r; no dist=%s; endpoint: rc=%d %r; server build rc=%d" % (
                r.returncode, r.stderr[-220:], no_dist, r2.returncode, r2.stderr[-160:], r3.returncode)
        t("static output with an on-demand page or endpoint fails the build, naming it", "Astro 7.5.3 NoAdapterInstalled: `Cannot use server-rendered pages without an adapter`, build fails",
          "non-zero exit, error names src/pages/live.bstro and says output: .Server, no dist written; same for an endpoint; output: .Server builds", static_on_demand)

        # dev/preview servers: lock file, --background, stop/status/logs, --force, --ignore-lock
        def cli(args, env=None, timeout=200):
            return subprocess.run([BIN, *args], cwd=d, env=env or ENV, capture_output=True, text=True, timeout=timeout)

        def preview_lifecycle():
            lp = next_port()
            out = []
            r = cli(["preview", "--background", "--port", str(lp)])
            out.append(("bg", r.returncode, r.stderr.strip()[:90]))
            lock = json.loads(open(os.path.join(d, ".bloodstro", "preview.json")).read()) if os.path.exists(os.path.join(d, ".bloodstro", "preview.json")) else {}
            body = get_body("127.0.0.1", lp)
            st = cli(["preview", "status"])
            again = cli(["preview", "--port", str(lp)])
            logs = cli(["preview", "logs"])
            stop = cli(["preview", "stop"])
            st2 = cli(["preview", "status"])
            gone = refused("127.0.0.1", lp)
            checks = dict(
                bg=r.returncode == 0 and "Preview server running at http://localhost:%d/" % lp in r.stderr and "bloodstro preview stop" in r.stderr,
                lock=lock.get("background") is True and lock.get("port") == lp, body="HOME 2" in body,
                status="running at" in st.stderr and "background" in st.stderr,
                again=again.returncode == 1 and "already running" in again.stderr and "--force" in again.stderr,
                logs="listening on" in logs.stdout, stop="Stopped preview server" in stop.stderr,
                status2="No preview server is running" in st2.stderr, gone=gone,
                unlocked=not os.path.exists(os.path.join(d, ".bloodstro", "preview.json")))
            bad = [k for k, v in checks.items() if not v]
            return not bad, "failed: %s; status=%r again=%r logs=%r stop=%r status2=%r" % (bad, st.stderr[-120:], again.stderr[-160:], logs.stdout[-120:] + logs.stderr[-120:], stop.stderr[-80:], st2.stderr[-80:])
        t("preview --background, status, logs, stop; a second start is refused", "`astro preview --background` + `astro preview stop|status|logs`; lock file `.astro/preview.json`; another server running fails with `astro preview stop` / `--force` hint",
          "detached server answers, lock records pid/port/background, status shows it, a foreground start exits 1 naming --force, logs prints its output, stop ends it and removes the lock", preview_lifecycle)

        def dev_background():
            lp = next_port()
            r = cli(["dev", "--background", "--port", str(lp)], timeout=400)
            p1 = json.loads(open(os.path.join(d, ".bloodstro", "dev.json")).read()).get("pid") if r.returncode == 0 else None
            body = get_body("127.0.0.1", lp)
            both = cli(["dev", "--ignore-lock", "--background"])
            both2 = cli(["dev", "--ignore-lock", "--force"])
            # logs --follow ends when the server stops
            fl = subprocess.Popen([BIN, "dev", "logs", "--follow"], cwd=d, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            time.sleep(1)
            rf = cli(["dev", "--background", "--force", "--port", str(lp)], timeout=400)
            p2 = json.loads(open(os.path.join(d, ".bloodstro", "dev.json")).read()).get("pid") if rf.returncode == 0 else None
            try:
                fout, _ = fl.communicate(timeout=20)
                follow_ended = True
            except subprocess.TimeoutExpired:
                fl.kill(); fout = ""; follow_ended = False
            old_gone = p1 is not None and not os.path.exists("/proc/%d" % p1)
            stop = cli(["dev", "stop"])
            ok = (r.returncode == 0 and "Dev server running at" in r.stderr and "HOME 2" in body
                  and both.returncode == 1 and "cannot be used together with `--background`" in both.stderr
                  and both2.returncode == 1 and "`--force` and `--ignore-lock` cannot be used together" in both2.stderr
                  and rf.returncode == 0 and p2 and p2 != p1 and old_gone and follow_ended and "started in" in fout
                  and "Stopped dev server" in stop.stderr and refused("127.0.0.1", lp))
            return ok, "bg rc=%d %r; pids %s -> %s old gone=%s; follow ended=%s %r; conflicts %d/%d; stop %r" % (
                r.returncode, r.stderr[-120:], p1, p2, old_gone, follow_ended, fout[-80:], both.returncode, both2.returncode, stop.stderr[-60:])
        t("dev --background, --force replaces it, logs --follow, --ignore-lock conflicts", "`astro dev --background|--force|--ignore-lock`, `astro dev logs --follow` (cli/dev/index.js)",
          "background dev serves the page; --ignore-lock with --background or --force exits 1 with Astro's message; --background --force replaces the server (old pid gone); logs --follow ends with the old server", dev_background)

        def allowed_hosts():
            res = {}
            for mode in ("preview", "dev"):
                lp = next_port()
                for flag in ([], ["--allowed-hosts", ".example.test,other.test"], ["--allowed-hosts", "true"]):
                    p = Proc([mode, "--port", str(lp), "--ignore-lock", *flag], d)
                    try:
                        wait_port("127.0.0.1", lp, 120, p)
                        t_end = time.time() + 120
                        while time.time() < t_end and "HOME 2" not in get_body("127.0.0.1", lp) and p.alive():
                            time.sleep(0.3)
                        codes = []
                        for h in ("localhost:%d" % lp, "127.0.0.1", "app.localhost", "a.example.test", "other.test", "evil.test"):
                            r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "10", "-H", "Host: " + h,
                                                "http://127.0.0.1:%d/" % lp], capture_output=True, text=True)
                            codes.append(r.stdout)
                        res["%s %s" % (mode, " ".join(flag) or "default")] = " ".join(codes)
                    finally:
                        p.stop()
            want = {"default": "200 200 200 403 403 403", "--allowed-hosts .example.test,other.test": "200 200 200 200 200 403",
                    "--allowed-hosts true": "200 200 200 200 200 200"}
            ok = all(res.get("%s %s" % (m, k)) == v for m in ("preview", "dev") for k, v in want.items())
            return ok, res
        t("--allowed-hosts: other Host headers get 403 in dev and preview", "Vite server/preview.allowedHosts (Astro `--allowed-hosts`): IPs, localhost and *.localhost always; `.x` includes subdomains; `true` any",
          "Hosts localhost,127.0.0.1,app.localhost,a.example.test,other.test,evil.test -> default 200 200 200 403 403 403; with .example.test,other.test only evil.test 403; true all 200", allowed_hosts)

        # --config: another config file for this run only
        def config_alt():
            with open(os.path.join(d, "alt.config.blood"), "w") as f:
                f.write(s.config_text().replace("output: .Static", "output: .Server"))
            r = subprocess.run([BIN, "build", "--config", "alt.config.blood"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            srv = os.path.exists(os.path.join(d, "dist", "server"))
            r2 = subprocess.run([BIN, "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
            srv2 = os.path.exists(os.path.join(d, "dist", "server"))
            r3 = subprocess.run([BIN, "build", "--config", "missing.config.blood"], cwd=d, env=ENV, capture_output=True, text=True, timeout=120)
            ok = r.returncode == 0 and srv and r2.returncode == 0 and not srv2 and r3.returncode != 0 and "missing.config.blood" in r3.stderr
            return ok, "alt rc=%d server=%s; default rc=%d server=%s; missing rc=%d %r" % (
                r.returncode, srv, r2.returncode, srv2, r3.returncode, r3.stderr[-150:] + tail(r.stderr, 200))
        t("--config <path> uses that config for one run", "`--config <path>`: Specify your config file (relative to the root)",
          "alt config (.Server) gives dist/server; the next plain build uses bloodstro.config.blood (.Static); a missing file fails with its path",
          config_alt)

        port = next_port()
        # preview default: loopback only; --host: all addresses; --host <addr>: that address
        def preview_default():
            p = Proc(["preview", "--port", str(port)], d)
            try:
                up = wait_port("127.0.0.1", port, 20, p)
                ip = lan_ip()
                lan_refused = refused(ip, port) if ip else True
                txt = p.text()
                ok = up and lan_refused and "Local    http://localhost:%d/" % port in txt and "use --host to expose" in txt
                return ok, "up=%s lan(%s) refused=%s log=%r" % (up, ip, lan_refused, txt[-300:])
            finally:
                p.stop()
        t("preview listens on localhost only by default", "server.host default false: only localhost; prints Local and `use --host to expose`",
          "127.0.0.1 answers, LAN address refused, Local/Network lines", preview_default)

        def preview_host_all():
            p = Proc(["preview", "--port", str(port), "--host"], d)
            try:
                ip = lan_ip()
                up = wait_port("127.0.0.1", port, 20, p)
                body = get_body(ip, port) if ip else ""
                txt = p.text()
                ok = up and bool(ip) and "HOME 2" in body and ("Network  http://%s:%d/" % (ip, port)) in txt
                return ok, "ip=%s body=%r log=%r" % (ip, body[:80], txt[-300:])
            finally:
                p.stop()
        t("preview --host listens on all addresses", "`--host`: Listen on all addresses, including LAN and public addresses",
          "LAN address serves the site, Network line lists it", preview_host_all)

        def preview_host_addr():
            p = Proc(["preview", "--port", str(port), "--host", "127.0.0.2"], d)
            try:
                up = wait_port("127.0.0.2", port, 20, p)
                body = get_body("127.0.0.2", port)
                r1 = refused("127.0.0.1", port)
                return up and "HOME 2" in body and r1, "up=%s 127.0.0.1 refused=%s body=%r" % (up, r1, body[:80])
            finally:
                p.stop()
        t("preview --host <address> binds that address only", "`--host <custom-address>`: Expose on a network IP address at <custom-address>",
          "127.0.0.2 serves, 127.0.0.1 refused", preview_host_addr)

        # --open: $BROWSER receives the URL once the server is ready
        def opened(mode, extra, want_path):
            rec = os.path.join(d, "opened-%s.txt" % mode)
            br = os.path.join(d, "fake-browser.sh")
            with open(br, "w") as f:
                f.write("#!/bin/sh\ncurl -s -o /dev/null -w '%%{http_code}' \"$1\" > '%s.code'; echo \"$1\" > '%s'\n" % (rec, rec))
            os.chmod(br, 0o755)
            if os.path.exists(rec):
                os.remove(rec)
            env = dict(ENV, BROWSER=br)
            p = Proc([mode, "--port", str(port), "--open", *extra], d, env)
            try:
                t_end = time.time() + (90 if mode == "dev" else 20)
                while time.time() < t_end and not os.path.exists(rec) and p.alive():
                    time.sleep(0.2)
                url = open(rec).read().strip() if os.path.exists(rec) else ""
                code = open(rec + ".code").read().strip() if os.path.exists(rec + ".code") else ""
                want = "http://localhost:%d%s" % (port, want_path)
                return url == want and code == "200", "url=%r want=%r status when opened=%r" % (url, want, code)
            finally:
                p.stop()
        t("preview --open opens the browser at the site when ready", "`--open`: Automatically open the app in the browser on server start",
          "$BROWSER called once with http://localhost:<port>/, which already answers 200", lambda: opened("preview", [], "/"))
        t("dev --open /blog opens that path", "`server.open` may be a path: opens that URL on start",
          "$BROWSER called with http://localhost:<port>/blog after the first build, 200", lambda: opened("dev", ["/blog"], "/blog"))

        def dev_host_addr():
            p = Proc(["dev", "--port", str(port), "--host", "127.0.0.3"], d)
            try:
                up = wait_port("127.0.0.3", port, 90, p)
                t_end = time.time() + 90
                body = ""
                while up and time.time() < t_end and "HOME 2" not in body and p.alive():
                    body = get_body("127.0.0.3", port)
                    time.sleep(0.3)
                r1 = refused("127.0.0.1", port)
                return up and "HOME 2" in body and r1, "up=%s 127.0.0.1 refused=%s body=%r" % (up, r1, body[:80])
            finally:
                p.stop()
        t("dev --host <address> binds that address only", "`astro dev --host <custom-address>`",
          "127.0.0.3 serves the page, 127.0.0.1 refused", dev_host_addr)

        lib._cleanup(s, AREA, names)
        shutil.rmtree(other, ignore_errors=True)


def suites():
    return [CliSuite()]
