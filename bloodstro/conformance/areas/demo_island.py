"""Demo: `/island`, a server island (compiler fc00b8f, rt 11122c6): `<Greeting server:defer>` with a fallback slot; the island
reads the visitor's `bs_visits` cookie. Server builds of the demo and the Astro twin (@astrojs/node) are compared: the page shell
(text, with the fallback) is equal and holds no island content, the browser swaps in the same per-visitor greeting on both, and a
tampered island URL is refused."""
import json, os, re, subprocess
from lib import *
import _demo
from demo_cookies import SsrDemo, SsrTwin

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/guides/server-islands/"


def island_url(h):
    m = re.search(r'["\'](/_server-islands/Greeting[^"\']*)["\']', h)
    return m.group(1).replace("&amp;", "&") if m else None


def suites():
    s = SsrDemo()
    tw = SsrTwin()
    su = Suite(s, "demo_island", "bloodstro-demo/src/pages/island.bstro, components/Greeting.bstro, codegen server:defer, rt/src/server_islands.blood")

    def need(fn):
        def run(site):
            if not tw.start():
                return False, "Astro server twin did not start: " + tail(tw.t.log)
            return fn(site)
        return run

    def shell(site):
        a, b = site.req("/island", headers={"Cookie": "bs_visits=3"}), tw.get("/island", cookie="bs_visits=3")
        ta, tb = _demo.main_text(a.text), _demo.main_text(b.text)
        ok = a.status == b.status == 200 and ta == tb and "Checking who you are" in ta and "Welcome" not in ta and _demo.head_fields(a.text) == _demo.head_fields(b.text)
        return ok, "ours=%r | astro=%r" % (ta[:300], tb[:300])
    su.t("static shell: same text with the fallback, no per-visitor content, even with a cookie", DOC + "#server-island-fallback-content",
         "equal <main> text; fallback present; no greeting", need(shell))

    def urls(site):
        ua, ub = island_url(site.req("/island").text), island_url(tw.get("/island").text)
        return bool(ua and ub) and "place" not in (ua + ub) and "Field" not in (ua + ub), "ours=%r astro=%r" % (ua, ub)
    su.t("both pages fetch /_server-islands/Greeting with sealed props", DOC + "#how-it-works", "island URL on both, props not readable", need(urls))

    def browser(site):
        out = {}
        for name, url in (("bloodstro", site.url), ("astro", "http://127.0.0.1:%d" % tw.port)):
            for v in ("3", ""):
                r = subprocess.run([PY, os.path.join(HERE, "_demo_island_browser.py"), url, v], capture_output=True, text=True, timeout=120)
                out["%s/%s" % (name, v or "none")] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        g = lambda k: out[k].get("greeting")
        ok = (g("bloodstro/3") == g("astro/3") == "Welcome back to Field Notes. This browser has counted 3 visits."
              and g("bloodstro/none") == g("astro/none") and (g("astro/none") or "").startswith("Welcome to Field Notes.")
              and all(v.get("island_requests") == 1 and not v.get("errors") for v in out.values()))
        return ok, json.dumps(out)
    _demo.browser_t(su, "Chromium: the island replaces the fallback with the same per-visitor greeting", DOC, "3 visits / no cookie greetings equal, one island request", need(browser))

    def tamper(site):
        u = island_url(site.req("/island").text)
        ub = island_url(tw.get("/island").text)
        bad = lambda x: re.sub(r"p=([^&]{6})", lambda m: "p=" + ("A" if m.group(1)[0] != "A" else "B") + m.group(1)[1:], x, 1)
        a = site.req(bad(u)) if u else None
        b = tw.get(bad(ub)) if ub else None
        return a is not None and a.status == 400 and b is not None and b.status >= 400, "ours=%s astro=%s" % (a and a.status, b and b.status)
    su.t("a tampered island URL is refused", DOC + " (props are encrypted)", "400 on Bloodstro, an error status on Astro", need(tamper))

    orig = su.run
    def run():
        try:
            orig()
        finally:
            tw.stop()
    su.run = run
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
