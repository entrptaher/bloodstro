"""Chromium probe for U14 (`astro:transitions/client` + ClientRouter parity): run once against the Astro 7.5.3 twin and once
against Bloodstro's server (run with islands/.venv python; argv[1] is the site base URL)."""
import json, sys
from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip("/")

HOOKS = r"""
window.__evs = [];
window.__bsEvs = [];
window.__pushN = 0;
const __names = ["astro:before-preparation", "astro:after-preparation", "astro:before-swap", "astro:after-swap", "astro:page-load"];
for (const n of __names) document.addEventListener(n, (ev) => {
  const U = window.__u14 || {};
  const r = { name: n, type: ev.type, detailUndef: ev.detail === undefined, cancelable: ev.cancelable, bubbles: ev.bubbles,
    isCE: ev instanceof CustomEvent, isEv: ev instanceof Event, defaultPrevented: ev.defaultPrevented };
  if (n === "astro:before-preparation" || n === "astro:before-swap") {
    r.fromP = ev.from && new URL(ev.from).pathname;
    r.toP = ev.to && new URL(ev.to).pathname;
    r.dir = ev.direction;
    r.navType = ev.navigationType;
    r.newDocNode = ev.newDocument && ev.newDocument.nodeType;
    r.infoK = ev.info && ev.info.k !== undefined ? ev.info.k : null;
    r.sigAbort = !!(ev.signal && typeof ev.signal.addEventListener === "function");
  }
  if (n === "astro:before-preparation") {
    r.srcTag = (ev.sourceElement && ev.sourceElement.tagName) || null;
    r.fd = ev.formData === undefined ? "undefined" : (ev.formData instanceof FormData ? "FormData" : typeof ev.formData);
    r.fdN = ev.formData ? ev.formData.get("n") : null;
    r.loaderType = typeof ev.loader;
    r.instPrep = !!(U.TransitionBeforePreparationEvent && ev instanceof U.TransitionBeforePreparationEvent);
    r.hasVTProp = "viewTransition" in ev;
  }
  if (n === "astro:before-swap") {
    r.vtType = typeof ev.viewTransition;
    r.vtSkip = !!(ev.viewTransition && typeof ev.viewTransition.skipTransition === "function");
    r.swapType = typeof ev.swap;
    r.hasFD = "formData" in ev;
    r.hasLoader = "loader" in ev;
    r.instSwap = !!(U.TransitionBeforeSwapEvent && ev instanceof U.TransitionBeforeSwapEvent);
    r.seTag = ev.sourceElement === undefined ? "undef" : (ev.sourceElement ? ev.sourceElement.tagName : "null");
  }
  window.__evs.push(r);
});
for (const b of ["before-preparation", "before-swap", "after-swap", "page-load"]) {
  document.addEventListener("bs:" + b, (ev) => window.__bsEvs.push({ name: b, hasDetailFromTo: !!(ev.detail && ev.detail.from && ev.detail.to), typeVal: ev.detail && ev.detail.type }));
}
const __op = history.pushState.bind(history);
history.pushState = function (...a) { window.__pushN++; return __op(...a); };
"""


def snap(pg):
    return pg.evaluate("""() => ({
        evs: window.__evs, bs: window.__bsEvs, pushN: window.__pushN,
        path: location.pathname + location.search, title: document.title,
        h1: (document.getElementById("h") || {}).textContent || "",
        sentinel: window.__customSentinel === undefined ? null : window.__customSentinel
    })""")


def reset(pg):
    pg.evaluate("() => { window.__evs = []; window.__bsEvs = []; window.__pushN = 0 }")


def run_scenarios(pg, posts, errs):
    out = {}

    def run(name, fn):
        print("running " + name, file=sys.stderr, flush=True)
        try:
            out[name] = fn()
        except Exception as e:
            out[name] = {"error": str(e)[-300:]}
        out[name]["pageerrors"] = list(errs) if isinstance(out[name], dict) else ["non-dict"]
        errs.clear()

    def go(path="/a"):
        pg.goto(base + path, wait_until="load")
        pg.wait_for_timeout(200)

    def exports():
        go("/a")
        return pg.evaluate("""() => { const U = window.__u14 || {}; return {
            uPresent: !!window.__u14,
            svType: typeof U.supportsViewTransitions, svVal: U.supportsViewTransitions === true,
            enType: typeof U.transitionEnabledOnThisPage, enVal: U.transitionEnabledOnThisPage ? U.transitionEnabledOnThisPage() : null,
            navType: typeof U.navigate,
            fbType: typeof U.getFallback, fbVal: typeof U.getFallback === "function" ? U.getFallback() : null,
            c1: typeof U.TransitionBeforePreparationEvent, c2: typeof U.TransitionBeforeSwapEvent,
            swapKeys: U.swapFunctions ? Object.keys(U.swapFunctions).sort() : [],
            swapFnOk: U.swapFunctions ? Object.values(U.swapFunctions).every((f) => typeof f === "function") : false
        } }""")

    def link():
        go("/a")
        reset(pg)
        pg.click("#go-b")
        pg.wait_for_function("location.pathname == '/b' && document.title == 'B'")
        pg.wait_for_timeout(500)
        return snap(pg)

    def replace():
        go("/a")
        reset(pg)
        pg.click("#go-rep")
        pg.wait_for_function("location.pathname == '/b'")
        pg.wait_for_timeout(500)
        return snap(pg)

    def back():
        go("/a")
        pg.click("#go-b")
        pg.wait_for_function("location.pathname == '/b' && document.title == 'B'")
        pg.wait_for_timeout(300)
        reset(pg)
        pg.go_back()
        pg.wait_for_function("location.pathname == '/a' && document.title == 'A'")
        pg.wait_for_timeout(600)
        return snap(pg)

    def forward():
        go("/a")
        pg.click("#go-b")
        pg.wait_for_function("location.pathname == '/b' && document.title == 'B'")
        pg.go_back()
        pg.wait_for_function("location.pathname == '/a'")
        pg.wait_for_timeout(500)
        reset(pg)
        pg.go_forward()
        pg.wait_for_function("location.pathname == '/b' && document.title == 'B'")
        pg.wait_for_timeout(600)
        return snap(pg)

    def form_get():
        go("/a")
        reset(pg)
        pg.click("#fgbtn")
        pg.wait_for_function("location.pathname == '/search'")
        pg.wait_for_timeout(400)
        return snap(pg)

    def post_form(btn):
        def fn():
            go("/a")
            reset(pg)
            mark = len(posts)
            pg.click(btn)
            pg.wait_for_function("location.pathname == '/post' && document.title == 'Post'")
            pg.wait_for_timeout(400)
            s = snap(pg)
            s["posts"] = list(posts[mark:])
            return s
        return fn

    def navigate_api():
        go("/a")
        reset(pg)
        pg.evaluate("() => Promise.race([window.__u14.navigate('/b', { info: { k: 5 } }), new Promise((r) => setTimeout(() => r('to'), 8000))])")
        pg.wait_for_function("location.pathname == '/b' && document.title == 'B'")
        pg.wait_for_timeout(500)
        return snap(pg)

    def astro_reload():
        go("/a")
        reset(pg)
        pg.evaluate("() => { window.__customSentinel = 99 }")
        pg.click("#go-reload")
        pg.wait_for_url("**/b")
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(300)
        return snap(pg)

    run("exports", exports)
    run("link", link)
    run("replace", replace)
    run("back", back)
    run("forward", forward)
    run("form_get", form_get)
    run("form_post", post_form("#fpbtn"))
    run("form_post_urlenc", post_form("#fpubtn"))
    run("navigate_api", navigate_api)
    run("astro_reload", astro_reload)
    return out


with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    ctx = b.new_context()
    ctx.add_init_script(HOOKS)
    pg = ctx.new_page()
    pg.set_default_timeout(10000)
    pg.set_default_navigation_timeout(15000)
    errs, posts = [], []

    def on_req(r):
        if r.method == "POST":
            ct = (r.headers.get("content-type") or "").split(";")[0]
            pd = r.post_data or ""
            posts.append({"ct": ct, "hasVal": "42" in pd})

    pg.on("request", on_req)
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    res = run_scenarios(pg, posts, errs)
    b.close()
print(json.dumps(res))
