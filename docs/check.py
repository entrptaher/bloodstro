#!/usr/bin/env python3
"""Extracts every fenced snippet from docs/**/*.md and README.md and executes it.

Fence info string: ```LANG key=value flag ...   (parsed with shlex)

Project snippets (any LANG with file=PATH): written into a temp project made by `bloodstro new`,
grouped by group=NAME (default: one project per snippet). Then, per group:
  default            `bloodstro check` must succeed
  build              `bloodstro build` must succeed
  fails="TEXT"       `bloodstro check` (with `build`: `bloodstro build`) must FAIL, output containing TEXT
  an `expect` fence  `bloodstro build` + the expectations below (group=NAME or the preceding group)
`expect` fence format (blank line between entries):
    EXISTS dist/_bs/*.wasm          a glob that must match
    FILE dist/index.html            then lines  contains: TEXT | lacks: TEXT
    GET /path                       then lines  status: N | header: Name: value | contains: TEXT | lacks: TEXT
`from=docs/relative/path` on a file= fence copies that file instead of the fence body (binary fixtures).
Shell snippets (sh): `sh run` executes with bash -e in an empty temp dir, `sh run in=project`
inside a fresh `bloodstro new` project. `bloodstro` and `blood` are on PATH.
Output-only fences (text, console, tree, html, css, json without file=) are counted as `listing`
and never executed. Any fence in an executable language without file=/run is a failure.
"""
import os, re, shlex, subprocess, sys, tempfile, shutil, time, signal, urllib.request, urllib.error, glob

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(ROOT)
FW = os.path.join(REPO, "bloodstro")
BIN = os.environ.get("BLOODSTRO", os.path.join(FW, "cli/out/bloodstro"))
PORT = int(os.environ.get("DOCS_PORT", "4431"))
os.makedirs(os.path.expanduser("~/.cache/bloodstro-docs"), exist_ok=True)
WORK = tempfile.mkdtemp(prefix="work-", dir=os.path.expanduser("~/.cache/bloodstro-docs"))
ENV = dict(os.environ)
# The toolchain package.lock pins wins; ~/.blood/bin is the fallback, so another default Blood version
# cannot shadow it.
_PINNED = os.path.expanduser("~/.blood/toolchains/v0.0.19")
_BLOOD_BIN = _PINNED if os.path.isfile(os.path.join(_PINNED, "blood")) else os.path.expanduser("~/.blood/bin")
ENV["PATH"] = _BLOOD_BIN + ":" + os.path.dirname(BIN) + ":" + ENV["PATH"] + ":/usr/sbin:/sbin"
# A blood store accepts only the first --store-branch (= project path) that used it (store branch lock),
# so every snippet runs in the same project directory PROJ with a store reserved for it.
PROJ = os.environ.get("DOCS_PROJECT", os.path.expanduser("~/.cache/bloodstro-docs/project"))
ENV["BLOODSTRO_STORE"] = os.environ.get("BLOODSTRO_STORE", os.path.expanduser("~/.cache/bloodstro-docs/store"))
ENV["BLOODSTRO_HOME"] = FW
# /tmp is a small shared tmpfs with a per-user quota here; keep all snippet temp files on disk
ENV["TMPDIR"] = os.path.expanduser("~/.cache/bloodstro-docs/tmp")
os.makedirs(ENV["TMPDIR"], exist_ok=True)
SHIM = os.path.join(WORK, "bin"); os.makedirs(SHIM)
# every build runs niced (the machine is shared); snippets and the checker both go through this shim
with open(os.path.join(SHIM, "bloodstro"), "w") as f: f.write('#!/bin/sh\nexec nice -n 10 "%s" "$@"\n' % BIN)
os.chmod(os.path.join(SHIM, "bloodstro"), 0o755)
REAL_BIN, BIN = BIN, os.path.join(SHIM, "bloodstro")
ENV["PATH"] = SHIM + ":" + ENV["PATH"]
# docker snippets: use `sudo -n docker` when the user cannot reach the docker socket directly
if shutil.which("docker") is None:
    with open(os.path.join(SHIM, "docker"), "w") as f: f.write('#!/bin/sh\necho "docker is not installed" >&2\nexit 127\n')
    os.chmod(os.path.join(SHIM, "docker"), 0o755)
elif subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
    with open(os.path.join(SHIM, "docker"), "w") as f: f.write('#!/bin/sh\nexec sudo -n docker "$@"\n')
    os.chmod(os.path.join(SHIM, "docker"), 0o755)
# bound any snippet curl so a hung dev server fails fast instead of hanging the run
CURL_REAL = shutil.which("curl") or "/usr/bin/curl"
with open(os.path.join(SHIM, "curl"), "w") as f: f.write('#!/bin/sh\nexec "%s" --max-time "${DOCS_CURL_TIMEOUT:-20}" "$@"\n' % CURL_REAL)
os.chmod(os.path.join(SHIM, "curl"), 0o755)

LISTING = {"text", "txt", "console", "tree", "output", "html", "css", "json", "xml", "diff", "yaml", "toml", "js", "ts", "nginx", "dockerfile", "ini", "make"}


def parse(path):
    out = []
    lines = open(path, encoding="utf-8").read().split("\n")
    i = 0
    while i < len(lines):
        m = re.match(r"^```(\S*)\s*(.*)$", lines[i])
        if m and (m.group(1) or m.group(2)):
            lang, rest = m.group(1), m.group(2)
            start = i + 1
            j = start
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            attrs, flags = {}, set()
            for tok in shlex.split(rest):
                if "=" in tok:
                    k, v = tok.split("=", 1); attrs[k] = v
                else:
                    flags.add(tok)
            out.append(dict(page=path, line=i + 1, lang=lang, attrs=attrs, flags=flags, body="\n".join(lines[start:j]) + "\n"))
            i = j + 1
        elif m:
            # bare opening fence
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append(dict(page=path, line=i + 1, lang="", attrs={}, flags=set(), body="\n".join(lines[i + 1:j]) + "\n"))
            i = j + 1
        else:
            i += 1
    return out


def kill_group(p):
    try: os.killpg(p.pid, signal.SIGKILL)
    except Exception: pass


def run(cmd, cwd, timeout=600, shell=False):
    # Output goes to a file (not a pipe) so background grandchildren holding fds open cannot hang us,
    # and each command gets its own process group so we can kill every child on timeout or exit.
    with tempfile.TemporaryFile(mode="w+t", dir=WORK) as tf:
        p = subprocess.Popen(cmd, cwd=cwd, env=ENV, shell=shell, stdout=tf, stderr=subprocess.STDOUT,
                             text=True, executable="/bin/bash" if shell else None, start_new_session=True)
        timed_out = False
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_group(p)
            p.wait()
        kill_group(p)
        tf.seek(0)
        out = tf.read()
    return (124 if timed_out else p.returncode), out


def refetch_pkgs(cwd):
    # Concurrent jobs on a shared machine can prune ~/.cache/blood/pkgs mid-run; refetch from lockfiles.
    dirs = [cwd] + sorted(glob.glob(os.path.join(cwd, "*")))
    for d in dirs[:6]:
        if os.path.isfile(os.path.join(d, "package.lock")):
            run(["blood", "pkg", "fetch"], d, timeout=180)


def retry_store(cmd, cwd):
    for _ in range(5):
        rc, out = run(cmd, cwd)
        if rc != 0 and "superseded by a newer owner" in out:
            time.sleep(4); continue
        if rc != 0 and "cannot read safe package tree" in out:
            refetch_pkgs(cwd)
            time.sleep(3); continue
        return rc, out
    return rc, out


def http(method, path):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (PORT, path), method=method)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    op = urllib.request.build_opener(NoRedirect)
    try:
        r = op.open(req, timeout=10)
    except urllib.error.HTTPError as e:
        r = e
    return r.status if hasattr(r, "status") else r.code, {k.lower(): v for k, v in r.headers.items()}, r.read().decode("utf-8", "replace")


def check_expect(body, root, errs):
    entries = [e for e in re.split(r"\n\s*\n", body.strip()) if e.strip()]
    needs_server = any(e.lstrip().startswith("GET ") for e in entries)
    srv = None
    try:
        if needs_server:
            srv = subprocess.Popen([BIN, "preview", "--port", str(PORT)], cwd=root, env=ENV, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
            for _ in range(100):
                if srv.poll() is not None: break
                try:
                    http("GET", "/"); break
                except Exception:
                    time.sleep(0.1)
        for e in entries:
            ls = [l for l in e.strip().split("\n")]
            head = ls[0].strip()
            if head.startswith("EXISTS "):
                if not glob.glob(os.path.join(root, head[7:].strip())): errs.append("no file matches " + head[7:])
                continue
            if head.startswith("FILE "):
                p = os.path.join(root, head[5:].strip())
                if not os.path.exists(p):
                    errs.append("missing file " + head[5:]); continue
                text = open(p, encoding="utf-8", errors="replace").read()
                st, hd = 200, {}
            else:
                method, path = head.split(None, 1)
                try:
                    st, hd, text = http(method, path.strip())
                except Exception as ex:
                    errs.append("%s: request failed: %s" % (head, ex)); continue
            for l in ls[1:]:
                k, _, v = l.strip().partition(": ")
                if k == "status" and str(st) != v.strip(): errs.append("%s: status %s, want %s" % (head, st, v))
                elif k == "header":
                    hn, _, hv = v.partition(": ")
                    hn = hn.rstrip(":")   # `header: Name` alone checks presence
                    if hd.get(hn.lower()) is None or hv not in hd[hn.lower()]:
                        errs.append("%s: header %s is %r, want %r" % (head, hn, hd.get(hn.lower()), hv))
                elif k == "contains" and v not in text: errs.append("%s: body lacks %r (got %r)" % (head, v, text[:200]))
                elif k == "lacks" and v in text: errs.append("%s: body has %r" % (head, v))
                elif k not in ("status", "header", "contains", "lacks"): errs.append("bad expect line " + l)
    finally:
        if srv:
            try: os.killpg(srv.pid, signal.SIGTERM)
            except Exception: pass
            time.sleep(0.3)
            try: os.killpg(srv.pid, signal.SIGKILL)
            except Exception: pass


counter = [0]


def fresh_project():
    """Empties PROJ (the store branch is tied to the path, not to its contents) and runs `bloodstro new`."""
    os.makedirs(PROJ, exist_ok=True)
    for n in os.listdir(PROJ):
        p = os.path.join(PROJ, n)
        shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p)
    rc, out = run([BIN, "new", PROJ], WORK)
    return PROJ if rc == 0 else None


def run_group(name, blocks):
    """Returns (ok, message)."""
    root = fresh_project()
    if root is None: return False, "bloodstro new failed"
    errs = []
    expects = [b for b in blocks if b["lang"] == "expect"]
    fails = [b["attrs"]["fails"] for b in blocks if "fails" in b["attrs"]]
    build = any("build" in b["flags"] for b in blocks) or bool(expects)
    for b in blocks:
        if "delete" in b["attrs"]:
            p = os.path.join(root, b["attrs"]["delete"])
            if os.path.exists(p): os.remove(p)
        if b["lang"] != "expect" and "file" in b["attrs"]:
            p = os.path.join(root, b["attrs"]["file"])
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if "from" in b["attrs"]:   # binary fixture shipped with the docs (e.g. an image)
                shutil.copyfile(os.path.join(ROOT, b["attrs"]["from"]), p)
            else:
                open(p, "w", encoding="utf-8").write(b["body"])
    if fails:
        verb = "build" if build else "check"
        rc, out = retry_store([BIN, verb], root)
        if rc == 0: return False, "expected `bloodstro %s` to fail but it passed" % verb
        for f in fails:
            if f not in out: errs.append("failure output lacks %r:\n%s" % (f, out[-600:]))
    elif build:
        rc, out = retry_store([BIN, "build"], root)
        if rc != 0: return False, "bloodstro build failed:\n" + out[-1500:]
        for b in expects: check_expect(b["body"], root, errs)
    else:
        rc, out = retry_store([BIN, "check"], root)
        if rc != 0: return False, "bloodstro check failed:\n" + out[-1500:]
    return (not errs), "\n".join(errs)


def run_sh(b):
    if "in" in b["attrs"] and b["attrs"]["in"] == "project":
        cwd = fresh_project()
        if cwd is None: return False, "bloodstro new failed"
    else:
        cwd = tempfile.mkdtemp(dir=WORK)
    for attempt in range(4):
        rc, out = run(["bash", "-ex" if os.environ.get("DOCS_DEBUG") else "-e", "-c", b["body"]], cwd, timeout=int(os.environ.get("DOCS_SH_TIMEOUT", "300")), shell=False)
        if rc == 0 or "cannot read safe package tree" not in out or attempt == 3:
            break
        refetch_pkgs(cwd)
        time.sleep(3)
    if rc != 0: return False, "exit %d:\n%s" % (rc, out[-1500:])
    for need in b["attrs"].get("prints", "").split("|"):
        if need and need not in out: return False, "output lacks %r:\n%s" % (need, out[-600:])
    return True, ""


def main():
    pages = sorted(glob.glob(os.path.join(ROOT, "**/*.md"), recursive=True)) + [os.path.join(FW, "README.md")]
    only = sys.argv[1] if len(sys.argv) > 1 else None
    blocks = []
    for p in pages:
        if os.path.exists(p): blocks += parse(p)
    results = []  # (label, ok, msg)
    def record(label, st, msg):
        results.append((label, st, msg))
        if st != "listing": print(("ok   " if st == "ok" else "FAIL ") + label + ("\n" + msg if msg else ""), flush=True)
    groups, last_key = {}, None
    for b in blocks:
        rel = os.path.relpath(b["page"], REPO)
        label = "%s:%d" % (rel, b["line"])
        b["label"] = label
        lang = b["lang"]
        if lang == "" :
            record(label, "FAIL", "fence without a language (use text for listings)"); continue
        if lang in ("sh", "bash"):
            if "run" in b["flags"]:
                if only and only not in label: continue
                ok, msg = run_sh(b); record(label, "ok" if ok else "FAIL", msg)
            else:
                record(label, "FAIL", "sh snippet without `run`")
            continue
        if lang in LISTING and "file" not in b["attrs"] and lang != "expect":
            record(label, "listing", ""); continue
        if lang == "expect" or "file" in b["attrs"]:
            g = b["attrs"].get("group")
            if g is not None:
                key = (b["page"], g)
            elif lang == "expect" and last_key and last_key[0] == b["page"]:
                key = last_key
            else:
                key = (b["page"], "_" + label)
            groups.setdefault(key, []).append(b)
            last_key = key
            continue
        record(label, "FAIL", "snippet in `%s` has no file=/run attribute" % lang)
    # run project groups after all shell snippets have executed
    for key, bl in groups.items():
        label = bl[0]["label"]
        if only and only not in label and not any(only in b["label"] for b in bl): continue
        try:
            ok, msg = run_group(key[1], bl)
        except subprocess.TimeoutExpired:
            ok, msg = False, "timeout"
        results.append((label, "ok" if ok else "FAIL", msg))
        print(("ok   " if ok else "FAIL ") + label + ("\n" + msg if msg else ""), flush=True)
    n_ok = sum(1 for r in results if r[1] == "ok")
    n_fail = [r for r in results if r[1] == "FAIL"]
    n_list = sum(1 for r in results if r[1] == "listing")
    print()
    for r in n_fail: print("FAILED %s\n%s" % (r[0], r[2]))
    print("snippets executed ok: %d, failed: %d, listings (not executable): %d" % (n_ok, len(n_fail), n_list))
    shutil.rmtree(WORK, ignore_errors=True)
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
