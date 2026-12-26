"""Demo: the /compare section. The demo and the Astro twin show the source of every showcase page side by side,
both project trees and the shipped weight of every page, all read from bloodstro-demo/src/data/compare/** (and its copy in
astro-compare/src/data/compare/**), which bloodstro-demo/scripts/compare/snapshot.py writes.

The snapshot records two commits (manifest): source_commit, whose files it holds (the demo build refreshes it from git HEAD with
`snapshot.py`, no measuring), and weights_commit, whose builds it measured (`scripts/compare/build.sh`). This check exports the
source commit (files, no build) and the weights commit of the demo, twin and framework (`git archive`, with the compare pages,
scripts and data from HEAD), so neither uncommitted edits nor later commits turn it red; it builds
both (static) in ~/.cache/bs-compare/ (the workspace of scripts/compare/build.sh), then
  * every showcase page has a compare page in both builds,
  * every file the snapshot lists exists in the repo and the snapshot holds its current text (no stale copy), in both twins,
  * a fresh snapshot of the repo plus the two fresh builds equals the committed one, weights included (re-measured),
  * the code shown on every compare page is exactly the file text (both highlighters keep the source),
  * both twins render the same text on every compare page.
No server is started (static files only). Ports 4490-4499 are reserved for the compare area."""
import html, importlib.util, json, os, re, shutil, subprocess
import lib
from lib import Suite, record, tail

DEV = os.environ.get("BS_DEMO_SRC") or lib.REPO_ROOT
# the same workspace as scripts/compare/build.sh (demo/, astro/, fw/), so both reuse one Blood store and build incrementally
WS = os.path.expanduser(os.environ.get("BS_COMPARE_WS") or "~/.cache/bs-compare")
DEMO = DEV + "/bloodstro-demo"
TWIN = DEV + "/astro-compare"
DATA = "src/data/compare"
DOC = "bloodstro-demo/scripts/compare/snapshot.py (generated comparison of both twins)"

_spec = importlib.util.spec_from_file_location("bs_compare_snapshot", DEMO + "/scripts/compare/snapshot.py")
snapshot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(snapshot)


def env():
    # the demo_* checks set PUBLIC_EDITION for their own builds; the snapshot is measured on default builds
    e = dict(lib.ENV)
    e.pop("PUBLIC_EDITION", None)
    if not e.get("ESBUILD") and not shutil.which("esbuild", path=e["PATH"]):
        import glob
        hit = sorted(glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/esbuild/bin/esbuild")))
        if hit:
            e["ESBUILD"] = hit[0]
    return e


_prev_cleanup = lib._cleanup


def _keep_compare_ws(site, area, names):
    """lib deletes a fixture dir after a passing run; this workspace is reused between runs (worktree reuse rule), so keep it."""
    if not site.dir.startswith(WS + os.sep):
        _prev_cleanup(site, area, names)


lib._cleanup = _keep_compare_ws


class Twins(lib.Site):
    """Both projects synced into a reused workspace and built (static). No server."""

    def __init__(self):
        super().__init__("compare-conf", {}, output="static")
        self.dir = os.path.join(WS, "demo")
        self.astro = os.path.join(WS, "astro")

    def build(self):
        os.makedirs(self.dir, exist_ok=True)
        os.makedirs(self.astro, exist_ok=True)
        exp = os.path.join(WS, "export.tmp")
        shutil.rmtree(exp, ignore_errors=True)
        os.makedirs(exp)
        self.head = git("rev-parse", "--short=7", "HEAD")
        try:
            m = json.loads(git("show", "HEAD:bloodstro-demo/" + DATA + "/manifest.json"))
        except ValueError:
            m = {}
        self.source, self.source_date = m.get("source_commit") or "", m.get("source_date") or ""
        self.wcommit, self.wdate = m.get("weights_commit") or "", m.get("weights_date") or ""
        # the CLI of the measurement: built from the framework of its commit (cached per commit by scripts/compare/build.sh and here)
        self.cli_commit = m.get("weights_cli") or ""
        for c, what in ((self.source, "source"), (self.wcommit, "weights")):
            if not c or subprocess.run(["git", "-C", DEV, "cat-file", "-e", c + "^{commit}"], capture_output=True).returncode:
                self.build_log = "committed manifest names no %s commit (%r)" % (what, c)
                return False
        # the source files of the snapshot: that commit, exported (no build)
        src = os.path.join(WS, "conf-src")
        tmp = src + ".tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        subprocess.run("git -C %s archive %s bloodstro-demo astro-compare | tar -x -C %s" % (DEV, self.source, tmp), shell=True, check=True)
        os.makedirs(src, exist_ok=True)
        subprocess.run(["rsync", "-a", "-c", "--delete", tmp + "/", src + "/"], check=True)
        shutil.rmtree(tmp, ignore_errors=True)
        self.src_demo, self.src_twin = os.path.join(src, "bloodstro-demo"), os.path.join(src, "astro-compare")
        # the build the weights were measured on: that commit of demo, twin and framework, with the compare area's committed
        # files (pages, scripts, data) from HEAD
        subprocess.run("git -C %s archive %s bloodstro-demo astro-compare bloodstro | tar -x -C %s" % (DEV, self.wcommit, exp), shell=True, check=True)
        for o in OWNED:  # replace, not merge: files HEAD deleted must go
            shutil.rmtree(os.path.join(exp, o), ignore_errors=True)
        subprocess.run("git -C %s archive HEAD %s | tar -x -C %s" % (DEV, " ".join(OWNED), exp), shell=True, check=True)
        subprocess.run(["rsync", "-a", "-c", "--delete", "--exclude", "dist", "--exclude", ".bloodstro", "--exclude", ".ssr",
                        exp + "/bloodstro-demo/", self.dir + "/"], check=True)
        subprocess.run(["rsync", "-a", "-c", "--delete", "--exclude", "dist*", "--exclude", "node_modules", "--exclude", ".astro",
                        exp + "/astro-compare/", self.astro + "/"], check=True)
        # the framework of the same commit (BLOODSTRO_HOME), plus the working tree's minified router assets (as demo_clean does)
        self.fw = os.path.join(WS, "fw")
        os.makedirs(self.fw, exist_ok=True)
        subprocess.run(["rsync", "-a", "-c", "--delete", exp + "/bloodstro/", self.fw + "/"], check=True)
        subprocess.run(["rsync", "-a", DEV + "/bloodstro/extras/assets/dist/", self.fw + "/extras/assets/dist/"], check=True)
        shutil.rmtree(exp, ignore_errors=True)
        if not self.cli_commit:
            self.build_log = "committed manifest names no CLI commit (weights_cli)"
            return False
        self.cli = os.path.join(WS, "cli", self.cli_commit, "bloodstro")
        if not os.access(self.cli, os.X_OK):
            if self.cli_commit != self.wcommit:
                self.build_log = "CLI commit %s differs from the weights commit %s and is not cached" % (self.cli_commit, self.wcommit)
                return False
            r = subprocess.run(["bash", os.path.join(self.fw, "cli/scripts/build.sh")], env=dict(env(), BS_WS=os.path.join(WS, "cli-ws")),
                               capture_output=True, text=True, timeout=1500)
            if r.returncode != 0:
                self.build_log = "CLI build: " + r.stdout + r.stderr
                return False
            os.makedirs(os.path.dirname(self.cli), exist_ok=True)
            shutil.copy2(os.path.join(self.fw, "cli/out/bloodstro"), self.cli + ".new")
            os.replace(self.cli + ".new", self.cli)
        nm = os.path.join(self.astro, "node_modules")
        if not os.path.exists(nm):
            os.symlink(TWIN + "/node_modules", nm)
        e = env()
        e["BLOODSTRO_HOME"] = self.fw
        seed = os.path.join(os.path.dirname(self.cli), "seed")  # build.sh's seed for this CLI (speed only; output is the same)
        if os.path.isdir(seed):
            e["BLOODSTRO_SEED"] = seed
        log = ""
        for attempt in range(4):
            r = subprocess.run([self.cli, "build"], cwd=self.dir, env=e, capture_output=True, text=True, timeout=1200)
            log = (r.stdout or "") + (r.stderr or "")
            if r.returncode == 0 or "superseded" not in log:
                break
        if r.returncode != 0:
            self.build_log = "demo: " + log
            return False
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.astro, env=e, capture_output=True, text=True, timeout=900)
        if r.returncode != 0:
            self.build_log = "astro: " + (r.stdout or "") + (r.stderr or "")
            return False
        self.build_ok = True
        return True

    def start(self):
        return True

    def stop(self):
        pass

    @property
    def bs_dist(self):
        return os.path.join(self.dir, "dist")

    @property
    def astro_dist(self):
        return os.path.join(self.astro, "dist-static")


# Files owned by the compare area: taken from HEAD even when the snapshot's source commit is older
# src/lib/compare.blood: the JSON shapes the compare pages share (a5d9494), so it travels with them
OWNED = ["bloodstro-demo/src/pages/compare", "bloodstro-demo/src/lib/compare.blood", "bloodstro-demo/scripts/compare", "bloodstro-demo/src/data/compare",
         "astro-compare/src/pages/compare", "astro-compare/src/data/compare"]


def git(*a):
    return subprocess.run(["git", "-C", DEV] + list(a), capture_output=True, text=True).stdout.strip()


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def entries(root):
    d = os.path.join(root, DATA, "pages")
    return {f[:-5]: json.loads(read(os.path.join(d, f))) for f in sorted(os.listdir(d)) if f.endswith(".json")}


def page_file(dist, slug):
    return os.path.join(dist, "compare", slug, "index.html") if slug else os.path.join(dist, "compare", "index.html")


def pre_texts(h):
    """Text of every <pre> on the page, tags removed and entities decoded."""
    out = []
    for m in re.finditer(r"<pre\b[^>]*>(.*?)</pre>", h, re.S):
        out.append(html.unescape(re.sub(r"<[^>]+>", "", m.group(1))))
    return out


def main_text(h):
    m = re.search(r"<main[^>]*>(.*)</main>", h, re.S)
    t = m.group(1) if m else ""
    t = re.sub(r"<(script|style|template)\b.*?</\1>", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", "", html.unescape(t))


def tree_files(root):
    out = {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root)] = open(p, "rb").read()
    return out


def suites():
    s = Twins()
    D = lambda: s.dir      # committed demo (exported)
    T = lambda: s.astro    # committed twin (exported)
    su = Suite(s, "demo_compare", "bloodstro-demo/scripts/compare/snapshot.py, src/pages/compare/**, astro-compare/src/pages/compare/**")

    def lineage(site):
        anc = all(subprocess.run(["git", "-C", DEV, "merge-base", "--is-ancestor", c, "HEAD"]).returncode == 0 for c in (site.source, site.wcommit))
        behind = git("rev-list", "--count", site.source + "..HEAD")
        changed = git("diff", "--name-only", site.source, "HEAD", "--", "bloodstro-demo", "astro-compare", "bloodstro").splitlines()
        changed = [c for c in changed if not any(c == o or c.startswith(o + "/") for o in OWNED)]
        return anc, "CLI %s; files of %s, weights of %s, HEAD %s (%s commits after the files); files changed since (refresh: scripts/build.sh or scripts/compare/build.sh): %d %s" % (
            site.cli, site.source, site.wcommit, site.head, behind, len(changed), changed[:8])
    su.t("the snapshot names the commits its files and its weights come from, both in HEAD's history", DOC, "ancestors of HEAD", lineage)

    def every_page(site):
        want = [snapshot.slug_of(p["link"]) for p in snapshot.pages_of(snapshot.Path(site.src_demo))]
        miss = []
        for slug in want + ["", "project", "tree", "weight", "score"]:
            for side, dist in (("bloodstro", site.bs_dist), ("astro", site.astro_dist)):
                if not os.path.isfile(page_file(dist, slug)):
                    miss.append("%s:/compare/%s" % (side, slug))
            if slug and slug not in ("tree", "weight", "score") and not os.path.isfile(os.path.join(D(), DATA, "pages", slug + ".json")):
                miss.append("snapshot:%s.json" % slug)
        return not miss, "%d showcase pages + index, project, tree, weight; missing: %s" % (len(want), miss[:10])
    su.t("every showcase page has a compare page in both twins (and the index, project, tree and weight pages)", DOC, "none missing", every_page)

    def files_current(site):
        bad, n = [], 0
        for root in (D(), T()):
            for slug, e in entries(root).items():
                for pr in e["pairs"]:
                    for side, proj in (("bs", site.src_demo), ("astro", site.src_twin)):
                        for f in pr[side]:
                            n += 1
                            p = os.path.join(proj, f["path"])
                            if not os.path.isfile(p):
                                bad.append("%s: %s missing" % (slug, p))
                                continue
                            t = read(p)
                            if f["text"] != t:
                                bad.append("%s: stale text of %s" % (slug, p))
                            cp = os.path.join(root, DATA, "files", f["snap"])
                            if not os.path.isfile(cp) or read(cp) != t:
                                bad.append("%s: stale copy %s" % (slug, cp))
                            if f["lines"] != len(t.splitlines()):
                                bad.append("%s: line count of %s" % (slug, f["path"]))
        return not bad and n > 0, "%d file references checked; %s" % (n, bad[:6])
    su.t("every listed file exists at the snapshot's source commit and the snapshot (JSON text, files/ copy, line count) equals it, in both twins", DOC, "no stale copy", files_current)

    fresh = {}

    def regen(site, label):
        if label not in fresh:
            out = os.path.join(WS, "conf-fresh-" + label)
            shutil.rmtree(out, ignore_errors=True)
            if label == "source":
                args = ["--bs", site.src_demo, "--astro", site.src_twin, "--commit", site.source, "--date", site.source_date, "--no-weights"]
            else:
                args = ["--bs", D(), "--astro", T(), "--commit", site.wcommit, "--date", site.wdate, "--bs-dist", site.bs_dist, "--astro-dist", site.astro_dist,
                        "--cli", site.cli_commit]
            e = dict(env(), BS_DEMO_SRC=DEV)
            r = subprocess.run(["python3", D() + "/scripts/compare/snapshot.py", "--out", out] + args, capture_output=True, text=True, timeout=600, env=e)
            fresh[label] = out
            fresh["log"] = r.stdout + r.stderr
        return fresh[label]

    WKEYS = {"weighed", "bs_br", "astro_br", "bs_script_br", "astro_script_br"}

    def part(k, raw, label):
        """The part of a snapshot file a test owns: weights for the weight test, everything else for the source test."""
        if not raw:
            return None
        if not k.endswith(".json"):
            return raw if label == "source" else None
        v = json.loads(raw)
        if k == "manifest.json":
            # the dist paths name the workspace that was measured, not a measurement
            w = {x: y for x, y in (v.get("weights") or {}).items() if x not in ("bs_dist", "astro_dist")}
            wk = ("weights", "weights_commit", "weights_date", "weights_cli")
            return dict(w, commit=v.get("weights_commit"), cli=v.get("weights_cli")) if label == "weights" else {x: y for x, y in v.items() if x not in wk}
        if k.startswith("pages/"):
            if label == "weights":
                w = v.get("weight") or {}
                # pages without a measurement (server only, no twin, or newer than the weights commit) carry no weight to compare
                return w if (w.get("bs") or {}).get("present") or (w.get("astro") or {}).get("present") else None
            return {x: y for x, y in v.items() if x != "weight"}
        if k == "index.json":
            rows = [{x: y for x, y in r.items() if (x in WKEYS) == (label == "weights")} for r in v["pages"]]
            if label == "weights":
                rows = [dict(r, slug=p["slug"]) for r, p in zip(rows, v["pages"]) if r.get("weighed")]
                return rows, v.get("weights_commit")
            top = {x: y for x, y in v.items() if x not in ("weights_commit", "weights_date")}
            return dict(top, pages=rows)
        if k == "weight.json":
            return v if label == "weights" else None
        if k in ("history.json", "score.json"):
            return None  # history is append-only, score also reads bench/results and docs/PARITY_PLAN.md at HEAD; both have their own test
        return v if label == "source" else None

    def same_as_fresh(site, label):
        out = regen(site, label)
        new = tree_files(out)
        diffs = []
        for root in (D(), T()):
            old = tree_files(os.path.join(root, DATA))
            for k in sorted(set(new) | set(old)):
                if part(k, old.get(k), label) != part(k, new.get(k), label):
                    diffs.append("%s/%s" % (os.path.basename(root), k))
        return not diffs and bool(new), "%d files compared; differ: %s %s" % (len(new), diffs[:8], "" if new else tail(fresh.get("log", "")))

    su.t("a fresh snapshot of the source commit equals the committed one: page list, file pairs, notes, trees (both twins)", DOC, "equal",
         lambda site: same_as_fresh(site, "source"))

    su.t("shipped weights equal a re-measure of fresh builds of the weights commit (weight.json, page entries, index, manifest; both twins)", DOC, "equal",
         lambda site: same_as_fresh(site, "weights"))

    def history(site):
        h = json.loads(read(os.path.join(D(), DATA, "history.json")))
        pts = h["points"]
        cur = snapshot.history_point(json.loads(read(os.path.join(D(), DATA, "manifest.json")))["weights"], "", "")
        twin_same = read(os.path.join(D(), DATA, "history.json")) == read(os.path.join(T(), DATA, "history.json"))
        last_ok = bool(pts) and snapshot.same_measure(pts[-1], cur)
        known = all(subprocess.run(["git", "-C", DEV, "cat-file", "-e", p["commit"] + "^{commit}"], capture_output=True).returncode == 0 for p in pts)
        view_ok = snapshot.history_view(pts) == h
        return twin_same and last_ok and known and view_ok, "%d points, last equals current weights: %s, commits exist: %s, chart regenerates: %s, twins equal: %s" % (
            len(pts), last_ok, known, view_ok, twin_same)
    su.t("weight history: last point equals the current weights, every point names a real commit, chart data regenerates (both twins)", DOC, "consistent", history)

    def score(site):
        _sp = importlib.util.spec_from_file_location("bs_compare_score_chk", D() + "/scripts/compare/score.py")
        sm = importlib.util.module_from_spec(_sp)
        _sp.loader.exec_module(sm)
        sm.DEV = snapshot.Path(DEV)
        got = json.loads(read(os.path.join(D(), DATA, "score.json")))
        again = sm.build(snapshot.Path(D()) / DATA)
        board = [r[0] for r in sm.scoreboard_rows()]
        mine = {r["n"]: r for r in got["rows"]}
        redo = {r["n"]: r for r in again["rows"]}
        weight_rows = [n for n in (7, 8, 9, 10, 11) if mine.get(n) != redo.get(n)]
        stamps_ok = all(r["stamp"] == sm.STAMP[r["winner"]] for r in got["rows"])
        twins = read(os.path.join(D(), DATA, "score.json")) == read(os.path.join(T(), DATA, "score.json"))
        rows_ok = sorted(mine) == sorted(board)
        return not weight_rows and stamps_ok and twins and rows_ok, "%d rows (scoreboard %d); weight rows recomputed differ: %s; stamps ok %s; twins equal %s; counts %s" % (
            len(mine), len(board), weight_rows, stamps_ok, twins, got["counts"])
    su.t("scoreboard: one row per SCOREBOARD.md row, the measured rows 7-11 recompute from the committed snapshot, stamps follow the winner, twins equal", DOC, "consistent", score)

    def code_shown(site):
        bad, n = [], 0
        for slug, e in entries(D()).items():
            want = [f["text"][:-1] if f["text"].endswith("\n") else f["text"] for pr in e["pairs"] for side in ("bs", "astro") for f in pr[side]]
            for side, dist in (("bloodstro", site.bs_dist), ("astro", site.astro_dist)):
                p = page_file(dist, slug)
                got = pre_texts(read(p)) if os.path.isfile(p) else []
                n += 1
                if got != want:
                    i = next((k for k in range(min(len(got), len(want))) if got[k] != want[k]), min(len(got), len(want)))
                    bad.append("%s %s: block %d of %d/%d differs" % (side, slug, i, len(got), len(want)))
        return not bad, "%d pages; %s" % (n, bad[:6])
    su.t("the code on every compare page is exactly the file text (Bloodstro highlighter and Shiki)", DOC, "equal", code_shown)

    def same_text(site):
        bad = []
        slugs = [""] + list(entries(D())) + ["tree", "weight", "score"]
        for slug in slugs:
            a, b = page_file(site.bs_dist, slug), page_file(site.astro_dist, slug)
            if not (os.path.isfile(a) and os.path.isfile(b)) or main_text(read(a)) != main_text(read(b)):
                bad.append(slug or "index")
        return not bad, "%d pages; differ: %s" % (len(slugs), bad)
    su.t("both twins render the same text on every compare page (whitespace ignored: the highlighters split tokens differently)", DOC, "equal", same_text)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in lib.RESULTS) else 1)
