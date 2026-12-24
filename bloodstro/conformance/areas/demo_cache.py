"""Demo: `/cache` + `/api/time.json` (rt 81e427a route cache, Astro 7 `cache` + `routeRules`, memory provider). Server builds of
the demo and the twin get the same request sequence; per response the status, `X-Astro-Cache` and which earlier body it repeats
must be equal, and the page's button shows the header in Chromium on both."""
import json, os, re, subprocess, time
from lib import *
import _demo
from demo_cookies import SsrDemo, SsrTwin

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/guides/route-caching/"
SEQ = ["get", "get", "get", ("sleep", 5.6), "get", "get"]


def render_of(r):
    """The render id of a response: data-render on the page, or the `render` field of the endpoint's JSON object.
    None when the body is neither (a JSON string, as #18 was, is not an object)."""
    m = re.search(r'data-render="([^"]+)"', r.text)
    if m:
        return m.group(1)
    try:
        j = json.loads(r.text)
    except Exception:  # noqa
        return None
    return j.get("render") if isinstance(j, dict) and r.h("content-type").startswith("application/json") else None


def run_seq(get, path):
    out, bodies = [], []
    for st in SEQ:
        if isinstance(st, tuple):
            time.sleep(st[1])
            continue
        r = get(path)
        render = render_of(r)
        states = re.findall(r"(?im)^x-astro-cache:\s*(\S+)", r.raw_head)
        if render is None:   # not a page with data-render, not a JSON object: the response itself is wrong
            out.append((r.status, ",".join(states) or "-", "bad body %r" % r.text[:60]))
            continue
        same = bodies.index(render) if render in bodies else None
        bodies.append(render)
        out.append((r.status, ",".join(states) or "-", "new" if same is None else "copy of #%d" % same))
    return out


def suites():
    s = SsrDemo()
    tw = SsrTwin()
    su = Suite(s, "demo_cache", "bloodstro-demo/ondemand/pages/api/time.json.blood, ondemand/pages/cache/now.bstro, rt/src/gate.blood route cache")

    def need(fn):
        def run(site):
            if not tw.start():
                return False, "Astro server twin did not start: " + tail(tw.t.log)
            return fn(site)
        return run

    def seq(path):
        def fn(site):
            a = run_seq(lambda p: site.req(p), path)
            b = run_seq(lambda p: tw.get(p), path)
            want_states = ["MISS", "HIT", "HIT", "STALE", "HIT"]
            return a == b and [x[1] for x in a] == want_states, "ours=%r | astro=%r" % (a, b)
        return fn
    su.t("page /cache/now: MISS, HIT, HIT, (after 5 s) STALE copy, then HIT of the refreshed copy, same on both", DOC + "#stale-while-revalidate",
         "equal per-response state (every X-Astro-Cache header) and body identity", need(seq("/cache/now")))
    su.t("endpoint /api/time.json: same sequence as the page", DOC + " (endpoints are cached like pages)",
         "equal per-response state and body identity", need(seq("/api/time.json")), suspect="bloodstro-demo/ondemand/pages/api/time.json.blood")

    def text(site):
        a, b = site.req("/cache"), tw.get("/cache")
        ta, tb = _demo.main_text(a.text), _demo.main_text(b.text)
        return a.status == b.status == 200 and ta == tb and _demo.head_fields(a.text) == _demo.head_fields(b.text), "ours=%r | astro=%r" % (ta[:200], tb[:200])
    su.t("page text and head fields equal", "Astro twin page", "equal", need(text))

    def browser(site):
        out = {}
        code = ("import json,sys\nfrom playwright.sync_api import sync_playwright\nwith sync_playwright() as p:\n b=p.chromium.launch(args=['--no-sandbox']);pg=b.new_page();e=[]\n"
                " pg.on('pageerror',lambda x:e.append(str(x)))\n pg.goto(sys.argv[1]+'/cache?run='+sys.argv[2]);pg.wait_for_timeout(400)\n"
                " for _ in range(2):\n  pg.click('#cache-go');pg.wait_for_timeout(500)\n"
                " print(json.dumps({'log':[l.split(' ')[0] for l in pg.eval_on_selector_all('#cache-log li','els=>els.map(x=>x.textContent)')],'errors':e}))\n b.close()\n")
        for name, url in (("bloodstro", site.url), ("astro", "http://127.0.0.1:%d" % tw.port)):
            import uuid
            r = subprocess.run([PY, "-c", code, url, uuid.uuid4().hex], capture_output=True, text=True, timeout=120)
            out[name] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        # a fresh ?run= key per probe: independent of the other checks; the log shows the newest response first
        ok = all(v.get("log") == ["HIT", "MISS"] and not v.get("errors") for v in out.values())
        return ok, json.dumps(out)
    _demo.browser_t(su, "Chromium: the button shows MISS then HIT for a fresh key", DOC, "log [HIT, MISS] (newest first) on both", need(browser))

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
