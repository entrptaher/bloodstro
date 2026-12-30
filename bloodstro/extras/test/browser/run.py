#!/usr/bin/env python3
"""Browser tests for bs-router.js (view-transitions client router) and bs-prefetch.js (headless Chromium).

    test/browser/run.sh                  # minifies the assets, then runs this
    python run.py --assets /tmp/bs-assets [--only NAME]
"""
import argparse, gzip, json, os, re, socket, sys, threading, time, traceback, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--assets", required=True, help="dir with minified bs-router.js and bs-prefetch.js")
ap.add_argument("--only")
args = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "site")
LOG = []
INJECT = {  # page -> scripts injected before </head>
    "index.html": ["bs-router.js"], "a.html": ["bs-router.js"], "b.html": ["bs-router.js"],
    "slow.html": ["bs-router.js"], "search.html": ["bs-router.js"], "pfr.html": ["bs-router.js", "bs-prefetch.js"],
    "pf.html": ["bs-prefetch.js"], "spec.html": ["bs-prefetch.js"], "post": ["bs-router.js"], "nope.html": ["bs-router.js"],
}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(b)))
        public = self.path in ("/t/dest.html", "/t/dest2.html")
        self.send_header("cache-control", "public, max-age=60" if public else "no-store")
        self.end_headers()
        self.wfile.write(b)

    def page(self, name, code=200, body=None):
        if body is None:
            body = open(os.path.join(SITE, name), encoding="utf-8").read()
        tags = "".join(f'<script src="/{s}"></script>' for s in INJECT.get(name, ["bs-router.js", "bs-prefetch.js"] if name.startswith("t/") else []))
        body = body.replace("</head>", tags + "</head>", 1)
        self.send(code, body)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        if p == "/__log":
            return self.send(200, json.dumps(LOG), "application/json")
        if p == "/__reset":
            LOG.clear()
            return self.send(200, "ok", "text/plain")
        if p in ("/bs-router.js", "/bs-prefetch.js"):
            return self.send(200, open(os.path.join(args.assets, p[1:]), "rb").read(), "text/javascript")
        h = self.headers
        LOG.append({"path": self.path, "method": "GET", "router": h.get("x-bs-router"), "pf": h.get("x-bs-prefetch"),
                    "purpose": h.get("sec-purpose"), "t": time.time()})
        q = urllib.parse.parse_qs(u.query)
        if "delay" in q:
            time.sleep(int(q["delay"][0]) / 1000)
        if p == "/member":
            name = "Alice" if "member=alice" in h.get("cookie", "") else "Guest"
            return self.page("t/member", body=f"<html><head><title>{name}</title></head><body>{name}</body></html>")
        if p == "/":
            p = "/index.html"
        f = os.path.normpath(os.path.join(SITE, p.lstrip("/")))
        if not f.startswith(SITE) or not os.path.isfile(f):
            return self.page("nope.html", 404, "<!doctype html><html><head><title>Not found</title></head><body><h1>404 here</h1></body></html>")
        if f.endswith(".html"):
            return self.page(os.path.relpath(f, SITE))
        ct = {"css": "text/css", "txt": "text/plain"}.get(f.rsplit(".", 1)[-1], "application/octet-stream")
        self.send(200, open(f, "rb").read(), ct)

    def do_POST(self):
        n = int(self.headers.get("content-length", 0))
        body = self.rfile.read(n).decode("latin1")
        LOG.append({"path": self.path, "method": "POST", "router": self.headers.get("x-bs-router"), "t": time.time()})
        fields = re.findall(r'name="(\w+)"\r\n\r\n([^\r]*)', body)
        self.page("post", 200, "<!doctype html><html><head><title>Posted</title></head><body><h1>Posted %s</h1></body></html>" % fields)


with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    PORT = s.getsockname()[1]
srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"
TESTS = []


def t(fn):
    TESTS.append(fn)
    return fn


def ok(c, msg=""):
    if not c:
        raise AssertionError(msg)


def log():
    return json.loads(__import__("urllib.request").request.urlopen(BASE + "/__log").read())


def reset():
    __import__("urllib.request").request.urlopen(BASE + "/__reset").read()


def paths(prefix=""):
    return [e["path"] for e in log() if e["path"].startswith(prefix)]


VT = "window.__vt=0;const o=document.startViewTransition&&document.startViewTransition.bind(document);if(o){document.startViewTransition=function(f){window.__vt++;return o(f)}}"


def open_page(br, path, init=None, **kw):
    ctx = br.new_context(**kw)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(VT)
    if init:
        pg.add_init_script(init)
    reset()
    pg.goto(BASE + path)
    pg.wait_for_load_state("load")
    pg.errs = errs
    return pg


def settle(pg, ms=150):
    pg.wait_for_timeout(ms)


# ----------------------------------------------------------------------------- router
@t
def router_size_budget(br):
    raw = open(os.path.join(args.assets, "bs-router.js"), "rb").read()
    gz = len(gzip.compress(raw, 9))
    print(f"    bs-router.js {len(raw)} bytes raw, {gz} bytes gzip -9")
    ok(gz < 3072, f"router gzip {gz} >= 3072")
    raw2 = open(os.path.join(args.assets, "bs-prefetch.js"), "rb").read()
    print(f"    bs-prefetch.js {len(raw2)} bytes raw, {len(gzip.compress(raw2, 9))} bytes gzip -9")


@t
def data_scripts_follow_the_page(br):
    # a JSON/data script is an element like any other: it leaves with its page and comes back with it
    # (only executable scripts are deduplicated); bloodstro's island manifest is such a script
    pg = open_page(br, "/")
    ok(pg.evaluate("!!document.getElementById('data-home')"), "home data script missing at start")
    pg.click("#to-a")
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.evaluate("!!document.getElementById('data-a') && !document.getElementById('data-home')"), "data scripts after A")
    pg.go_back()
    pg.wait_for_function("document.title==='Home'")
    settle(pg)
    ok(pg.evaluate("!!document.getElementById('data-home')"), "home data script missing after Back")
    ok(pg.evaluate("JSON.parse(document.getElementById('data-home').textContent).page") == "home")
    ok(pg.evaluate("window.__homeRuns") == 1, "executable head script ran again")
    ok(not pg.errs, pg.errs)


@t
def navigate_api_like_astro(br):
    # Astro navigate(href, { history, info, state, formData })
    pg = open_page(br, "/")
    pg.evaluate("window.__inf=[];document.addEventListener('bs:after-swap',e=>window.__inf.push(e.detail.type+':'+e.detail.info))")
    n0 = pg.evaluate("history.length")
    pg.evaluate("window.bsNavigate('/a.html', {history: 'replace', info: 'from-api'})")
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.evaluate("history.length") == n0, "history: replace added an entry")
    pg.evaluate("window.bsNavigate('/b.html', {state: {k: 7}})")
    pg.wait_for_function("document.title==='Page B'")
    ok(pg.evaluate("history.length") == n0 + 1, "push did not add an entry")
    ok(pg.evaluate("history.state && history.state.state && history.state.state.k") == 7, "state not stored")
    ok(pg.evaluate("window.__inf") == ["replace:from-api", "push:undefined"], pg.evaluate("window.__inf"))
    reset()
    fd = "const f=new FormData();f.append('n','9');window.bsNavigate('/post', {formData: f})"
    pg.evaluate(fd)
    settle(pg, 400)
    ok(any(e["path"] == "/post" and e.get("method") == "POST" for e in log()), log())
    ok(not pg.errs, pg.errs)


@t
def click_swaps_without_reload(br):
    pg = open_page(br, "/")
    pg.evaluate("window.__keep = 42")
    pg.click("#to-a")
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.url.endswith("/a.html"), pg.url)
    ok(pg.inner_text("h1") == "Alpha")
    ok(pg.evaluate("window.__keep") == 42, "full reload happened")
    ok(pg.evaluate("window.__vt") == 1, "startViewTransition not used")
    ok(pg.evaluate("document.documentElement.lang") == "fr" and pg.evaluate("document.documentElement.dataset.theme") == "dark", "html attrs")
    pg.click("#to-home")
    pg.wait_for_function("document.title==='Home'")
    ok(pg.evaluate("document.documentElement.lang") == "en" and pg.evaluate("document.documentElement.dataset.theme") is None, "html attrs reset")
    ok(pg.evaluate("window.__keep") == 42)
    ok(not pg.errs, pg.errs)
    # exactly one request per page, flagged as router fetch
    ps = [e for e in log() if e["path"].endswith(".html") or e["path"] == "/"]
    ok([e["path"] for e in ps] == ["/", "/a.html", "/"], ps)
    ok([e["router"] for e in ps] == [None, "1", "1"], ps)  # initial load is a normal request, then router fetches


@t
def head_merge_styles(br):
    pg = open_page(br, "/")
    c = lambda: pg.evaluate("getComputedStyle(document.querySelector('h1')).color")
    ok(c() == "rgb(1, 2, 3)", c())
    pg.click("#to-a")
    pg.wait_for_function("document.title==='Page A'")
    ok(c() == "rgb(10, 20, 30)", c())
    hrefs = pg.evaluate("[...document.querySelectorAll('link[rel=stylesheet]')].map(l=>l.getAttribute('href'))")
    ok(hrefs == ["/css/a.css"], hrefs)  # old page stylesheet removed, new one added, none duplicated
    ok(pg.evaluate("document.querySelectorAll('script[src=\"/bs-router.js\"]').length") == 1)
    pg.click("#to-b")
    pg.wait_for_function("document.title==='Page B'")
    ok(c() == "rgb(100, 110, 120)", c())


@t
def persist_element_survives(br):
    pg = open_page(br, "/")
    pg.fill("#field", "typed text")
    pg.evaluate("document.querySelector('#field').__mark = 'same-node'")
    pg.evaluate("document.querySelector('#to-a').click()")
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.input_value("#field") == "typed text", "persist lost value")
    ok(pg.evaluate("document.querySelector('#field').__mark") == "same-node", "node was recreated")


@t
def scripts_run_once_unless_rerun(br):
    pg = open_page(br, "/")
    ok(pg.evaluate("window.__homeRuns") == 1)
    pg.click("#to-a")
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.evaluate("[window.__aRuns, window.__aBody, window.__aRerun]") == [1, 1, 1], pg.evaluate("[window.__aRuns, window.__aBody, window.__aRerun]"))
    pg.click("#to-home")
    pg.wait_for_function("document.title==='Home'")
    ok(pg.evaluate("window.__homeRuns") == 1, "home script re-ran without data-bs-rerun")
    pg.evaluate("document.querySelector('#to-a')") 
    pg.click("#to-a")
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.evaluate("[window.__aRuns, window.__aBody, window.__aRerun]") == [1, 1, 2], pg.evaluate("[window.__aRuns, window.__aBody, window.__aRerun]"))


@t
def history_and_scroll_restore(br):
    pg = open_page(br, "/")
    pg.evaluate("window.__keep = 1; window.scrollTo(0, 900)")
    settle(pg, 100)
    pg.evaluate("document.querySelector('#to-a').click()")  # no Playwright scroll-into-view
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.evaluate("scrollY") == 0, "new page not at top")
    pg.go_back()
    pg.wait_for_function("document.title==='Home'")
    settle(pg, 100)
    ok(abs(pg.evaluate("scrollY") - 900) < 5, f"scroll not restored: {pg.evaluate('scrollY')}")
    ok(pg.evaluate("window.__keep") == 1, "back caused full reload")
    pg.go_forward()
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.url.endswith("/a.html") and pg.evaluate("window.__keep") == 1)
    ok(pg.evaluate("history.length") == 3, pg.evaluate("history.length"))


@t
def hash_link_and_anchor(br):
    pg = open_page(br, "/")
    pg.evaluate("window.__keep = 1")
    pg.click("#self-hash")
    settle(pg)
    ok(pg.url.endswith("/#bottom") and pg.evaluate("scrollY") > 1000)
    ok([p for p in paths() if p.endswith(".html") or p == "/"] == ["/"], "same-page hash must not fetch: %s" % paths())
    pg.click("#to-b")  # /b.html#sec: router navigates and scrolls to the id
    pg.wait_for_function("document.title==='Page B'")
    settle(pg, 150)
    ok(pg.evaluate("document.getElementById('sec').getBoundingClientRect().top") < 100, "did not scroll to #sec")
    ok(pg.evaluate("window.__keep") == 1)


@t
def events_and_cancel(br):
    pg = open_page(br, "/")
    pg.evaluate("""window.__ev=[];for(const n of ['before-preparation','before-swap','after-swap','page-load'])
        document.addEventListener('bs:'+n,e=>window.__ev.push(n+':'+(e.detail.newDocument?e.detail.newDocument.title:'-')+':'+e.detail.type))""")
    pg.click("#to-a")
    pg.wait_for_function("document.title==='Page A'")
    settle(pg)
    ev = pg.evaluate("window.__ev")
    ok(ev == ["before-preparation:-:push", "before-swap:Page A:push", "after-swap:Page A:push", "page-load:Page A:push"], ev)
    pg.evaluate("document.addEventListener('bs:before-preparation',e=>e.preventDefault())")
    pg.click("#to-b")
    settle(pg, 300)
    ok(pg.url.endswith("/a.html") and pg.title() == "Page A", "cancel did not stop navigation")


@t
def not_intercepted(br):
    pg = open_page(br, "/")
    pg.evaluate("window.__keep = 1")
    pg.click("#to-a", modifiers=["Shift"])  # new window by browser
    settle(pg, 300)
    ok(pg.url.endswith("/") and pg.evaluate("window.__keep") == 1, "shift-click was intercepted in the opener page")
    with pg.context.expect_page() as np:
        pg.click("#blank")
    np.value.close()
    ok(pg.evaluate("window.__keep") == 1)
    pg.click("#reload")
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.evaluate("window.__keep") is None, "data-bs-reload should do a full navigation")
    pg2 = open_page(br, "/")
    pg2.evaluate("window.__keep = 1")
    pg2.click("#txt")
    pg2.wait_for_function("location.pathname==='/file.txt'")
    ok(pg2.evaluate("window.__keep") is None, "non-html response must fall back to full navigation")


@t
def error_page_is_swapped(br):
    pg = open_page(br, "/")
    pg.evaluate("window.__keep = 1")
    pg.click("#missing")
    pg.wait_for_function("document.title==='Not found'")
    ok(pg.inner_text("h1") == "404 here" and pg.evaluate("window.__keep") == 1)
    ok(pg.url.endswith("/nope.html"))


@t
def latest_navigation_wins(br):
    pg = open_page(br, "/")
    pg.evaluate("window.__keep = 1")
    pg.click("#slow")  # 700ms response
    pg.wait_for_timeout(100)
    pg.evaluate("window.bsNavigate('/b.html')")
    pg.wait_for_function("document.title==='Page B'")
    pg.wait_for_timeout(900)
    ok(pg.title() == "Page B" and pg.url.endswith("/b.html"), "stale response overwrote the newer navigation: " + pg.title())
    ok(pg.evaluate("window.__keep") == 1)


@t
def forms_get_and_post(br):
    pg = open_page(br, "/")
    pg.evaluate("window.__keep = 1")
    pg.click("#fget button")
    pg.wait_for_function("document.title==='Search'")
    ok("/search.html?q=blood" in pg.url, pg.url)
    ok(pg.evaluate("window.__keep") == 1, "GET form caused full reload")
    pg.go_back()
    pg.wait_for_function("document.title==='Home'")
    pg.click("#fpost button")
    pg.wait_for_function("document.title==='Posted'")
    ok("('n', '7')" in pg.inner_text("h1"), pg.inner_text("h1"))
    ok(pg.evaluate("window.__keep") == 1)
    ok(any(e["method"] == "POST" and e["router"] == "1" for e in log()))


@t
def announcer_and_focus(br):
    pg = open_page(br, "/")
    pg.click("#to-a")
    pg.wait_for_function("document.title==='Page A'")
    pg.wait_for_function("document.getElementById('bs-a') && document.getElementById('bs-a').textContent==='Page A'")
    ok(pg.evaluate("document.getElementById('bs-a').getAttribute('aria-live')") == "assertive")
    ok(pg.evaluate("document.activeElement === document.body"))


@t
def works_without_view_transitions(br):
    pg = open_page(br, "/", init="delete Document.prototype.startViewTransition; document.startViewTransition = undefined")
    ok(pg.evaluate("typeof document.startViewTransition") == "undefined")
    pg.evaluate("window.__keep = 5")
    pg.click("#to-a")
    pg.wait_for_function("document.title==='Page A'")
    ok(pg.evaluate("window.__keep") == 5)


# ----------------------------------------------------------------------------- prefetch
def pf_paths():
    return [e["path"] for e in log() if e["path"].startswith("/t/")]


@t
def prefetch_hover_delay(br):
    pg = open_page(br, "/pf.html")
    hv = lambda: [p for p in pf_paths() if p == "/t/hover.html"]
    pg.evaluate("(()=>{const a=document.getElementById('h');a.dispatchEvent(new MouseEvent('mouseover',{bubbles:true}));setTimeout(()=>a.dispatchEvent(new MouseEvent('mouseout',{bubbles:true})),30)})()")
    settle(pg, 300)
    ok(hv() == [], "prefetched although the pointer left early: %s" % pf_paths())
    pg.evaluate("window.__t0=performance.now();document.getElementById('h').dispatchEvent(new MouseEvent('mouseover',{bubbles:true}))")
    settle(pg, 40)
    ok(hv() == [], "hover prefetch fired before the delay")
    settle(pg, 300)
    ok(hv() == ["/t/hover.html"], pf_paths())
    e = [x for x in log() if x["path"] == "/t/hover.html"][0]
    ok(e["purpose"] == "prefetch", e)  # <link rel=prefetch> in Chromium sends Sec-Purpose: prefetch
    pg.mouse.move(400, 400)
    pg.hover("#h")
    settle(pg, 300)
    ok(hv() == ["/t/hover.html"], "same URL fetched twice: %s" % pf_paths())


@t
def prefetch_tap(br):
    pg = open_page(br, "/pf.html")
    box = pg.locator("#t").bounding_box()
    pg.mouse.move(box["x"] + 2, box["y"] + 2)
    pg.mouse.down()
    settle(pg, 250)
    ok("/t/tap.html" in pf_paths(), "tap (pointerdown) did not prefetch: %s" % pf_paths())
    pg.mouse.up()


@t
def prefetch_load_and_filters(br):
    pg = open_page(br, "/pf.html")
    settle(pg, 500)
    got = sorted(pf_paths())
    ok(got == ["/t/load1.html", "/t/load2.html", "/t/vtop.html"], got)  # vtop is in view; not: ext, current page, _blank, off, hover, vbottom
    ok("/pf.html" not in [e["path"] for e in log()][1:], "current page re-fetched")


@t
def prefetch_viewport(br):
    pg = open_page(br, "/pf.html")
    settle(pg, 700)
    ok("/t/vtop.html" in pf_paths(), pf_paths())
    ok("/t/vbottom.html" not in pf_paths(), "off-screen link prefetched")
    pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    settle(pg, 700)
    ok("/t/vbottom.html" in pf_paths(), pf_paths())
    pg2 = open_page(br, "/pf.html")
    pg2.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    pg2.evaluate("window.scrollTo(0, 0)")  # scrolled past before the 300ms timer: must cancel
    settle(pg2, 700)
    ok("/t/vbottom.html" not in pf_paths(), "link that left the viewport before the delay was prefetched")


@t
def prefetch_default_strategy_from_meta(br):
    pg = open_page(br, "/pf.html")
    pg.hover("#dflt")
    settle(pg, 300)
    ok("/t/default.html" in pf_paths(), pf_paths())
    pg.hover("#off")
    settle(pg, 300)
    ok("/t/off.html" not in pf_paths(), "data-bs-prefetch=false was prefetched")


@t
def prefetch_save_data(br):
    init = "Object.defineProperty(navigator,'connection',{value:{saveData:true,effectiveType:'4g'},configurable:true})"
    pg = open_page(br, "/pf.html", init=init)
    pg.hover("#h")
    pg.mouse.move(2, 2)
    box = pg.locator("#t").bounding_box()
    pg.mouse.move(box["x"] + 2, box["y"] + 2)
    settle(pg, 300)
    ok(pf_paths() == [], "hover prefetched under Save-Data: %s" % pf_paths())
    # tap ignores the slow connection, as Astro's tap strategy does
    pg.mouse.down()
    settle(pg, 800)
    ok(pf_paths() == ["/t/tap.html"], "tap under Save-Data: %s" % pf_paths())
    pg.mouse.move(700, 500)
    pg.mouse.up()
    ok(pg.evaluate("window.bsPrefetch('/t/hover.html')") is False)
    # Astro's option name; `force` is the old one
    ok(pg.evaluate("window.bsPrefetch('/t/hover.html',{ignoreSlowConnection:true, eagerness:'immediate'})") is True)
    settle(pg, 300)
    ok(pf_paths() == ["/t/tap.html", "/t/hover.html"], pf_paths())
    ok(pg.evaluate("window.bsPrefetch('/t/load1.html',{force:true})") is True)
    pg = open_page(br, "/pf.html", init="Object.defineProperty(navigator,'connection',{value:{saveData:false,effectiveType:'2g'},configurable:true})")
    settle(pg, 500)
    ok(pf_paths() == [], "prefetched on 2g: %s" % pf_paths())


@t
def prefetch_speculation_rules(br):
    # <meta name="bs-prefetch-prerender"> (Astro experimental.clientPrerender): hovering a link adds a
    # <script type="speculationrules"> with the URL; Chromium then requests it (Sec-Purpose: prefetch)
    pg = open_page(br, "/spec.html")
    ok(pg.evaluate("HTMLScriptElement.supports('speculationrules')"), "Chromium without speculation rules")
    pg.hover("#h")
    pg.wait_for_function("document.querySelectorAll('script[type=speculationrules]').length == 1", timeout=3000)
    rules = pg.evaluate("JSON.parse(document.querySelector('script[type=speculationrules]').textContent)")
    want = BASE + "/t/hover.html"
    ok(rules == {"prerender": [{"source": "list", "urls": [want], "eagerness": "immediate"}],
                 "prefetch": [{"source": "list", "urls": [want], "eagerness": "immediate"}]}, rules)
    pg.mouse.move(700, 500)
    pg.hover("#h")
    settle(pg, 600)
    ok(pg.evaluate("document.querySelectorAll('script[type=speculationrules]').length") == 1, "second hover added rules again")
    ok("/t/hover.html" in paths("/t/"), "no request for the speculated URL: %s" % paths("/t/"))
    ok(pg.evaluate("window.bsPrefetch('/t/tap.html', {eagerness: 'moderate'})") is True)
    ok(pg.evaluate("JSON.parse(document.querySelectorAll('script[type=speculationrules]')[1].textContent).prefetch[0].eagerness") == "moderate")
    # opt-out still wins
    pg.hover("#off")
    settle(pg, 300)
    ok(pg.evaluate("document.querySelectorAll('script[type=speculationrules]').length") == 2, "data-bs-prefetch=false link speculated")
    ok(not pg.errs, pg.errs)


@t
def prefetch_private_after_logout(br):
    pg = open_page(br, "/pfr.html")
    pg.evaluate("document.cookie = 'member=alice; path=/'")
    with pg.expect_request_finished(lambda r: r.url == BASE + "/member"):
        pg.evaluate("window.bsPrefetch('/member', {force:true})")
    pg.evaluate("document.cookie = 'member=; max-age=0; path=/'")
    pg.evaluate("window.bsNavigate('/member')")
    pg.wait_for_function("document.title === 'Guest'", timeout=3000)
    ok(paths("/member") == ["/member", "/member"])
    ok(not pg.errs, pg.errs)


@t
def prefetch_feeds_router(br):
    pg = open_page(br, "/pfr.html")
    pg.evaluate("window.__keep = 1")
    with pg.expect_request_finished(lambda r: r.url == BASE + "/t/dest.html"):
        pg.hover("#go")
    settle(pg, 200)
    ok(paths("/t/") == ["/t/dest.html"])
    e = [x for x in log() if x["path"] == "/t/dest.html"][0]
    ok(e["pf"] == "1" and e["router"] == "1", e)
    pg.click("#go")
    pg.wait_for_function("document.title==='T dest'")
    ok(pg.evaluate("window.__keep") == 1)
    ok(paths("/t/") == ["/t/dest.html"], "navigation re-fetched a prefetched page: %s" % paths("/t/"))
    # tap, then navigate: the prefetch started on pointerdown is reused by the click
    pg.go_back()
    pg.wait_for_function("document.title==='PF+router'")
    settle(pg, 500)  # the UA cross-fade overlay swallows pointer events until the transition ends
    box = pg.locator("#go2").bounding_box()
    pg.mouse.move(box["x"] + 2, box["y"] + 2)
    pg.mouse.down(); pg.mouse.up()
    pg.wait_for_function("document.title==='T dest2'")
    ok(paths("/t/dest2.html") == ["/t/dest2.html"], paths("/t/dest2.html"))


def main():
    sel = [f for f in TESTS if not args.only or args.only in f.__name__]
    fails = 0
    with sync_playwright() as p:
        br = p.chromium.launch()
        for f in sel:
            t0 = time.time()
            try:
                f(br)
                print(f"PASS {f.__name__} ({time.time() - t0:.1f}s)")
            except Exception:
                fails += 1
                print(f"FAIL {f.__name__}")
                traceback.print_exc()
        br.close()
    print(f"{len(sel) - fails}/{len(sel)} passed")
    sys.exit(1 if fails else 0)


main()
