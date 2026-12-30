"""Build/dev: plain text edits in `bloodstro dev` read static markup from `<cacheDir>/gen/strings/*.txt`
(U+0001-separated) loaded once per worker via `--strings <dir>` instead of compiling them into the Blood binary:
strings-only edits skip `blood build`, still swap the worker and emit an SSE `build` event, dynamic expressions/props
and HTML escaping are unchanged, running a worker without `--strings` never crashes, and `<style>` edits keep the
CSS HMR build-id fast path. Browser checks (Chromium, full page reload on text edits) need `BS_VISUAL=1`."""
import hashlib
import json
import re
import socket
import subprocess
import threading
import time
import urllib.request

from lib import *
import lib

SUSPECT = "cli/src/gen.blood (strings files), cli/src/dev.blood (gen_signature, start_generation), rt/src/devstr.blood"
D = "docs.astro.build/en/reference/cli-reference/#astro-dev (text edits update dev HTML and reload without recompiling)"

BADGE = '<span class="badge">{props.label}</span>'

FILES = {
    "src/components/Badge.bstro": "---\nstruct Props { pub label: str }\n---\n" + BADGE + "\n",
    "src/pages/index.bstro":
        "---\nexport prerender = false\n"
        "import Badge from \"../components/Badge.bstro\"\n"
        "let count: u64 = 7\n"
        "let who: str = \"Ada\"\n"
        "let raw_html: str = \"<b>&\\\"x\\\"</b>\"\n"
        "---\n"
        "<html><head><title>FastEdit</title></head><body><main>"
        "<h1>Initial heading</h1>"
        "<p id=\"esc\">Fish &amp; Chips \"fresh\" 'single' &lt;tag&gt; &nbsp; café ☃</p>"
        "<p id=\"dyn\">{count * 3}-{who}</p>"
        "<p id=\"dynesc\">{raw_html}</p>"
        "<a id=\"lnk\" href=\"/x?a=1&amp;b=2\" title=\"A &amp; B &quot;C&quot;\">Link &amp; More</a>"
        "<Badge label=\"Badge &amp; Co\" />"
        "<p id=\"tail\">Tail text start</p>"
        "</main><style>h1 { color: rgb(10, 20, 30); }</style></body></html>\n",
}


class SSE:
    """EventSource-like client for `/_bs/dev` (reconnects like the browser's EventSource after `retry: 250`)."""

    def __init__(self, port):
        self.port = port
        self.events = []
        self.stop = False
        self.t = threading.Thread(target=self.loop, daemon=True)
        self.t.start()

    def loop(self):
        while not self.stop:
            try:
                sock = socket.create_connection(("127.0.0.1", self.port), timeout=2)
                sock.sendall(("GET /_bs/dev HTTP/1.1\r\nHost: localhost:%d\r\nAccept: text/event-stream\r\n\r\n" % self.port).encode())
            except OSError:
                time.sleep(0.1)
                continue
            buf = b""
            sock.settimeout(0.2)
            while not self.stop:
                try:
                    d = sock.recv(4096)
                    if not d:
                        break
                    buf += d
                except socket.timeout:
                    continue
                except OSError:
                    break
                norm = buf.replace(b"\r\n", b"\n")
                while b"\n\n" in norm:
                    blk, _, rest = norm.partition(b"\n\n")
                    norm = rest
                    buf = rest
                    name, data = "message", ""
                    for ln in blk.decode("utf-8", "replace").split("\n"):
                        if ln.startswith("event:"):
                            name = ln[6:].strip()
                        elif ln.startswith("data:"):
                            data += ln[5:].strip()
                    self.events.append((time.monotonic(), name, data))
            try:
                sock.close()
            except OSError:
                pass
            time.sleep(0.15)

    def close(self):
        self.stop = True
        self.t.join(timeout=2)

    def wait_change(self, old_id, timeout):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            for ev in list(self.events):
                if ev[1] == "build" and ev[2] and ev[2] != old_id:
                    return ev
            time.sleep(0.02)
        return None


def poll(fn, timeout):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        try:
            if fn():
                return time.monotonic() - t0
        except Exception:
            pass
        time.sleep(0.05)
    return None


def write_rel(s, rel, text):
    with open(os.path.join(s.dir, rel), "w") as f:
        f.write(text)


def edit_index(s, a, b):
    p = os.path.join(s.dir, "src/pages/index.bstro")
    src = open(p).read()
    if a not in src:
        raise RuntimeError("edit pattern missing from index.bstro: %r" % a)
    write_rel(s, "src/pages/index.bstro", src.replace(a, b, 1))


def sse_build_id(s):
    m = re.search(r"(?m)^data:\s*(\S+)\s*$", s.get("/_bs/dev").text)
    return m.group(1) if m else ""


def dyn_ok(html):
    return re.search(r'id="dyn"[^>]*>21-Ada<', html) is not None


def h1_is(html, text):
    return re.search(r"<h1[^>]*>%s</h1>" % re.escape(text), html) is not None


def tail_is(html, text):
    return re.search(r'<p id="tail"[^>]*>%s</p>' % re.escape(text), html) is not None


def main_inner(html):
    m = re.search(r"<main[^>]*>(.*?)</main>", html, flags=re.S)
    return m.group(1) if m else ""


def el_inner(html, eid):
    m = re.search(r'<p id="%s"[^>]*>(.*?)</p>' % eid, html, flags=re.S)
    return m.group(1) if m else None


def badge_inner(html):
    m = re.search(r'<span class="badge"[^>]*>(.*?)</span>', html, flags=re.S)
    return m.group(1) if m else None


def http_get(port, path="/", timeout=5):
    with urllib.request.urlopen("http://localhost:%d%s" % (port, path), timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


def suites():
    s = Site("build-dev-fastedit", FILES, output="server", mode="dev")

    def gen_only():
        s.generate()
        s.build_ok = True
        return True

    s.build = gen_only
    su = Suite(s, "build_dev_fastedit", SUSPECT)
    state = {}
    page_rel = "src/pages/index.bstro"

    def log_text(s):
        p = os.path.join(s.dir, "server.log")
        return open(p).read() if os.path.exists(p) else ""

    SKIP_LINE = "generated sources unchanged: blood build skipped"
    cache_rel = os.path.join(".bloodstro", "gen")
    strs_rel = os.path.join(cache_rel, "strings")

    def initial(s):
        dt = poll(lambda: s.get("/").status == 200 and "Initial heading" in s.get("/").text, 180)
        html = s.get("/").text
        sdir = os.path.join(s.dir, strs_rel)
        txts = [f for f in os.listdir(sdir) if f.endswith(".txt")] if os.path.isdir(sdir) else []
        found = ""
        for f in txts:
            body = open(os.path.join(sdir, f)).read()
            if "Initial heading" in body:
                found = body
        ok = (dt is not None and dyn_ok(html) and 'Fish' in html
              and found.count("\u0001") >= 2 and "Tail text start" in found
              and el_inner(html, "dynesc") is not None and "&lt;b&gt;" in el_inner(html, "dynesc")
              and "<b>" not in el_inner(html, "dynesc"))
        state["html0"] = html
        state["esc0"] = el_inner(html, "esc")
        state["badge0"] = badge_inner(html)
        state["binp"] = os.path.join(s.dir, ".bloodstro", "bin", "dev-last")
        return ok, "initial served in %s s; strings files=%r; dynesc=%r; found U+0001 chunks=%d" % (
            round(dt, 3) if dt is not None else None, txts, el_inner(html, "dynesc"), found.count("\u0001") if found else 0)
    su.t("dev initial render has dynamic values, props and U+0001 strings files", D,
         "200, 21-Ada, escaped expr, gen/strings/*.txt with U+0001", initial)

    def text_edit_sse_reuse(s):
        sse = SSE(s.port)
        try:
            poll(lambda: sse.events or None, 10)
            id0 = sse.events[-1][2] if sse.events else sse_build_id(s)
            logp = os.path.join(s.dir, "server.log")
            skip0 = log_text(s).count(SKIP_LINE)
            binp = state["binp"]
            sha0 = hashlib.sha256(open(binp, "rb").read()).hexdigest()
            lockp = os.path.join(s.dir, cache_rel, "package.lock")
            lock0 = open(lockp, "rb").read() if os.path.exists(lockp) else None

            t0 = time.monotonic()
            edit_index(s, "<h1>Initial heading</h1>", "<h1>Alpha edited heading</h1>")
            dt = poll(lambda: "Alpha edited heading" in s.get("/").text, 40)
            ev = sse.wait_change(id0, 30)
            time.sleep(0.3)
            skip1 = log_text(s).count(SKIP_LINE)
            sha1 = hashlib.sha256(open(binp, "rb").read()).hexdigest()
            lock1 = open(lockp, "rb").read() if os.path.exists(lockp) else None
            poll(lambda: ev is not None and sse_build_id(s) == ev[2], 5)
            cur_id = sse_build_id(s)
            ok = (dt is not None and dt < 10 and ev is not None and ev[2] != id0 and ev[2] == cur_id
                  and skip1 > skip0 and sha0 == sha1 and lock0 == lock1 and lock0 is not None)
            state["edit1_s"] = round(dt, 4) if dt is not None else None
            return ok, ("edit->content %.4f s; SSE build id %r -> %r (current %r); blood build skipped %d -> %d; "
                        "binary sha unchanged=%s; package.lock unchanged=%s" % (
                            dt if dt is not None else -1, id0, ev[2] if ev else None, cur_id, skip0, skip1,
                            sha0 == sha1, lock0 == lock1))
        finally:
            sse.close()
    su.t("plain text edit updates HTML, emits SSE build event and skips blood build", D,
         "new HTML, SSE build event with new id, 'blood build skipped', binary and lockfile unchanged", text_edit_sse_reuse)

    def strings_outside_package(s):
        gen_dir = os.path.join(s.dir, cache_rel)
        site_dir = os.path.join(gen_dir, "site")
        sdir = os.path.join(gen_dir, "strings")
        bad_site = []
        for root, dirs, fs in os.walk(site_dir):
            for d in dirs:
                if d == "strings":
                    bad_site.append(os.path.join(root, d))
            for f in fs:
                if f.endswith(".txt") or f == "bs_strs.blood":
                    bad_site.append(os.path.join(root, f))
        lock = open(os.path.join(gen_dir, "package.lock")).read()
        ws = open(os.path.join(gen_dir, "workspace.blood")).read()
        members = re.findall(r'"([^"]+)"', ws)
        legacy = os.path.join(s.dir, ".bloodstro", "strings")
        txt_bodies = [open(os.path.join(sdir, f)).read() for f in os.listdir(sdir) if f.endswith(".txt")]
        ok = (os.path.isdir(sdir) and not bad_site and ".txt" not in lock and "strings/" not in lock
              and "strings" not in members and not os.path.exists(legacy)
              and any("Alpha edited heading" in t and "\u0001" in t for t in txt_bodies))
        return ok, ("strings dir=%s; files in gen/site pollution=%r; package.lock has .txt=%s strings/=%s; "
                    "workspace members naming strings=%r; legacy cacheDir/strings exists=%s" % (
                        os.path.isdir(sdir), bad_site, ".txt" in lock, "strings/" in lock,
                        [m for m in members if "strings" in m], os.path.exists(legacy)))
    su.t("strings dir stays outside Blood package, package.lock and staging", D,
         "gen/strings outside gen/site; no .txt/bs_strs.blood in site/; clean lockfile and workspace", strings_outside_package)

    def repeated_edits_alignment(s):
        skip0 = log_text(s).count(SKIP_LINE)
        def aligned(html):
            return (h1_is(html, "Gamma heading") and tail_is(html, "Tail edited omega")
                    and dyn_ok(html) and badge_inner(html) == state["badge0"]
                    and el_inner(html, "esc") == state["esc0"] and state["esc0"] is not None)
        edit_index(s, "<p id=\"tail\">Tail text start</p>", "<p id=\"tail\">Tail edited omega</p>")
        t1 = poll(lambda: tail_is(s.get("/").text, "Tail edited omega"), 40)
        edit_index(s, "<h1>Alpha edited heading</h1>", "<h1>Gamma heading</h1>")
        streak = []

        def stable_aligned():
            body = s.get("/").text
            if aligned(body):
                streak.append(body)
            else:
                streak.clear()
            return len(streak) >= 2
        t2 = poll(stable_aligned, 40)
        html = streak[-1] if streak else ""
        skip1 = log_text(s).count(SKIP_LINE)
        ok = (t1 is not None and t2 is not None and skip1 >= skip0 + 2 and aligned(html))
        return ok, ("tail %s h1 %s skipped %d->%d (%s) h1=%s tail=%s dyn=%s badge=%s esc=%s html_tail=%r" % (
            round(t1, 3) if t1 is not None else None, round(t2, 3) if t2 is not None else None, skip0, skip1,
            skip1 >= skip0 + 2, h1_is(html, "Gamma heading"), tail_is(html, "Tail edited omega"), dyn_ok(html),
            badge_inner(html) == state["badge0"], el_inner(html, "esc") == state["esc0"], html[-220:]))
    su.t("repeated text edits keep chunk indices, dynamic holes and props aligned", D,
         "tail and heading edited separately; 21-Ada, badge and escaped text unchanged", repeated_edits_alignment)

    def escaping_matches_baseline(s):
        cur_html = s.get("/").text
        cur_main = main_inner(cur_html)
        esc = el_inner(cur_html, "esc")
        esc_ok = bool(esc and "<tag>" not in esc and "café" in esc and esc == el_inner(s.get("/").text, "esc"))
        base_bin = os.environ.get("BS_BASELINE_BIN", "")
        if base_bin and os.path.isfile(base_bin) and os.access(base_bin, os.X_OK):
            bdir = os.path.join(lib.TMP, "fastedit-baseline-site")
            shutil.rmtree(bdir, ignore_errors=True)
            os.makedirs(bdir)
            shutil.copytree(os.path.join(s.dir, "src"), os.path.join(bdir, "src"))
            shutil.copy2(os.path.join(s.dir, "bloodstro.config.blood"), os.path.join(bdir, "bloodstro.config.blood"))
            bsock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            bsock.bind(("127.0.0.1", 0))
            bport = bsock.getsockname()[1]
            bsock.close()
            logf = open(os.path.join(bdir, "dev.log"), "w")
            proc = subprocess.Popen([base_bin, "dev", "--port", str(bport), "--ignore-lock"], cwd=bdir,
                                    env=dict(lib.ENV), stdout=logf, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                def ready():
                    st, body = http_get(bport)
                    m = main_inner(body)
                    return m and h1_is(m, "Gamma heading")
                dt = poll(ready, 180)
                base_main = main_inner(http_get(bport)[1]) if dt is not None else ""
                ok = dt is not None and esc_ok and cur_main == base_main and bool(cur_main)
                diffpos = next((i for i in range(min(len(cur_main), len(base_main)))
                                if cur_main[i] != base_main[i]), min(len(cur_main), len(base_main)))
                return ok, ("len %d vs %d identical=%s first diff at %d: cur=%r base=%r esc_ok=%s" % (
                    len(cur_main), len(base_main), cur_main == base_main, diffpos,
                    cur_main[max(0, diffpos - 30):diffpos + 40], base_main[max(0, diffpos - 30):diffpos + 40], esc_ok))
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except OSError:
                    pass
                try:
                    proc.wait(5)
                except Exception:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except OSError:
                        pass
                lib.kill_leftovers(bport, bdir)
                logf.close()
                shutil.rmtree(bdir, ignore_errors=True)
        # fallback when no baseline binary is supplied: prod static build of the same fixture
        pdir = os.path.join(lib.TMP, "fastedit-prod-site")
        shutil.rmtree(pdir, ignore_errors=True)
        shutil.copytree(s.dir, pdir, ignore=shutil.ignore_patterns(".bloodstro", "server.log"))
        # The copied dev config sets .Server. Ask for static output so the page
        # is prerendered at dist/index.html instead of dist/client/index.html.
        prod_src = open(os.path.join(pdir, page_rel)).read().replace("export prerender = false\n", "")
        write_rel_to(pdir, page_rel, prod_src)
        r = subprocess.run([lib.BIN, "build", "--output", "static"], cwd=pdir, env=dict(lib.ENV), capture_output=True, text=True, timeout=600)
        prod_html = open(os.path.join(pdir, "dist", "index.html")).read() if r.returncode == 0 else ""
        prod_main = main_inner(prod_html)
        shutil.rmtree(pdir, ignore_errors=True)
        return r.returncode == 0 and esc_ok and cur_main == prod_main and bool(cur_main), (
            "baseline binary env unset; compared with prod static build: identical=%s esc_ok=%s" % (cur_main == prod_main, esc_ok))
    su.t("markup and HTML escaping identical to pre-change binary", D,
         "byte-identical <main> from pre-change dev binary on same sources; escaped entities preserved",
         escaping_matches_baseline)

    def without_strings_ok(s):
        binp = state["binp"]
        sdir = os.path.join(s.dir, strs_rel)
        client = os.path.join(s.dir, ".bloodstro", "assets")

        def direct_worker(extra):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", 0))
            sock.listen(64)
            port = sock.getsockname()[1]
            fd = sock.fileno()
            cmd = [binp, "--dev", "--port", str(port), "--build-id", "manual", "--client", client,
                   "--worker", str(os.getpid()), "--listen-fd", str(fd)] + extra
            proc = subprocess.Popen(cmd, cwd=s.dir, env=dict(lib.ENV, BLOODSTRO_MODE="development"),
                                    pass_fds=(fd,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    start_new_session=True)
            sock.close()
            try:
                dt = poll(lambda: http_get(port)[0] == 200, 25)
                st, body = http_get(port) if dt is not None else (0, "")
                return dt is not None, st, body, proc.poll() is None
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                proc.wait(5)
                lib.kill_leftovers(port, s.dir)

        r1 = direct_worker(["--strings", sdir])
        r2 = direct_worker([])
        r3 = direct_worker(["--strings", os.path.join(s.dir, ".bloodstro", "no-such-strings-dir")])
        ok = (r1[0] and h1_is(r1[2], "Gamma heading") and dyn_ok(r1[2])
              and r2[0] and "21Ada" in r2[2] and "Badge" in r2[2] and r2[3]
              and r3[0] and "21Ada" in r3[2] and "Badge" in r3[2] and r3[3])
        return ok, ("with --strings: status %d static+dyn=%s; without --strings: status %d dyn+props=%s alive=%s; "
                    "missing --strings dir: status %d dyn+props=%s alive=%s" % (
                        r1[1], h1_is(r1[2], "Gamma heading"), r2[1], "21Ada" in r2[2] and "Badge" in r2[2], r2[3],
                        r3[1], "21Ada" in r3[2] and "Badge" in r3[2], r3[3]))
    su.t("worker without --strings or missing strings dir answers 200 without crashing", D,
         "200 with dynamic values, no trap/crash; with --strings renders full static markup", without_strings_ok)

    def style_fast_path(s):
        id0 = sse_build_id(s)
        wlogp = os.path.join(s.dir, ".bloodstro/dev-server.log")
        edit_index(s, "rgb(10, 20, 30)", "rgb(200, 100, 50)")

        def css_ready():
            wlog = open(wlogp).read() if os.path.exists(wlogp) else ""
            ready_ids = [r for r in re.findall(r"bloodstro dev worker ready (\S+\.css)", wlog) if r != id0]
            if not ready_ids:
                return None
            cur = sse_build_id(s)
            if cur == ready_ids[-1]:
                found.append(cur)
                return cur
            return None
        found = []
        poll(lambda: css_ready(), 60)
        bid = found[-1] if found else sse_build_id(s)

        def css_served():
            html = s.get("/").text
            texts = [html]
            for href in re.findall(r'<link rel="stylesheet"[^>]*href="([^"]+)"', html):
                if href.startswith("/"):
                    r = s.get(href)
                    if r.status == 200:
                        texts.append(r.text)
            return any(("200, 100, 50" in t or "200,100,50" in t or "rgb(200 100 50)" in t or "#c86432" in t.lower())
                       for t in texts)
        tcss = poll(css_served, 20)
        parts = bid.split(".")
        ok = bid != id0 and bid.endswith(".css") and len(parts) >= 2 and parts[1] == "css" and tcss is not None
        return ok, ("build id %r -> %r (.css fast path=%s); new CSS served in %s s" % (
            id0, bid, bid.endswith(".css"), round(tcss, 3) if tcss is not None else None))
    su.t("style-only edit keeps CSS HMR build id suffix and serves new CSS", D,
         "build id ends .css (p[1]=='css' in dev client) and new CSS served", style_fast_path)

    def browser_text_edits(site):
        script = os.path.join(lib.HERE, "areas", "_build_dev_fastedit_browser.py")
        r = subprocess.run([lib.BROWSER_PY, script, site.url, site.dir], capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            return False, (r.stderr or r.stdout)[-500:]
        try:
            res = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception as e:
            return False, "bad probe output %r (%r)" % (r.stdout[-300:], e)
        ok = (res.get("edit1_s") is not None and res.get("edit2_s") is not None
              and res.get("mark1") == "reloaded" and res.get("mark2") == "reloaded"
              and res.get("dyn_before") == res.get("dyn1") == res.get("dyn2") == "21-Ada"
              and res.get("badge_before") == res.get("badge1") == res.get("badge2") and res.get("badge1")
              and res.get("errors") == [])
        return ok, res
    su.t("browser: two plain text edits reload the page to new headings with dynamic values and props kept",
         D, "Chromium reloads on each edit, new h1 shown, #dyn stays 21-Ada and badge text kept, no page errors",
         browser_text_edits, browser=True)
    return [su]


def write_rel_to(root, rel, text):
    with open(os.path.join(root, rel), "w") as f:
        f.write(text)
