"""Compiler: `transition:name`, `transition:animate`, `transition:persist`. The same template is built with Astro 7.5.3; the
transition names, animation names, durations and persist ids that Astro writes must be the ones Bloodstro writes
(attribute and scope names differ: `data-astro-transition-scope` / `data-astro-transition-persist` vs `data-bs-ts` / `data-bs-persist`)."""
import json, os, re, subprocess
from lib import *
import _cmp

DOC = "docs.astro.build/en/guides/view-transitions/#naming-a-transition"


def with_css(site, html):
    """Our page with its linked stylesheets inlined (static transition CSS is hoisted into the page stylesheet)."""
    extra = ""
    for href in re.findall(r'<link rel="stylesheet" href="([^"]+)"', html):
        extra += "<style>%s</style>" % site.get(href).text
    return html + extra


def facts(html, astro, full=False):
    """Names and animations of every element, in document order, independent of hashes and whitespace."""
    css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
    css = re.sub(r"\s+", "", css)
    names = re.findall(r"view-transition-name:([^;}]+)", css)
    # a rule per element: ::view-transition-old(NAME){...animation-name:A,B...}
    anims = []
    for m in re.finditer(r"([^{}]*)::view-transition-(old|new|group)\(([^)]+)\)\{([^}]*)\}", css):
        pre, image, nm, body = m.groups()
        back = "back" in pre
        an = re.search(r"animation-name:([^;]+)", body)
        dur = re.search(r"animation-duration:([^;]+)", body)
        # full: every animation-* declaration, so easing, delay, fill mode, direction and name lists are compared too
        decl = ";".join(sorted("%s:%s" % (k, v) for k, v in re.findall(r"(animation-[a-z-]+):([^;]+)", body))) if full else ""
        anims.append((nm if not nm.startswith("astro-") and not nm.startswith("bs-t") else "<auto>", image, back,
                      an.group(1).replace("astro", "").replace("bs", "") if an else ("none" if "animation:none" in body else ""),
                      dur.group(1) if dur else "", decl))
    # a backwards rule equal to the forwards one (Astro writes both for fade) says nothing new
    fwd = {(a[0], a[1], a[3], a[4], a[5]) for a in anims if not a[2]}
    anims = [a for a in anims if not (a[2] and (a[0], a[1], a[3], a[4], a[5]) in fwd)]
    pers = re.findall(r'data-(?:astro-transition|bs)-persist="([^"]*)"', html)
    pers = ["<auto>" if p.startswith(("astro-", "bs-p")) else p for p in pers]
    pprops = re.findall(r"data-(?:astro-transition|bs)-persist-props(?:=\"([^\"]*)\")?", html)
    scopes = len(re.findall(r'data-(?:astro-transition-scope|bs-ts)="', re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.S)))
    return dict(names=["<auto>" if n.startswith(("astro-", "bs-t")) else n for n in names], anims=sorted(anims), persist=pers, persist_props=pprops, scopes=scopes)


ITEMS = [
    dict(id="t_name", astro='<div transition:name="hero">x</div>', blood='<div transition:name="hero">x</div>', cite=DOC),
    dict(id="t_name_special", astro='<div transition:name="a b.c_d">x</div>', blood='<div transition:name="a b.c_d">x</div>',
         cite="Astro re-encodes names to valid CSS identifiers (reEncode)"),
    dict(id="t_animate_slide", astro='<div transition:animate="slide">x</div>', blood='<div transition:animate="slide">x</div>',
         cite="docs.astro.build/en/guides/view-transitions/#built-in-animation-directives"),
    dict(id="t_animate_fade_named", astro='<main transition:name="m" transition:animate="fade">x</main>', blood='<main transition:name="m" transition:animate="fade">x</main>'),
    dict(id="t_animate_none", astro='<div transition:animate="none">x</div>', blood='<div transition:animate="none">x</div>'),
    dict(id="t_animate_initial", astro='<div transition:animate="initial">x</div>', blood='<div transition:animate="initial">x</div>'),
    dict(id="t_fade_duration_str", front_astro='import { fade } from "astro:transitions"', front_blood="",
         astro='<div transition:animate={fade({ duration: "0.4s" })}>x</div>', blood='<div transition:animate={fade({ duration: "0.4s" })}>x</div>',
         cite="docs.astro.build/en/guides/view-transitions/#customizing-animations: fade({ duration })"),
    dict(id="t_fade_duration_num", front_astro='import { fade } from "astro:transitions"', front_blood="",
         astro='<div transition:animate={fade({ duration: 250 })}>x</div>', blood='<div transition:animate={fade({ duration: 250 })}>x</div>'),
    dict(id="t_slide_duration", front_astro='import { slide } from "astro:transitions"', front_blood="",
         astro='<div transition:name="s" transition:animate={slide({ duration: "300ms" })}>x</div>',
         blood='<div transition:name="s" transition:animate={slide({ duration: "300ms" })}>x</div>'),
    dict(id="t_persist", astro='<div transition:persist>x</div>', blood='<div transition:persist>x</div>',
         cite="docs.astro.build/en/guides/view-transitions/#maintaining-state"),
    dict(id="t_persist_named", astro='<audio transition:persist="player" controls></audio>', blood='<audio transition:persist="player" controls></audio>'),
    dict(id="t_dynamic_name", front_astro="const ids = ['a', 'b']", front_blood='let ids: Vec<str> = ["a", "b"]',
         astro="<ul>{ids.map(i => <li transition:name={`item-${i}`}>{i}</li>)}</ul>",
         blood='<ul>{ids.map { i => <li transition:name={"item-${i}"}>{i}</li> }}</ul>', cite="transition:name takes an expression"),
    dict(id="t_obj_pair", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { old: { name: 'a', duration: '0.5s', easing: 'ease-in' }, new: { name: 'b', duration: 250, delay: '10ms', fillMode: 'both', direction: 'reverse' } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { old: { name: "a", duration: "0.5s", easing: "ease-in" }, new: { name: "b", duration: 250, delay: "10ms", fillMode: "both", direction: "reverse" } } }}>x</div>',
         cite="docs.astro.build/en/guides/view-transitions/#custom-animations: TransitionDirectionalAnimations"),
    dict(id="t_obj_back", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { old: { name: 'a' }, new: { name: 'b' } }, backwards: { old: { name: 'c', duration: '1s' }, new: { name: 'd', duration: '1s' } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { old: { name: "a" }, new: { name: "b" } }, backwards: { old: { name: "c", duration: "1s" }, new: { name: "d", duration: "1s" } } }}>x</div>'),
    dict(id="t_obj_list", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { old: [{ name: 'a', duration: '1s' }, { name: 'b', duration: '2s', easing: 'linear' }], new: { name: 'c' } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { old: [{ name: "a", duration: "1s" }, { name: "b", duration: "2s", easing: "linear" }], new: { name: "c" } } }}>x</div>',
         cite="an image takes one animation or a list; each property lists one value per animation"),
    dict(id="t_obj_group_custom", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { group: { name: 'g', duration: '0.3s' } }, swipe: { old: { name: 's' } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { group: { name: "g", duration: "0.3s" } }, swipe: { old: { name: "s" } } }}>x</div>',
         cite="any image (group) and any direction name is written"),
    dict(id="t_obj_zero", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { old: { name: 'a', duration: 0, delay: 0 } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { old: { name: "a", duration: 0, delay: 0 } } }}>x</div>',
         cite="stringifyAnimations skips falsy duration and delay"),
    dict(id="t_unknown_animate", astro='<div transition:name="o" transition:animate="bounce">x</div>', blood='<div transition:name="o" transition:animate="bounce">x</div>',
         cite="renderTransition: an unknown animation name adds only the view-transition-name rule"),
    dict(id="t_persist_props", astro="<div transition:persist-props>a</div>", blood="<div transition:persist-props>a</div>",
         cite="docs.astro.build/en/guides/view-transitions/#transitionpersist-props"),
    dict(id="t_persist_props_value", astro='<div transition:persist transition:persist-props="false">a</div><div transition:persist="k" transition:persist-props={true}>b</div>',
         blood='<div transition:persist transition:persist-props="false">a</div><div transition:persist="k" transition:persist-props={true}>b</div>'),
    dict(id="t_persist_uses_name", astro='<div transition:persist transition:name="player">a</div>', blood='<div transition:persist transition:name="player">a</div>',
         cite="the persist id is the transition name when there is one"),
]


def fn_for(it, tw):
    def fn(s):
        r = s.get("/" + it["id"])
        if r.status != 200:
            return False, "status %d: %s" % (r.status, r.text[:200])
        ours = facts(with_css(s, r.text), False, it.get("full", False))
        want = tw.pages.get(it["id"])
        if want is None:
            return False, "Astro twin did not build: " + tail(tw.log)
        theirs = facts(want, True, it.get("full", False))
        return ours == theirs, "ours=%r | astro=%r" % (ours, theirs)
    return fn


HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
NAV = {
    "src/pages/a.bstro": '---\n---\n<html><head><title>A</title></head><body><h1 id="h">Page A</h1><input id="q" transition:persist="q" transition:name="q"><div id="pp" props="1" transition:persist="pp"></div><div id="pk" props="1" transition:persist="pk" transition:persist-props></div><a id="go" href="/b">to b</a></body></html>\n',
    "src/pages/b.bstro": '---\n---\n<html><head><title>B</title></head><body><h1 id="h">Page B</h1><input id="q" transition:persist="q" transition:name="q"><div id="pp" props="2" transition:persist="pp"></div><div id="pk" props="2" transition:persist="pk" transition:persist-props></div><a href="/a">to a</a></body></html>\n',
}


def nav_suite():
    s = Site("ctrans-nav", NAV, output="server", config_extra="        view_transitions: true")
    su = Suite(s, "compiler_transition", "extras/assets/bs-router.js (data-bs-persist, data-bs-direction), cli/src/codegen.blood")
    cache = {}

    def probe(site):
        if "r" not in cache:
            r = subprocess.run([PY, os.path.join(HERE, "_transition_browser.py"), "http://127.0.0.1:%d" % s.port], capture_output=True, text=True, timeout=120)
            cache["r"] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-400:]}
        return cache["r"]
    su.t("transition:persist keeps the same element and its value across a router navigation", "docs.astro.build/en/guides/view-transitions/#maintaining-state",
         "same DOM node, value kept, no full reload",
         lambda site: (lambda v: (v.get("same_node") is True and v.get("value_kept") == "hello" and v.get("no_reload") is True and not v.get("errors"), v))(probe(site)), browser=True)
    su.t("a kept element takes the new page's props unless it has transition:persist-props", "astro 7.5.3 swap-functions.js swapBodyElement shouldCopyProps",
         "props 2 on the plain kept element, props 1 on the one with transition:persist-props",
         lambda site: (lambda v: (v.get("props_copied") == "2" and v.get("props_kept") == "1" and not v.get("errors"), v))(probe(site)), browser=True)
    su.t("the router tells animations the direction", "Astro sets data-astro-transition=forward|back on <html> during the transition",
         "forward on a click, back on history back, attribute removed afterwards",
         lambda site: (lambda v: ("forward" in v.get("dirs", []) and "back" in v.get("dirs", []) and v.get("after_clear") is False, v))(probe(site)), browser=True)
    return su


U14_CITE = "astro 7.5.3 astro:transitions/client + ClientRouter.astro"
U14_SCRIPT = '<script>\nimport * as U from "astro:transitions/client"\nwindow.__u14 = U\n</script>\n'
U14_BODY_A = ("""<h1 id="h">Page A</h1>
<a id="go-b" href="/b">to b</a>
<a id="go-rep" href="/b" data-astro-history="replace">rep b</a>
<a id="go-reload" href="/b" data-astro-reload="true">reload b</a>
<form id="fg" action="/search" method="get"><input name="q" value="hello world"><button id="fgbtn" type="submit">s</button></form>
<form id="fp" action="/post" method="post"><input name="n" value="42"><button id="fpbtn" type="submit">p</button></form>
<form id="fpu" action="/post" method="post" enctype="application/x-www-form-urlencoded"><input name="n" value="42"><button id="fpubtn" type="submit">pu</button></form>""")

PREP_KEYS = ["type", "detailUndef", "cancelable", "bubbles", "isCE", "isEv", "fromP", "toP", "dir", "navType", "newDocNode",
             "infoK", "sigAbort", "loaderType", "instPrep", "hasVTProp"]
SWAP_KEYS = ["type", "detailUndef", "cancelable", "bubbles", "isCE", "isEv", "fromP", "toP", "dir", "navType", "newDocNode",
             "vtType", "vtSkip", "swapType", "hasFD", "hasLoader", "instSwap"]
Astro_SEQ = ["astro:before-preparation", "astro:after-preparation", "astro:before-swap", "astro:after-swap", "astro:page-load"]


def _pick(d, keys):
    return {k: d.get(k) for k in keys} if d else {}


def _ev(r, name):
    for e in r.get("evs", []):
        if e.get("name") == name:
            return e
    return {}


def _seq(r):
    return [e["name"] for e in r.get("evs", [])]


def client_suite():
    """U14: `astro:transitions/client` bundling and ClientRouter lifecycle/events/history/forms vs real Astro 7.5.3 in Chromium."""
    import atexit, http.server, threading

    tw = Twin("ctrans-u14")

    def astro_page(title, body):
        return "---\nimport { ClientRouter } from \"astro:transitions\"\n---\n<html><head><title>%s</title><ClientRouter /></head><body>%s%s</body></html>\n" % (title, body, U14_SCRIPT)

    apages = {"a": astro_page("A", U14_BODY_A), "b": astro_page("B", '<h1 id="h">Page B</h1><a href="/a">to a</a>'),
              "search": astro_page("Search", '<h1 id="h">Search</h1>')}
    tw.build({}, apages)
    # If this run uses TMP from lib (always imported via `from lib import *`), serve tw.dir/dist on an ephemeral port.
    dist = os.path.join(tw.dir, "dist")
    state = {"httpd": None}

    def ensure_astro():
        if not tw.built:
            raise RuntimeError("Astro u14 twin failed to build: " + tail(tw.log)[-600:])
        if state["httpd"] is not None:
            return "http://127.0.0.1:%d" % state["httpd"].server_address[1]
        root = dist

        class AH(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body, ct):
                b = body if isinstance(body, bytes) else body.encode()
                self.send_response(code)
                self.send_header("content-type", ct)
                self.send_header("content-length", str(len(b)))
                self.end_headers()
                try:
                    self.wfile.write(b)
                except OSError:
                    pass

            def do_GET(self):
                p = self.path.split("?")[0].split("#")[0]
                cand = [os.path.join(root, p.lstrip("/")), os.path.join(root, p.lstrip("/"), "index.html"),
                        os.path.join(root, p.strip("/") + ".html")]
                if p == "/":
                    cand.insert(0, os.path.join(root, "index.html"))
                for f in cand:
                    if os.path.isfile(f):
                        ext = f.rsplit(".", 1)[-1] if "." in f else ""
                        ct = {"js": "text/javascript", "mjs": "text/javascript", "css": "text/css", "html": "text/html"}.get(ext, "application/octet-stream")
                        return self._send(200, open(f, "rb").read(), ct)
                return self._send(404, "not found", "text/plain")

            def do_POST(self):
                n = int(self.headers.get("content-length", 0))
                self.rfile.read(n)
                html = ('<!doctype html><html><head><title>Post</title>'
                        '<meta name="astro-view-transitions-enabled" content="true"></head>'
                        '<body><h1 id="h">Posted</h1></body></html>')
                return self._send(200, html, "text/html; charset=utf-8")

        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), AH)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        state["httpd"] = httpd
        atexit.register(httpd.shutdown)
        return "http://127.0.0.1:%d" % httpd.server_address[1]

    post_html = ('<!doctype html><html><head><title>Post</title>'
                 '<meta name="astro-view-transitions-enabled" content="true"></head>'
                 '<body><h1 id="h">Posted</h1></body></html>')
    ep = ('namespace site.post\n\npub const prerender: bool = false\n\n'
          'pub fn post(ctx: bloodstro.rt.Ctx) -> http.Response {\n'
          '    bloodstro.rt.text_response(200, "text/html; charset=utf-8", "' + post_html.replace('"', chr(92) + '"') + '")\n}\n')
    bfiles = {
        "src/pages/a.bstro": "---\n---\n<html><head><title>A</title></head><body>" + U14_BODY_A + U14_SCRIPT + "</body></html>\n",
        "src/pages/b.bstro": "---\n---\n<html><head><title>B</title></head><body><h1 id=\"h\">Page B</h1><a href=\"/a\">to a</a>" + U14_SCRIPT + "</body></html>\n",
        "src/pages/search.bstro": "---\n---\n<html><head><title>Search</title></head><body><h1 id=\"h\">Search</h1></body></html>\n",
        "src/pages/post.blood": ep,
    }
    s = Site("ctrans-u14", bfiles, output="server", config_extra="        view_transitions: true")
    su = Suite(s, "compiler_transition", "extras/assets/bs-router.js, cli/src/transitionsclient.blood, cli/src/jsbundle.blood")
    probe_path = os.path.join(HERE, "_compiler_u14_browser.py")
    cache = {}

    def run_probe(url):
        r = subprocess.run([PY, probe_path, url], capture_output=True, text=True, timeout=240)
        if r.returncode != 0:
            return {"fatal": (r.stderr or r.stdout)[-500:]}
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except Exception as e:
            return {"fatal": "bad probe output: %s (%r)" % (r.stdout[-300:], e)}

    def side(which, site=None):
        if which not in cache:
            url = ensure_astro() if which == "astro" else "http://127.0.0.1:%d" % (site or s).port
            cache[which] = run_probe(url)
        return cache[which]

    def scenario_pair(scen, check, extra=None):
        def fn(site):
            a = side("astro", site)
            o = side("bs", site)
            if "fatal" in a or "fatal" in o:
                return False, {"astro": a.get("fatal"), "bs": o.get("fatal")}
            ar, orr = a.get(scen, {}), o.get(scen, {})
            if "error" in ar or "error" in orr:
                return False, {"astro": ar, "bs": orr}
            ok, diff = check(orr, ar)
            if extra:
                ok2, extra_info = extra(orr, ar)
                ok = ok and ok2
                if not ok2:
                    diff = {"check": diff, "extra": extra_info}
            return ok, {"ours": diff if not ok else "matches", "astro_ok": ok, "pages_err": [len(orr.get("pageerrors", [])), len(ar.get("pageerrors", []))]}
        return fn

    def eq_keys(keys, top_keys=()):
        def check(o, a):
            diffs = {}
            for k in top_keys:
                if o.get(k) != a.get(k):
                    diffs[k] = [o.get(k), a.get(k)]
            return (not diffs and not o.get("pageerrors") and not a.get("pageerrors")), diffs
        return check

    def prep_check(extra_check=None):
        def check(o, a):
            po, pa = _ev(o, "astro:before-preparation"), _ev(a, "astro:before-preparation")
            d = {}
            for k in PREP_KEYS:
                if po.get(k) != pa.get(k):
                    d["prep." + k] = [po.get(k), pa.get(k)]
            if _seq(o) != _seq(a):
                d["seq"] = [_seq(o), _seq(a)]
            if extra_check:
                for k, v in extra_check(o, a).items():
                    if v[0] != v[1]:
                        d[k] = list(v)
            return (not d and not o.get("pageerrors") and not a.get("pageerrors")), d
        return check

    # 1. exports and swapFunctions shape (plus getFallback required by the U14 spec)
    def exports_fn(site):
        a = side("astro", site).get("exports", {})
        o = side("bs", site).get("exports", {})
        common_keys = ["uPresent", "svType", "svVal", "enType", "enVal", "navType", "c1", "c2", "swapKeys", "swapFnOk"]
        diffs = {k: [o.get(k), a.get(k)] for k in common_keys if o.get(k) != a.get(k)}
        fb_ok = o.get("fbType") == "function" and o.get("fbVal") == "animate"
        expected_swap = sorted(["deselectScripts", "swapRootAttributes", "swapHeadElements", "swapBodyElement", "saveFocus"])
        swap_ok = o.get("swapKeys") == expected_swap and o.get("swapFnOk") is True and o.get("enVal") is True and o.get("svType") == "boolean"
        ok = not diffs and fb_ok and swap_ok and not o.get("pageerrors") and not a.get("pageerrors")
        return ok, {"diffs": diffs, "ours": o, "astro_fallback": [a.get("fbType"), a.get("fbVal")]}
    su.t("astro:transitions/client exports and swapFunctions match Astro 7.5.3", U14_CITE,
         "boolean supportsViewTransitions, transitionEnabledOnThisPage() true, navigate, classes, exact 5 swapFunctions keys; getFallback() 'animate'",
         exports_fn, browser=True)

    su.t("link click fires Astro lifecycle events in order with before-preparation fields",
         U14_CITE, "astro:before-preparation/after-preparation/before-swap/after-swap/page-load; fields on event, detail undefined, instanceof module classes",
         scenario_pair("link", prep_check(lambda o, a: {
             "prep.srcTag": (_pick(_ev(o, "astro:before-preparation"), ["srcTag"]).get("srcTag"), _pick(_ev(a, "astro:before-preparation"), ["srcTag"]).get("srcTag")),
         })), browser=True)

    def link_swap_fn(site):
        a = side("astro", site).get("link", {})
        o = side("bs", site).get("link", {})
        so, sa = _ev(o, "astro:before-swap"), _ev(a, "astro:before-swap")
        diffs = {k: [so.get(k), sa.get(k)] for k in SWAP_KEYS if so.get(k) != sa.get(k)}
        ok = (not diffs and _seq(o) == _seq(a) and o.get("path") == "/b" and o.get("title") == "B" and o.get("h1") == "Page B"
              and not o.get("pageerrors") and not a.get("pageerrors"))
        return ok, {"diffs": diffs, "seq": [_seq(o), _seq(a)], "path": o.get("path"), "title": o.get("title"), "swapkeys_sample": {k: so.get(k) for k in SWAP_KEYS}}
    su.t("astro:before-swap carries viewTransition, writable swap, direction, no formData/loader",
         U14_CITE, "viewTransition object, typeof swap == function, formData/loader absent, instanceof TransitionBeforeSwapEvent, body swapped",
         link_swap_fn, browser=True)

    def bs_compat_link(site):
        o = side("bs", site).get("link", {})
        names = [e["name"] for e in o.get("bs", [])]
        want = ["before-preparation", "before-swap", "after-swap", "page-load"]
        ok = (names == want and all(e["hasDetailFromTo"] and e["typeVal"] == "push" for e in o.get("bs", []))
              and o.get("sentinel") is None and not o.get("pageerrors"))
        return ok, {"bs": o.get("bs"), "names": names}
    su.t("bs:* CustomEvents still fire alongside astro:* events", "Bloodstro extras/assets/bs-router.js bs:* compatibility",
         "bs:before-preparation/before-swap/after-swap/page-load with detail.from/to/type push", bs_compat_link, browser=True)

    def replace_check(o, a):
        return {k: v for k, v in {
            "path": (o.get("path"), a.get("path")),
            "pushN": (o.get("pushN"), a.get("pushN")),
            "prepNav": (_ev(o, "astro:before-preparation").get("navType"), _ev(a, "astro:before-preparation").get("navType")),
            "pushIsZero": (o.get("pushN"), 0),
        }.items() if v[0] != v[1]}
    su.t('data-astro-history="replace" replaces history with navigationType replace', U14_CITE,
         "no pushState, navigationType replace, lands on /b",
         scenario_pair("replace", prep_check(replace_check)), browser=True)

    for scen, dname, ntype in [("back", "back", "traverse"), ("forward", "forward", "traverse")]:
        def tcheck(o, a, dname=dname, ntype=ntype):
            po, pa = _ev(o, "astro:before-preparation"), _ev(a, "astro:before-preparation")
            return {k: v for k, v in {
                "dir": (po.get("dir"), pa.get("dir")), "dirVal": (po.get("dir"), dname),
                "nav": (po.get("navType"), pa.get("navType")), "navVal": (po.get("navType"), ntype),
            }.items() if v[0] != v[1]}
        su.t("history %s navigation reports direction=%s and navigationType=%s" % (scen, dname, ntype), U14_CITE,
             "before-preparation direction=%s, navigationType=traverse" % dname,
             scenario_pair(scen, prep_check(tcheck)), browser=True)

    def get_form_check(o, a):
        po, pa = _ev(o, "astro:before-preparation"), _ev(a, "astro:before-preparation")
        return {k: v for k, v in {
            "path": (o.get("path"), a.get("path")), "search": (o.get("path"), "/search?q=hello+world"),
            "fd": (po.get("fd"), pa.get("fd")), "fdUndef": (po.get("fd"), "undefined"),
        }.items() if v[0] != v[1]}
    su.t("GET form submits through the router into URL search", U14_CITE,
         "client navigation to /search?q=hello+world, no formData on before-preparation",
         scenario_pair("form_get", prep_check(get_form_check)), browser=True)

    for scen, ct in [("form_post", "multipart/form-data"), ("form_post_urlenc", "application/x-www-form-urlencoded")]:
        def pcheck(o, a, ct=ct):
            po, pa = _ev(o, "astro:before-preparation"), _ev(a, "astro:before-preparation")
            pr_o = [(p["ct"], p["hasVal"]) for p in o.get("posts", [])]
            pr_a = [(p["ct"], p["hasVal"]) for p in a.get("posts", [])]
            return {k: v for k, v in {
                "path": (o.get("path"), a.get("path")), "title": (o.get("title"), a.get("title")),
                "fd": (po.get("fd"), pa.get("fd")), "fdType": (po.get("fd"), "FormData"), "fdN": (po.get("fdN"), "42"),
                "req": (pr_o, pr_a), "ct": (pr_o[0][0] if pr_o else None, ct),
            }.items() if v[0] != v[1]}
        su.t("POST form router body encoding (%s)" % ct, U14_CITE,
             "FormData on before-preparation, POST body content-type " + ct + ", HTML response swapped",
             scenario_pair(scen, prep_check(pcheck)), browser=True)

    def nav_api_check(o, a):
        po = _ev(o, "astro:before-preparation")
        return {k: v for k, v in {
            "path": (o.get("path"), a.get("path")), "seq": (_seq(o), _seq(a)),
            "infoK": (po.get("infoK"), _ev(a, "astro:before-preparation").get("infoK")),
            "infoVal": (po.get("infoK"), 5), "srcNull": (po.get("srcTag"), None),
        }.items() if v[0] != v[1]}
    su.t("navigate() from astro:transitions/client performs a client navigation with info", U14_CITE,
         "client nav to /b, info {k:5} on before-preparation, no full reload",
         scenario_pair("navigate_api", prep_check(nav_api_check)), browser=True)

    def reload_fn(site):
        a = side("astro", site).get("astro_reload", {})
        o = side("bs", site).get("astro_reload", {})
        # sentinel is None only when the document really reloaded (window state lost)
        ok = (o.get("sentinel") is None and a.get("sentinel") is None and o.get("path") == "/b" and a.get("path") == "/b"
              and not o.get("pageerrors") and not a.get("pageerrors"))
        return ok, {"ours": [o.get("sentinel"), o.get("path")], "astro": [a.get("sentinel"), a.get("path")]}
    su.t("data-astro-reload bypasses the router with a full page load", U14_CITE,
         "window state lost, lands on /b without client router interception", reload_fn, browser=True)
    return su


def suites():
    tw = Twin("ctrans")
    tw.build({}, {it["id"]: "---\n%s\n---\n<html><head><title>t</title></head><body>%s</body></html>\n" % (it.get("front_astro", ""), it["astro"]) for it in ITEMS})
    files = {"src/pages/%s.bstro" % it["id"]: "---\n%s\n---\n<html><head><title>t</title></head><body>%s</body></html>\n" % (it.get("front_blood", ""), it["blood"]) for it in ITEMS}
    s = Site("ctrans", files, output="server")
    su = Suite(s, "compiler_transition", "cli/src/codegen.blood gen_transition, cli/src/transition.blood")
    for it in ITEMS:
        su.t(it["id"], it.get("cite", DOC), "same transition names, animations and persist ids as Astro", fn_for(it, tw))

    def keyframes(site):
        r = site.get("/t_animate_slide")
        t = with_css(site, r.text)
        return "@keyframes bsSlideFromRight" in t and t.count("@keyframes bsFadeIn") == 1, t[:300]
    su.t("keyframes are in the page once", "Astro ships astroFadeIn/astroSlide* keyframes with the router", "bsSlideFromRight keyframes once", keyframes)

    def plain(site):
        r = site.get("/t_persist")
        return "@keyframes" not in r.text and "view-transition" not in r.text and 'data-bs-persist="bs-p' in r.text, r.text[:300]
    su.t("persist alone adds no CSS", "Astro: persist is only an attribute", "no style, auto id", plain)
    return _cmp.pin_ports([su, nav_suite(), client_suite()])
