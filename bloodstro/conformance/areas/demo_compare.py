"""Demo: the /compare section (compare-agent). The demo and the Astro twin show the source of every showcase page side by side,
both project trees and the shipped weight of every page, all read from bloodstro-demo/src/data/compare/** (and its copy in
astro-compare/src/data/compare/**), which bloodstro-demo/scripts/compare/snapshot.py writes.

The snapshot records the commit it was taken from (manifest source_commit). This check exports exactly that commit of the demo,
twin and framework (`git archive`, so neither uncommitted edits nor later commits of other agents turn it red; the compare pages,
scripts and data come from HEAD), builds
both (static) in ~/.cache/bs-compare/ (the workspace of scripts/compare/build.sh), then
  * every showcase page has a compare page in both builds,
  * every file the snapshot lists exists in the repo and the snapshot holds its current text (no stale copy), in both twins,
  * a fresh snapshot of the repo plus the two fresh builds equals the committed one, weights included (re-measured),
  * the code shown on every compare page is exactly the file text (both highlighters keep the source),
  * both twins render the same text on every compare page.
No server is started (static files only). Ports 4490-4499 are compare-agent's, unused here."""
import html, importlib.util, json, os, re, shutil, subprocess
import lib
from lib import Suite, record, tail

DEV = "/home/ubuntu/dev"
# the same workspace as scripts/compare/build.sh (demo/, astro/, fw/), so both reuse one Blood store and build incrementally
WS = os.path.expanduser("~/.cache/bs-compare")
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
            self.source = json.loads(git("show", "HEAD:bloodstro-demo/" + DATA + "/manifest.json")).get("source_commit") or ""
        except ValueError:
            self.source = ""
        if not self.source or subprocess.run(["git", "-C", DEV, "cat-file", "-e", self.source + "^{commit}"], capture_output=True).returncode:
            self.build_log = "committed manifest names no source commit (%r)" % self.source
            return False
        # the files of the commit the snapshot was taken from, with compare-agent's own committed files (pages, scripts, data) from HEAD
        subprocess.run("git -C %s archive %s bloodstro-demo astro-compare bloodstro | tar -x -C %s" % (DEV, self.source, exp), shell=True, check=True)
        subprocess.run("git -C %s archive HEAD %s | tar -x -C %s" % (DEV, " ".join(OWNED), exp), shell=True, check=True)
        subprocess.run(["rsync", "-a", "-c", "--delete", "--exclude", "dist", "--exclude", ".bloodstro", "--exclude", ".ssr",
                        exp + "/bloodstro-demo/", self.dir + "/"], check=True)
        subprocess.run(["rsync", "-a", "-c", "--delete", "--exclude", "dist*", "--exclude", "node_modules", "--exclude", ".astro",
                        exp + "/astro-compare/", self.astro + "/"], check=True)
        # the framework of the same commit (BLOODSTRO_HOME), plus its gitignored built client assets (as demo_clean does)
        self.fw = os.path.join(WS, "fw")
        os.makedirs(self.fw, exist_ok=True)
        subprocess.run(["rsync", "-a", "-c", "--delete", exp + "/bloodstro/", self.fw + "/"], check=True)
        subprocess.run(["rsync", "-a", DEV + "/bloodstro/extras/assets/dist/", self.fw + "/extras/assets/dist/"], check=True)
        shutil.rmtree(exp, ignore_errors=True)
        nm = os.path.join(self.astro, "node_modules")
        if not os.path.exists(nm):
            os.symlink(TWIN + "/node_modules", nm)
        e = env()
        e["BLOODSTRO_HOME"] = self.fw
        log = ""
        for attempt in range(4):
            r = subprocess.run([lib.BIN, "build"], cwd=self.dir, env=e, capture_output=True, text=True, timeout=1200)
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


# compare-agent's paths: taken from HEAD even when the snapshot's source commit is older
OWNED = ["bloodstro-demo/src/pages/compare", "bloodstro-demo/scripts/compare", "bloodstro-demo/src/data/compare",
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
        anc = subprocess.run(["git", "-C", DEV, "merge-base", "--is-ancestor", site.source, "HEAD"]).returncode == 0
        behind = git("rev-list", "--count", site.source + "..HEAD")
        changed = git("diff", "--name-only", site.source, "HEAD", "--", "bloodstro-demo", "astro-compare", "bloodstro").splitlines()
        changed = [c for c in changed if not any(c.startswith(o + "/") for o in OWNED)]
        return anc, "snapshot of %s, HEAD %s, %s commits later; files changed since (refresh with scripts/compare/build.sh): %d %s" % (
            site.source, site.head, behind, len(changed), changed[:8])
    su.t("the snapshot names the commit it was taken from and that commit is in HEAD's history", DOC, "ancestor of HEAD", lineage)

    def every_page(site):
        want = [snapshot.slug_of(p["link"]) for p in snapshot.pages_of(snapshot.Path(D()))]
        miss = []
        for slug in want + ["", "project", "tree", "weight"]:
            for side, dist in (("bloodstro", site.bs_dist), ("astro", site.astro_dist)):
                if not os.path.isfile(page_file(dist, slug)):
                    miss.append("%s:/compare/%s" % (side, slug))
            if slug and slug not in ("tree", "weight") and not os.path.isfile(os.path.join(D(), DATA, "pages", slug + ".json")):
                miss.append("snapshot:%s.json" % slug)
        return not miss, "%d showcase pages + index, project, tree, weight; missing: %s" % (len(want), miss[:10])
    su.t("every showcase page has a compare page in both twins (and the index, project, tree and weight pages)", DOC, "none missing", every_page)

    def files_current(site):
        bad, n = [], 0
        for root in (D(), T()):
            for slug, e in entries(root).items():
                for pr in e["pairs"]:
                    for side, proj in (("bs", D()), ("astro", T())):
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
    su.t("every listed file exists in the repo and the snapshot (JSON text, files/ copy, line count) equals it, in both twins", DOC, "no stale copy", files_current)

    fresh = {}

    def regen(site):
        if "dir" not in fresh:
            out = os.path.join(WS, "conf-fresh")
            shutil.rmtree(out, ignore_errors=True)
            r = subprocess.run(["python3", D() + "/scripts/compare/snapshot.py", "--bs", D(), "--astro", T(), "--out", out,
                                "--bs-dist", site.bs_dist, "--astro-dist", site.astro_dist],
                               capture_output=True, text=True, timeout=600)
            fresh["dir"] = out
            fresh["log"] = r.stdout + r.stderr
        return fresh["dir"]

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
            return w if label == "weights" else {x: y for x, y in v.items() if x != "weights"}
        if k.startswith("pages/"):
            return v.get("weight") if label == "weights" else {x: y for x, y in v.items() if x != "weight"}
        if k == "index.json":
            rows = [{x: y for x, y in r.items() if (x in WKEYS) == (label == "weights")} for r in v["pages"]]
            return rows if label == "weights" else dict(v, pages=rows)
        if k == "weight.json":
            return v if label == "weights" else None
        if k == "history.json":
            return None  # append-only; checked by its own test
        return v if label == "source" else None

    def same_as_fresh(site, label):
        out = regen(site)
        new = tree_files(out)
        diffs = []
        for root in (D(), T()):
            old = tree_files(os.path.join(root, DATA))
            for k in sorted(set(new) | set(old)):
                if part(k, old.get(k), label) != part(k, new.get(k), label):
                    diffs.append("%s/%s" % (os.path.basename(root), k))
        return not diffs and bool(new), "%d files compared; differ: %s %s" % (len(new), diffs[:8], "" if new else tail(fresh.get("log", "")))

    su.t("a fresh snapshot of the repo equals the committed one: page list, file pairs, notes, trees (both twins)", DOC, "equal",
         lambda site: same_as_fresh(site, "source"))

    su.t("shipped weights equal a re-measure of the fresh builds (weight.json, page entries, index and manifest, both twins)", DOC, "equal",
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
        slugs = [""] + list(entries(D())) + ["tree", "weight"]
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
