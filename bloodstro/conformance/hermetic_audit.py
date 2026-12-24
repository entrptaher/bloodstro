#!/usr/bin/env python3
"""Hermetic audit of the conformance suite (ZERO-GAPS #39 (d)): no area writes outside its run directory
(~/.cache/bs-conformance-runs/<CONF_RUN_ID>, see lib.py) except through a declared output.

Static part: every string literal in lib.py, run.py and areas/*.py that names a location outside the run directory
(/tmp, /var/tmp, /dev/shm, /home/..., ~...) must fall under a prefix of DECLARED below, which says what the location is:
  input   read only (sources, node_modules, tools)
  cache   persistent install cache an area fills once and reuses (npm installs, reused demo workspaces); never per run
  output  a declared output of the suite (results files, the CLI binaries run.sh refreshes)
or be listed in NOT_A_PATH (URL routes, sample text). A new literal fails the audit until it is declared here.

Dynamic part (--since <file>, manual only: agents editing area files at the same time would show up): files under the
conformance directory changed after <file> that are not declared outputs (run.py writes nothing else there).

run.py records the static part as one check of area `hermetic` in every run (ONLY= runs too).

  python3 conformance/hermetic_audit.py                 static audit, exit 1 on an undeclared location
  python3 conformance/hermetic_audit.py --since <file>  also the dynamic check
"""
import ast, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
DEV = "/home/ubuntu/dev"

DECLARED = [
    # inputs (read only)
    (DEV + "/astro-compare", "input", "Astro 7.5.3 reference: node_modules (twins link its entries, lib.link_node_modules), sources"),
    (DEV + "/bloodstro/islands/.venv/bin/python", "input", "Playwright driver (browser checks, BS_VISUAL=1 only)"),
    (DEV + "/bloodstro/islands/vendor/", "input", "vendored island scripts compared byte for byte"),
    (DEV + "/bloodstro/cli/fixtures/", "input", "CLI fixture islands"),
    (DEV + "/bloodstro/cli/out/seed", "input", "prebuilt seed (copied into a fixture store)"),
    (DEV + "/bloodstro/db", "input", "db sources (_db.py syncs them into its cache workspace)"),
    (DEV + "/bloodstro-demo", "input", "demo sources (synced into the demo caches below)"),
    (DEV + "/bloodstro", "input", "framework checkout (BLOODSTRO_HOME fallback; runs use the snapshot RUN_DIR/fw)"),
    (DEV + "/_work/bin/bsrun", "input", "slot wrapper"),
    (DEV, "input", "repository root (demo areas sync tracked files from it)"),
    ("~/.blood/bin", "input", "the Blood toolchain on PATH"),
    ("~/.npm/_npx/", "input", "esbuild from the npx cache"),
    ("~/.cache/ms-playwright", "input", "Chromium (browser checks only)"),
    ("~/.cache/bs-build/bin/tailwindcss", "input", "standalone tailwindcss binary"),
    # persistent caches (filled once, reused by every run; not per-run state)
    ("~/.cache/bs-build/fw-deps", "cache", "react/preact/vue/solid installs (build_frameworks, build_island_props)"),
    ("~/.cache/bs-build/astro-fw", "cache", "Astro + framework integrations twin install"),
    ("~/.cache/bs-build/astro-tw", "cache", "Astro + tailwind twin install"),
    ("~/.cache/bs-build/lcss", "cache", "lightningcss-cli install"),
    ("~/.cache/bs-platform/", "cache", "platform-agent installs: adapter/ecosystem node_modules, tailwind npm CLI, demo workspace"),
    ("~/.cache/bs-demo", "cache", "demo-agent's reused demo/twin workspaces ($BS_DEMO_WS)"),
    ("~/.cache/bs-compare", "cache", "compare-agent's workspace (scripts/compare/build.sh)"),
    ("~/.cache/bs-perf/brout", "input", "perf-agent's precompressed output (read only)"),
    ("~/.cache/bs-db", "cache", "db-agent's workspace, bsdb binary, private PostgreSQL/Redis/sqld"),
    ("~/.cache/bloodstro/seed", "input", "per-user seed copy"),
    # outputs
    ("~/.cache/bs-conformance-runs", "output", "the run directories themselves (lib.RUN_ROOT)"),
]

NOT_A_PATH = {
    ("urls.py", "/tmp"): "a redirect route of the fixture site",
    ("content_highlight.py", "ls -la && cd /tmp"): "sample shell code that gets highlighted",
    ("build_ecosystem.py", "~partytown"): "the partytown URL prefix (/~partytown/) in expected HTML",
    ("security.py", "/home/"): "a string the response must not contain (path leak check)",
}

# conformance-dir files run.py / run.sh may write (dynamic check)
OUTPUTS = ["RESULTS.md", "FAILURES.md", "out/", "__pycache__/", "areas/__pycache__/"]

OUTSIDE = ("/tmp", "/var/tmp", "/dev/shm", "/home/", "/root", "~", HOME)


def _norm(p):
    return p.replace(HOME, "~", 1) if p.startswith(HOME) else p


def declared(p):
    p = _norm(p)
    for pref, kind, why in DECLARED:
        if p == pref or p.startswith(pref.rstrip("/") + "/") or (pref.endswith("/") and p.startswith(pref)):
            return kind, why
    return None


def literals(path):
    tree = ast.parse(open(path).read(), path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            v = node.value
            if v.startswith(OUTSIDE) and "\n" not in v:
                yield node.lineno, v
        elif isinstance(node, ast.JoinedStr):
            for part in node.values:
                if isinstance(part, ast.Constant) and isinstance(part.value, str) and part.value.startswith(OUTSIDE):
                    yield node.lineno, part.value


def static_audit():
    files = [os.path.join(HERE, "lib.py"), os.path.join(HERE, "run.py")]
    files += sorted(os.path.join(HERE, "areas", f) for f in os.listdir(os.path.join(HERE, "areas")) if f.endswith(".py"))
    bad, n = [], 0
    for f in files:
        base = os.path.basename(f)
        for line, v in literals(f):
            if v in ("~", HOME):          # expanduser("~") itself: the join that follows is checked separately
                continue
            n += 1
            if (base, v) in NOT_A_PATH or declared(v):
                continue
            bad.append("%s:%d: %r is outside the run directory and not declared in hermetic_audit.DECLARED" % (base, line, v))
    return n, bad


def dynamic_audit(since):
    t = os.path.getmtime(since)
    bad = []
    for root, dirs, fs in os.walk(HERE):
        for f in fs:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, HERE)
            try:
                if os.path.getmtime(p) <= t:
                    continue
            except OSError:
                continue
            if any(rel == o or rel.startswith(o) for o in OUTPUTS if o.endswith("/")) or rel in OUTPUTS:
                continue
            bad.append("conformance/%s changed during the run and is not a declared output" % rel)
    return bad


if __name__ == "__main__":
    n, bad = static_audit()
    if "--since" in sys.argv:
        bad += dynamic_audit(sys.argv[sys.argv.index("--since") + 1])
    for b in bad:
        print("FAIL " + b)
    print("hermetic audit: %d outside-run literals checked, %d undeclared" % (n, len(bad)))
    sys.exit(1 if bad else 0)
