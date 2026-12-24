"""Demo: `/contact`, a form backed by a server action (rt 2e51875, compiler 5d483e9). Server builds of the demo (src/actions.blood,
`bloodstro.rt.action` with `.Form`, `ActionError.input`) and of the twin (src/actions/index.ts, `defineAction({accept: 'form'})`
with .refine rules) are given the same inputs: the RPC endpoint answers with the same status and field errors, the no-JS form
post (`?_action=contact`) renders the same page, and in Chromium the enhanced form shows the same errors and thanks text
without a reload. Several bad fields at once: every failing field with Zod's issues, as Astro's z.object reports them (the demo's action
decodes optional fields and builds the issues in schema order; FRAMEWORK_BUGS #24 asks rt for a library helper)."""
import json, os, re, subprocess
from lib import *
import _demo
from demo_cookies import SsrDemo, SsrTwin

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build/en/guides/actions/#accepting-form-data + #handle-form-action-errors"
CASES = [
    ("valid input", "name=Ada&email=ada%40example.com&message=Hello+from+the+demo"),
    ("short name", "name=A&email=ada%40example.com&message=Hello+from+the+demo"),
    ("bad email", "name=Ada&email=ada-at-example&message=Hello+from+the+demo"),
    ("short message", "name=Ada&email=ada%40example.com&message=hi"),
]
ALL_BAD = ("every field bad", "name=&email=x&message=")


def fields(r):
    """Field errors and the full issue list of an error body (None for a success body)."""
    try:
        j = json.loads(r.text)
    except Exception:  # noqa
        return None
    return ({k: v for k, v in (j.get("fields") or {}).items()}, j.get("issues")) if isinstance(j, dict) else None


def page_view(h):
    """(field errors, thanks text) whatever the attribute order of the <p> elements."""
    errs, done = [], None
    for attrs, text in re.findall(r"<p\b([^>]*)>([^<]*)</p>", h):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', attrs))
        if a.get("class") == "ferr":
            errs.append((a.get("data-for"), text))
        elif a.get("class") == "contact-done":
            done = text.strip()
    return errs, done


def suites():
    s = SsrDemo()
    tw = SsrTwin()
    su = Suite(s, "demo_actions", "bloodstro-demo/ondemand/src/actions.blood, ondemand/pages/contact.bstro, rt/src/actions.blood")

    def need(fn):
        def run(site):
            if not tw.start():
                return False, "Astro server twin did not start: " + tail(tw.t.log)
            return fn(site)
        return run

    def tw_post(path, body):
        # what a browser sends for a same-origin form post (both servers name their own origin http://localhost:<port>)
        cmd = ["curl", "-s", "-i", "--max-time", "10", "-X", "POST", "-H", "Content-Type: application/x-www-form-urlencoded",
               "-H", "Origin: http://localhost:%d" % tw.port, "-H", "Sec-Fetch-Site: same-origin", "--data-binary", body, "http://127.0.0.1:%d%s" % (tw.port, path)]
        return parse_response(subprocess.run(cmd, capture_output=True).stdout)

    def bs_post(site, path, body):
        return site.req(path, method="POST", headers={"Content-Type": "application/x-www-form-urlencoded", "Origin": "http://localhost:%d" % site.port,
                                                     "Sec-Fetch-Site": "same-origin"}, data=body)

    for name, body in CASES + [ALL_BAD]:
        def rpc(site, body=body):
            a, b = bs_post(site, "/_actions/contact", body), tw_post("/_actions/contact", body)
            fa, fb = fields(a), fields(b)
            return a.status == b.status and a.status in (200, 400) and fa == fb, "ours %d %r | astro %d %r" % (a.status, fa, b.status, fb)
        su.t("RPC /_actions/contact, %s: same status, field errors and issues" % name, DOC, "equal", need(rpc))

    for name, body in CASES:
        def form(site, body=body):
            a, b = bs_post(site, "/contact?_action=contact", body), tw_post("/contact?_action=contact", body)
            va, vb = page_view(a.text), page_view(b.text)
            return a.status == b.status and a.status in (200, 400) and va == vb and bool(va[0] or va[1]), "ours %d %r | astro %d %r" % (a.status, va, b.status, vb)
        su.t("no-JS form post, %s: the page shows the same errors or thanks" % name, DOC, "equal", need(form))

    def browser(site):
        code = ("import json,sys\nfrom playwright.sync_api import sync_playwright\nwith sync_playwright() as p:\n b=p.chromium.launch(args=['--no-sandbox']);pg=b.new_page();e=[]\n"
                " pg.on('pageerror',lambda x:e.append(str(x)))\n pg.goto(sys.argv[1]+'/contact');pg.evaluate('window.__full=true')\n"
                " pg.fill('[name=name]','Ada');pg.fill('[name=email]','nope');pg.fill('[name=message]','Hello from the demo')\n"
                " pg.click('button[type=submit]');pg.wait_for_selector('.ferr',timeout=8000)\n"
                " errs=pg.eval_on_selector_all('.ferr','els=>els.map(x=>[x.dataset.for,x.textContent])')\n"
                " pg.fill('[name=email]','ada@example.com');pg.click('button[type=submit]');pg.wait_for_selector('.contact-done:not([hidden])',timeout=8000)\n"
                " print(json.dumps({'errs':errs,'done':pg.inner_text('.contact-done'),'left':pg.eval_on_selector_all('.ferr','e=>e.length'),'soft':pg.evaluate('window.__full===true'),'errors':e}))\n b.close()\n")
        out = {}
        for nm, url in (("bloodstro", site.url), ("astro", "http://127.0.0.1:%d" % tw.port)):
            r = subprocess.run([PY, "-c", code, url], capture_output=True, text=True, timeout=120)
            out[nm] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        a, b = out["bloodstro"], out["astro"]
        ok = a == b and a.get("errs") == [["email", "This is not an email address."]] and a.get("done") == "Thanks, Ada. Your message is in." and a.get("soft") is True
        return ok, json.dumps(out)
    _demo.browser_t(su, "Chromium: the enhanced form shows the error, then the thanks, without a reload", DOC, "same on both", need(browser))

    def text(site):
        a, b = site.req("/contact"), tw.get("/contact")
        ta, tb = _demo.main_text(a.text), _demo.main_text(b.text)
        return ta == tb and _demo.head_fields(a.text) == _demo.head_fields(b.text), "ours=%r | astro=%r" % (ta[:200], tb[:200])
    su.t("page text and head fields equal", "Astro twin page", "equal", need(text))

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
