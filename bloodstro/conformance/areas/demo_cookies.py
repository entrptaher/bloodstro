"""Demo: `/cookies`, an on-demand page (cookies + Content-Security-Policy, rt 1bfe322). Server builds of the real demo
(`output: .Server`) and of the real Astro twin (`ASTRO_OUTPUT=server`, @astrojs/node, `security.csp`) are compared:
the visit counter reads and re-sets a cookie with the same attributes, `?reset=1` expires it, the CSP header has the same
base directives and hashes every inline executable script and style of its own page, and Chromium loads both pages with
no CSP violation. Bloodstro's static output drops the page without an error (FRAMEWORK_BUGS #14)."""
import base64, hashlib, json, os, re, signal, socket, subprocess, time
from lib import *
import _demo

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/reference/api-reference/#cookies + docs.astro.build/en/reference/configuration-reference/#securitycsp"
BASE_DIRECTIVES = ["default-src 'self'", "object-src 'none'", "base-uri 'self'", "form-action 'self'"]


class SsrDemo(_demo.DemoSite):
    def __init__(self):
        super().__init__("demo-ssr")
        self.output = "server"
        self.port = _demo.PORTS[2]

    def generate(self):
        super().generate()
        p = os.path.join(self.dir, "bloodstro.config.blood")
        # on-demand pages only in the server build (bloodstro-demo/ondemand/README.md)
        _demo.sync_tracked("bloodstro-demo/ondemand/pages", os.path.join(self.dir, "src", "pages"), delete=False)
        _demo.sync_tracked("bloodstro-demo/ondemand/src", os.path.join(self.dir, "src"), delete=False)   # src/actions.blood, src/lib
        _demo.sync_tracked("bloodstro-demo/ondemand/db", os.path.join(self.dir, "db"), delete=False)     # the guestbook database
        text = open(p).read()
        assert "output: .Static" in text, "demo config has no `output: .Static` line"
        with open(p, "w") as f:
            f.write(text.replace("output: .Static", "output: .Server"))


class SsrTwin:
    def __init__(self):
        self.t = _demo.AstroTwin()
        self.proc = None
        self.port = _demo.PORTS[3]
        self.ok = None

    def start(self):
        if self.ok is not None:
            return self.ok
        t = self.t
        os.makedirs(t.dir, exist_ok=True)
        _demo.sync_tracked("astro-compare", t.dir, keep=("dist-static", "dist-ssr", "node_modules", ".astro"))
        # actions exist only in the server build (a static build with src/actions fails)
        _demo.sync_tracked("astro-compare/src/ondemand/actions", os.path.join(t.dir, "src", "actions"), delete=False)
        if not os.path.exists(os.path.join(t.dir, "node_modules")):
            os.symlink(_demo.DEV + "/astro-compare/node_modules", os.path.join(t.dir, "node_modules"))
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=t.dir, env=dict(ENV, ASTRO_OUTPUT="server"), capture_output=True, text=True, timeout=600)
        t.log = r.stdout + r.stderr
        if r.returncode != 0:
            self.ok = False
            return False
        self.proc = subprocess.Popen(["node", "dist-ssr/server/entry.mjs"], cwd=t.dir, env=dict(ENV, PORT=str(self.port), HOST="127.0.0.1"),
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                self.ok = True
                return True
            except OSError:
                time.sleep(0.1)
        self.ok = False
        return False

    def stop(self):
        if self.proc:
            os.killpg(self.proc.pid, signal.SIGTERM)
            self.proc.wait(5)
            self.proc = None

    def get(self, path, cookie=None):
        cmd = ["curl", "-s", "-i", "--max-time", "10"] + (["-H", "Cookie: " + cookie] if cookie else []) + ["http://127.0.0.1:%d%s" % (self.port, path)]
        return parse_response(subprocess.run(cmd, capture_output=True).stdout.replace(b"\r\n", b"\r\n"))


def set_cookies(raw_head):
    return [l.split(":", 1)[1].strip() for l in raw_head.split("\r\n") if l.lower().startswith("set-cookie:")]


def cookie_facts(sc):
    """name, value and attributes (lower-case names, any order) of one Set-Cookie line; Expires dropped (Astro and we both send Max-Age)."""
    parts = [p.strip() for p in sc.split(";")]
    name, _, value = parts[0].partition("=")
    attrs = {}
    for a in parts[1:]:
        k, _, v = a.partition("=")
        attrs[k.lower()] = v.lower()
    return name, value, attrs


def csp_of(resp):
    h = resp.h("content-security-policy")
    d = {}
    for part in h.split(";"):
        part = part.strip()
        if part:
            k, *v = part.split()
            d[k] = v
    return d


def inline_hashes(html_text, tag):
    out = []
    for attrs, body in re.findall(r"<%s\b([^>]*)>(.*?)</%s>" % (tag, tag), html_text, re.S):
        if "src=" in attrs or re.search(r'type="(application/json|application/ld\+json|text/plain)"', attrs):
            continue
        out.append("'sha256-%s'" % base64.b64encode(hashlib.sha256(body.encode()).digest()).decode())
    return out


def suites():
    s = SsrDemo()
    tw = SsrTwin()
    su = Suite(s, "demo_cookies", "bloodstro-demo/ondemand/pages/cookies.bstro, astro-compare/src/ondemand/cookies.astro, rt/src/ctx.blood cookies, rt/src/server.blood finish_html csp")

    def both(fn):
        def run(site):
            if not tw.start():
                return False, "Astro server twin did not start: " + tail(tw.t.log)
            return fn(site)
        return run

    def counter(site):
        a = site.req("/cookies", headers={"Cookie": "bs_visits=4"})
        b = tw.get("/cookies", cookie="bs_visits=4")
        fa, fb = [cookie_facts(x) for x in set_cookies(a.raw_head)], [cookie_facts(x) for x in set_cookies(b.raw_head)]
        na, nb = re.search(r'class="ck-n">(\d+)<', a.text), re.search(r'class="ck-n">(\d+)<', b.text)
        ok = a.status == b.status == 200 and fa == fb == [("bs_visits", "5", {"max-age": "3600", "path": "/", "httponly": "", "samesite": "lax"})] \
            and na and nb and na.group(1) == nb.group(1) == "5"
        return ok, "ours=%r %s | astro=%r %s" % (fa, na and na.group(1), fb, nb and nb.group(1))
    su.t("a request with bs_visits=4 shows 5 and sets bs_visits=5 with the same attributes", DOC, "Set-Cookie bs_visits=5; Max-Age=3600; Path=/; HttpOnly; SameSite=Lax", both(counter))

    def first(site):
        a, b = site.req("/cookies"), tw.get("/cookies")
        na, nb = re.search(r'class="ck-n">(\d+)<', a.text), re.search(r'class="ck-n">(\d+)<', b.text)
        return na and nb and na.group(1) == nb.group(1) == "1", "ours=%s astro=%s" % (na and na.group(1), nb and nb.group(1))
    su.t("no cookie: first visit", DOC, "1 on both", both(first))

    def reset(site):
        a = site.req("/cookies?reset=1", headers={"Cookie": "bs_visits=9"})
        b = tw.get("/cookies?reset=1", cookie="bs_visits=9")
        fa, fb = [cookie_facts(x) for x in set_cookies(a.raw_head)], [cookie_facts(x) for x in set_cookies(b.raw_head)]
        exp = lambda f: len(f) == 1 and f[0][0] == "bs_visits" and f[0][2].get("path") == "/" and (f[0][2].get("max-age") == "0" or "1970" in f[0][2].get("expires", ""))
        return exp(fa) and exp(fb), "ours=%r | astro=%r" % (fa, fb)
    su.t("?reset=1 expires the cookie (Max-Age=0, Path=/)", "Astro.cookies.delete", "one expiring Set-Cookie on both (Astro: value 'deleted' + Expires 1970; Bloodstro: Max-Age=0 + Expires 1970)", both(reset))

    def csp(site):
        res = {}
        for name, r in (("bloodstro", site.req("/cookies")), ("astro", tw.get("/cookies"))):
            d = csp_of(r)
            base = all(" ".join(d.get(x.split(" ", 1)[0], [])) == x.split(" ", 1)[1] for x in BASE_DIRECTIVES)
            scripts, styles = inline_hashes(r.text, "script"), inline_hashes(r.text, "style")
            ms = [h for h in scripts if h not in d.get("script-src", [])]
            mst = [h for h in styles if h not in d.get("style-src", [])]
            res[name] = dict(base=base, wasm="'wasm-unsafe-eval'" in d.get("script-src", []), scripts=len(scripts), missing_script=ms, styles=len(styles), missing_style=mst)
        ok = all(v["base"] and v["wasm"] and v["scripts"] >= 1 and not v["missing_style"] and not v["missing_script"] for v in res.values())
        return ok, json.dumps(res)
    su.t("CSP header: same base directives; every inline script and style hashed", DOC + " (Astro does not hash `is:inline` scripts itself: the twin's config adds the theme script's hash; Bloodstro hashes every inline script of the final page)",
         "nothing unhashed on either", both(csp))

    def text(site):
        a, b = site.req("/cookies"), tw.get("/cookies")
        ta, tb = _demo.main_text(a.text), _demo.main_text(b.text)
        i = next((i for i in range(min(len(ta), len(tb))) if ta[i] != tb[i]), min(len(ta), len(tb)))
        return ta == tb and _demo.head_fields(a.text) == _demo.head_fields(b.text), "at %d ours=%r | astro=%r | %r %r" % (i, ta[i - 40:i + 60], tb[i - 40:i + 60], _demo.head_fields(a.text), _demo.head_fields(b.text))
    su.t("page text and head fields equal", "Astro twin page", "equal", both(text))

    def browser(site):
        out = {}
        for name, url in (("bloodstro", site.url), ("astro", "http://127.0.0.1:%d" % tw.port)):
            r = subprocess.run([PY, os.path.join(HERE, "_demo_csp_browser.py"), url], capture_output=True, text=True, timeout=120)
            out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        ok = all(v.get("first") == "1" and v.get("second") == "2" and v.get("after_reset") == "0" and v.get("js_cookie_visible") is False for v in out.values()) \
            and all(v.get("violations") == [] for v in out.values())
        return ok, json.dumps({k: [v.get("first"), v.get("second"), v.get("after_reset"), v.get("js_cookie_visible"), len(v.get("violations", [])),
                                   sorted(set(x[:60] for x in v.get("violations", [])))[:3], v.get("fail")] for k, v in out.items()})
    _demo.browser_t(su, "Chromium: counter counts, HttpOnly hides the cookie from JS, no CSP violation", DOC, "1, 2, 0 and no CSP violation on both", both(browser))

    orig_run = su.run
    def run():
        try:
            orig_run()
        finally:
            tw.stop()
    su.run = run
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
