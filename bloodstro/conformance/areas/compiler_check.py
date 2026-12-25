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

        def warn_exit_codes():
            warn_src = "---\nlet unused_probe: u64 = 41\nlet used: u64 = 1\n---\n<p>{used}</p>\n"
            open(page, "w").write(warn_src)
            try:
                r_default = run("--output", "json")
                r_err = run("--output", "json", "--minimumFailingSeverity", "error")
                r_warn = run("--output", "json", "--minimumFailingSeverity", "warning")
                r_hint = run("--output", "json", "--minimumFailingSeverity", "hint")
                jd = json.loads(r_default.stdout.strip().splitlines()[-1])
                dg = [d for d in jd["diagnostics"] if d["severity"] == "warning" and "unused_probe" in d["message"]]
                d0 = dg[0] if dg else {}
                ok = (r_default.returncode == 0 and r_err.returncode == 0 and r_warn.returncode == 1 and r_hint.returncode == 1
                      and jd["errors"] == 0 and jd["warnings"] >= 1 and d0.get("file") == "src/pages/index.bstro"
                      and d0.get("line") in (2, 3))
                return ok, "rc default=%d error=%d warning=%d hint=%d; dg=%s" % (
                    r_default.returncode, r_err.returncode, r_warn.returncode, r_hint.returncode, dg[:1])
            finally:
                open(page, "w").write(BAD)
        t("--minimumFailingSeverity with a real warning: exit 0 for error, exit 1 for warning and hint (default exit 0)",
          "rc error=0 warning=1 hint=1 default=0, warning diagnostic with .bstro file/line", warn_exit_codes)

        def hint_exit_codes():
            hint_src = "---\nfn pure_v() -> u64 {\n  7\n}\npure_v()\nlet used: u64 = 1\n---\n<p>{used}</p>\n"
            open(page, "w").write(hint_src)
            try:
                r_err = run("--output", "json", "--minimumFailingSeverity", "error")
                r_warn = run("--output", "json", "--minimumFailingSeverity", "warning")
                r_hint = run("--output", "json", "--minimumFailingSeverity", "hint")
                jw = json.loads(r_warn.stdout.strip().splitlines()[-1])
                ok = (r_err.returncode == 0 and r_warn.returncode == 0 and r_hint.returncode == 1
                      and jw["errors"] == 0 and jw["warnings"] == 0 and jw["hints"] >= 1
                      and all(d["file"].endswith(".bstro") for d in jw["diagnostics"]))
                return ok, "rc error=%d warning=%d hint=%d; hints=%d warnings=%d" % (
                    r_err.returncode, r_warn.returncode, r_hint.returncode, jw["hints"], jw["warnings"])
            finally:
                open(page, "w").write(BAD)
        t("--minimumFailingSeverity with a real hint/advice: exit 0 for error and warning, exit 1 for hint",
          "rc error=0 warning=0 hint=1 with hint diagnostics only", hint_exit_codes)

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
