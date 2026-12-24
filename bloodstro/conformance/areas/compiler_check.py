"""Compiler: `bloodstro check` with `astro check`'s options: `--watch`, `--minimumFailingSeverity`, plus `--output json`
(diagnostics with file, line, col on stdout). Docs: docs.astro.build/en/reference/cli-reference/#astro-check."""
import json, os, shutil, signal, subprocess, time
from lib import *
import lib

AREA = "compiler_check"
SUSPECT = "cli/src/diag.blood"
DOC = "docs.astro.build/en/reference/cli-reference/#astro-check"
BAD = "---\nlet n: u64 = 1\n---\n<p>{n}</p>\n<p>{nope}</p>\n"
GOOD = "---\nlet n: u64 = 1\n---\n<p>{n}</p>\n"


class CheckSuite:
    def __init__(self):
        self.site = Site("ccheck", {"src/pages/index.bstro": BAD}, output="static")

    def run(self):
        s = self.site
        s.generate()
        d = s.dir
        page = os.path.join(d, "src/pages/index.bstro")
        names = []

        def t(name, expected, fn):
            names.append(name)
            try:
                ok, actual = fn()
            except Exception as e:  # noqa
                ok, actual = False, "exception: %r" % (e,)
            record(AREA, name, DOC, expected, ok, actual, "cd %s && %s check --output json" % (d, BIN), SUSPECT)

        def run(*args):
            return subprocess.run([BIN, "check", *args], cwd=d, env=ENV, capture_output=True, text=True, timeout=600)

        def json_error():
            r = run("--output", "json")
            j = json.loads(r.stdout.strip().splitlines()[-1])
            dg = j["diagnostics"][0] if j["diagnostics"] else {}
            ok = (r.returncode == 1 and j["errors"] >= 1 and dg.get("file") == "src/pages/index.bstro" and dg.get("line") == 5
                  and dg.get("col") == 5 and dg.get("severity") == "error" and "nope" in dg.get("message", ""))
            return ok, "rc=%d %s" % (r.returncode, r.stdout[-300:])
        t("--output json: a seeded error is reported with file, line, col and severity; exit 1",
          "JSON object with diagnostics [{file: src/pages/index.bstro, line: 5, col, severity: error}]", json_error)

        def clean():
            open(page, "w").write(GOOD)
            r = run("--output", "json", "--minimumFailingSeverity=hint")
            j = json.loads(r.stdout.strip().splitlines()[-1])
            return r.returncode == 0 and j["errors"] == 0 and j["diagnostics"] == [], "rc=%d %s" % (r.returncode, r.stdout[-200:])
        t("a clean project: no diagnostics and exit 0 even with --minimumFailingSeverity hint", "exit 0, empty diagnostics", clean)

        def bad_flag():
            r = run("--minimumFailingSeverity=fatal")
            return r.returncode == 2 and "error, warning or hint" in r.stderr, "rc=%d %s" % (r.returncode, r.stderr[-200:])
        t("--minimumFailingSeverity rejects unknown values", "exit 2 naming error, warning or hint", bad_flag)

        def watch():
            open(page, "w").write(BAD)
            p = subprocess.Popen([BIN, "check", "--watch", "--output", "json"], cwd=d, env=ENV, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, text=True, start_new_session=True)
            lines = []
            try:
                lines.append(p.stdout.readline())
                time.sleep(1.2)
                open(page, "w").write(GOOD)
                t0 = time.time()
                lines.append(p.stdout.readline())
                dt = time.time() - t0
            finally:
                os.killpg(p.pid, signal.SIGTERM)
                p.wait(10)
            a, b = json.loads(lines[0]), json.loads(lines[1])
            return a["errors"] >= 1 and b["errors"] == 0, "first errors=%d, after the fix errors=%d (%.1f s)" % (a["errors"], b["errors"], dt)
        t("--watch re-checks after a change: the fix is reported without restarting", "first run 1 error, after the edit 0", watch)
        def fresh():
            # the generated code of a new starter project must pass `blood check` (HEAD once broke this: build_pages catch)
            nd = os.path.join(TMP, "ccheck-new")
            shutil.rmtree(nd, ignore_errors=True)
            rn = subprocess.run([BIN, "new", nd], env=ENV, capture_output=True, text=True, timeout=300)
            r = subprocess.run([BIN, "check", "--output", "json"], cwd=nd, env=ENV, capture_output=True, text=True, timeout=900)
            last = (r.stdout.strip().splitlines() or ["{}"])[-1]
            j = json.loads(last) if last.startswith("{") else {}
            ok = rn.returncode == 0 and r.returncode == 0 and j.get("errors") == 0
            shutil.rmtree(nd, ignore_errors=True)
            return ok, "new rc=%d check rc=%d %s %s" % (rn.returncode, r.returncode, r.stdout[-200:], r.stderr[-300:])
        t("a fresh `bloodstro new` project passes `bloodstro check` (all generated code type-checks)", "exit 0, no diagnostics", fresh)
        lib._cleanup(s, AREA, names)


def suites():
    return [CheckSuite()]
