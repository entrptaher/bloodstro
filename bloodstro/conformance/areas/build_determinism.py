"""Build/determinism (ZERO-GAPS #41): the output of a build is a pure function of the sources. The same site built in two fresh
compile stores, and in a store that was reused after an edit-and-revert (islands added and removed again, an island edited and
restored), gives byte-identical dist trees (`find dist -type f | sort | xargs sha256sum`).
Cause of the gap: the wasm Blood emits carries file ids in its bounds-check traps (`call $trap(file id, line)`) and the id of a
file depends on the files the compile database saw before it, so a long-lived (or seeded) island database gave other bytes
than a fresh one under the same name and size. cli/src/build.blood `reset_island_db` now starts an island database empty for every
layout of the island workspace, and the island cache key carries that rule. Astro's build output is deterministic too.
No server, no browser."""
import hashlib
from lib import *
import lib

AREA = "build_determinism"
SUSPECT = "cli/src/build.blood (reset_island_db, project_db_at), cli/src/islands.blood (build_islands cache key)"
FIXTURE = os.path.join(os.environ.get("BLOODSTRO_HOME", "/home/ubuntu/dev/bloodstro"), "cli", "fixtures", "site")
CFG = "namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n        site: \"https://fixture.test\"\n        output: .Static\n    }\n}\n"
LAYOUT = ("---\nstruct Props { title: str }\nlet { title } = props\n---\n<html><head><title>{title}</title></head><body><slot /></body></html>\n")


def counter_island(name):
    """The fixture's Counter island under another name (own namespace and type)."""
    text = open(os.path.join(FIXTURE, "src/islands/Counter.island.blood")).read()
    return text.replace("namespace counter", "namespace %s" % name.lower()).replace("Counter", name)


def counter_markup():
    return open(os.path.join(FIXTURE, "src/islands/Counter.bstro")).read()


def page(names):
    imports = "".join("import %s from \"../islands/%s.bstro\"\n" % (n, n) for n in names)
    body = "".join("<%s client:visible start={%d} />" % (n, k + 1) for k, n in enumerate(names))
    return "---\nimport Layout from \"../layouts/Base.bstro\"\n%s---\n<Layout title=\"%s\">%s</Layout>\n" % (imports, "+".join(names), body)


def files(extra=()):
    """The site: islands Counter and Step; `/` has Counter alone, `/both` both (a page module of two islands)."""
    f = {"bloodstro.config.blood": CFG, "src/layouts/Base.bstro": LAYOUT,
         "src/pages/index.bstro": page(["Counter"]), "src/pages/both.bstro": page(["Counter", "Step"])}
    for n in ["Counter", "Step"] + list(extra):
        f["src/islands/%s.island.blood" % n] = counter_island(n)
        f["src/islands/%s.bstro" % n] = counter_markup()
    for n in extra:
        f["src/pages/%s.bstro" % n.lower()] = page(["Counter", n])
    return f


def tree_hash(dist):
    """(sha256 over the sorted `relative path + file hash` lines, number of files, the lines)."""
    lines = []
    for root, _, names in os.walk(dist):
        for n in names:
            p = os.path.join(root, n)
            lines.append("%s  %s" % (hashlib.sha256(open(p, "rb").read()).hexdigest(), os.path.relpath(p, dist)))
    lines.sort(key=lambda l: l.split("  ", 1)[1])
    return hashlib.sha256("\n".join(lines).encode()).hexdigest(), len(lines), lines


def put(d, fs, drop=()):
    for rel, text in fs.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(text)
    for rel in drop:
        if os.path.exists(os.path.join(d, rel)):
            os.remove(os.path.join(d, rel))


class _Mode:
    mode = "build"


class DeterminismSuite:
    site = _Mode()     # run.py schedules suites by site.mode; this one builds with the CLI itself

    def run(self):
        base = os.path.join(TMP, "build-determinism")
        shutil.rmtree(base, ignore_errors=True)
        os.makedirs(base)
        log = []

        def build(d, store):
            env = dict(ENV, BLOODSTRO_STORE=store, BLOODSTRO_GC_INTERVAL_S="0")
            shutil.rmtree(os.path.join(d, "dist"), ignore_errors=True)
            r = subprocess.run([BIN, "build"], cwd=d, env=env, capture_output=True, text=True, timeout=1500)
            log.append("%s rc=%d" % (os.path.basename(d), r.returncode))
            if r.returncode != 0:
                raise RuntimeError("build failed in %s: %s" % (d, tail(r.stderr, 400)))
            return tree_hash(os.path.join(d, "dist"))

        def first_diff(a, b):
            la, lb = dict((l.split("  ", 1)[1], l) for l in a[2]), dict((l.split("  ", 1)[1], l) for l in b[2])
            bad = sorted(k for k in set(la) | set(lb) if la.get(k) != lb.get(k))
            return "%d files differ, e.g. %s" % (len(bad), ", ".join(bad[:3]))

        res = {}
        oks = []

        def rec(name, expected, fn):
            try:
                ok, actual = fn()
            except Exception as e:  # noqa
                ok, actual = False, "exception: %s" % (e,)
            record(AREA, name, "Astro's build output is a pure function of the sources", expected, ok, actual,
                   "fixture %s, stores %s/store-*" % (base, base), SUSPECT)
            oks.append(ok)
            return ok

        fs = files()
        a = os.path.join(base, "a"); b = os.path.join(base, "b"); r = os.path.join(base, "r")
        for d in (a, b, r):
            put(d, fs)

        def two_fresh():
            res["a"] = build(a, os.path.join(base, "store-a"))
            res["b"] = build(b, os.path.join(base, "store-b"))
            wasm = sorted(l.split("  ", 1)[1] for l in res["a"][2] if l.endswith(".wasm"))
            ok = res["a"][0] == res["b"][0] and res["a"][1] > 0 and len(wasm) >= 2
            return ok, "%d files, %d wasm (%s); %s" % (res["a"][1], len(wasm), " ".join(w.split("/")[-1] for w in wasm),
                                                     "identical" if res["a"][0] == res["b"][0] else first_diff(res["a"], res["b"]))
        rec("two fresh stores give byte-identical dist trees (islands: single modules and a page module of two)",
            "same files, same sha256, at least 2 wasm modules (one island, one page module)", two_fresh)

        def reused():
            store = os.path.join(base, "store-r")
            # history first: a third island exists, then it goes away (layout changes twice), an island is edited and restored
            put(r, files(["Extra"]))
            build(r, store)
            put(r, fs, drop=["src/islands/Extra.island.blood", "src/islands/Extra.bstro", "src/pages/extra.bstro"])
            t1 = build(r, store)
            p = os.path.join(r, "src/islands/Step.island.blood")
            orig = open(p).read()
            open(p, "w").write(orig + "\npub fn edited_by_conformance() -> u32 { 4242 }\n")
            build(r, store)
            open(p, "w").write(orig)
            t2 = build(r, store)
            res["r1"], res["r2"] = t1, t2
            ok = t1[0] == res["a"][0] and t2[0] == res["a"][0]
            return ok, "after layout change and revert: %s; after edit and revert: %s" % (
                "identical" if t1[0] == res["a"][0] else first_diff(res["a"], t1), "identical" if t2[0] == res["a"][0] else first_diff(res["a"], t2))
        if "a" in res:
            rec("a store reused after islands were added and removed, and an island edited and restored, gives the same dist tree",
                "both rebuilds equal the fresh build, file by file", reused)
        else:
            oks.append(False)
            record(AREA, "reused store", "", "", False, "the fresh builds failed: " + " | ".join(log), "", SUSPECT)

        def prebuilt_stale():
            # a store written by an older CLI (no layout record: the old shared databases) is not trusted
            store = os.path.join(base, "store-r")
            dbs = [x for x in os.listdir(os.path.join(store, "db")) if x.endswith("-isl")]
            marks = [os.path.join(store, "db", x, ".bs-layout") for x in dbs]
            for m in marks:
                if os.path.exists(m):
                    os.remove(m)
            t = build(r, store)
            return t[0] == res["a"][0] and len(marks) > 0 and all(os.path.exists(m) for m in marks), \
                "%d island database(s) without layout record, rebuilt: %s" % (len(marks), "identical" if t[0] == res["a"][0] else first_diff(res["a"], t))
        if "r1" in res:
            rec("an island database without a layout record (older CLI) is reset, not reused",
                "removed and rebuilt from empty: same tree, record written", prebuilt_stale)

        if all(oks) and not os.environ.get("CONF_KEEP"):
            shutil.rmtree(base, ignore_errors=True)


def suites():
    return [DeterminismSuite()]
