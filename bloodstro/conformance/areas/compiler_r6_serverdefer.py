"""Compiler + rt: `server:defer` end-to-end against a live Astro 7.5.3 @astrojs/node server island twin.
Fallback HTML, sealed props, non-fallback default and named slots (with component `<slot>` fallbacks), POST transport for
large slots, nested `server:defer` (in the island component's own template and inside a slot of another island), island
response headers and tamper rejection, and client islands inside a server island response (manifest + loader resources).
The browser hydration check runs only when BS_VISUAL=1 (else recorded SKIP)."""
import json, os, re, subprocess
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
from lib import *
import rt_headers
from rt_headers import AstroServer as _HeadersAstro

AREA = "compiler_r6_serverdefer"
DOC = "docs.astro.build/en/guides/server-islands/"
SUSPECT = "cli/src/codegen.blood gen_server_defer, cli/src/gen.blood render_server_island, rt/src/server_islands.blood"
HERE = os.path.dirname(os.path.abspath(__file__))
FX_ISL = os.path.join(HERE, "..", "..", "cli", "fixtures", "site", "src", "islands")

LONG = ("alpha beta gamma delta epsilon zeta eta theta " * 45).strip()

CARD_BODY = '<section class="card"><h2>{title}</h2><i>{n}</i><div class="head"><slot name="header">def-head</slot></div><div class="body"><slot><p>def-body</p></slot></div><div class="foot"><slot name="footer" /></div></section>'
CARD_ASTRO = "---\nconst { title, n } = Astro.props;\n---\n" + CARD_BODY + "\n"
CARD_BLOOD = "---\nstruct Props { title: str, n: u64 }\nlet { title, n } = props\n---\n" + CARD_BODY

OUTER_ASTRO = (
    "---\nimport Card from './Card.astro';\nconst { label } = Astro.props;\n---\n"
    '<div class="outer"><p>outer {label}</p><div class="inner-slot"><slot name="inner">no-inner</slot></div>'
    '<Card server:defer title="nested" n={9} /></div>\n'
)
OUTER_BLOOD = (
    '---\nimport Card from "./Card.bstro"\nstruct Props { label: str }\nlet { label } = props\n---\n'
    '<div class="outer"><p>outer {label}</p><div class="inner-slot"><slot name="inner">no-inner</slot></div>'
    '<Card server:defer title="nested" n={9} /></div>'
)

WI_ASTRO = "---\nconst { label } = Astro.props;\n---\n"
WITH_ISL_BLOOD = (
    "---\nimport Counter from \"../islands/Counter.bstro\"\nstruct Props { label: str }\nlet { label } = props\n---\n"
    '<div class="wi"><span>{label}</span><Counter client:load start={5} /><div class="s"><slot /></div></div>'
)

SLOTS_B = (
    '---\nexport prerender = false\nimport Card from "../components/Card.bstro"\n---\n'
    '<html><head><title>slots</title></head><body><main>'
    '<Card server:defer title="OnlyFb" n={1}><p slot="fallback">fb-one</p></Card>'
    '<Card server:defer title="Full" n={2}><span>default <b>bold</b></span><Fragment slot="header"><em>H</em> text</Fragment><ul slot="footer"><li>foot-one-a</li><li>foot-two-b</li></ul><p slot="fallback">fb-two</p></Card>'
    '<Card server:defer title="Multi" n={3}><p>one</p><p>two</p></Card>'
    '<Card server:defer title="HdrOnly" n={4}><b slot="header">only-h</b></Card>'
    '</main></body></html>\n'
)
SLOTS_A = (
    "---\nexport const prerender = false;\nimport Card from '../components/Card.astro';\n---\n"
    '<html><head><title>slots</title></head><body><main>'
    '<Card server:defer title="OnlyFb" n={1}><p slot="fallback">fb-one</p></Card>'
    '<Card server:defer title="Full" n={2}><span>default <b>bold</b></span><Fragment slot="header"><em>H</em> text</Fragment><ul slot="footer"><li>foot-one-a</li><li>foot-two-b</li></ul><p slot="fallback">fb-two</p></Card>'
    '<Card server:defer title="Multi" n={3}><p>one</p><p>two</p></Card>'
    '<Card server:defer title="HdrOnly" n={4}><b slot="header">only-h</b></Card>'
    '</main></body></html>\n'
)
LONG_B = (
    '---\nexport prerender = false\nimport Card from "../components/Card.bstro"\n'
    'let long = "%s"\n---\n'
    '<html><body><main><Card server:defer title="LongPost" n={7}><div>{long}</div><p slot="fallback">fb-long</p></Card></main></body></html>\n' % LONG
)
LONG_A = (
    "---\nexport const prerender = false;\nimport Card from '../components/Card.astro';\n"
    'const long = "%s";\n---\n'
    '<html><body><main><Card server:defer title="LongPost" n={7}><div>{long}</div><p slot="fallback">fb-long</p></Card></main></body></html>\n' % LONG
)
NEST_B = (
    '---\nexport prerender = false\nimport Card from "../components/Card.bstro"\nimport Outer from "../components/Outer.bstro"\n---\n'
    '<html><body><main><Outer server:defer label="outer-lab-1">'
    '<Card server:defer slot="inner" title="in-slot" n={4}><span slot="fallback">in-fb</span></Card>'
    '<p slot="fallback">outer-fb</p></Outer></main></body></html>\n'
)
NEST_A = (
    "---\nexport const prerender = false;\nimport Card from '../components/Card.astro';\nimport Outer from '../components/Outer.astro';\n---\n"
    '<html><body><main><Outer server:defer label="outer-lab-1">'
    '<Card server:defer slot="inner" title="in-slot" n={4}><span slot="fallback">in-fb</span></Card>'
    '<p slot="fallback">outer-fb</p></Outer></main></body></html>\n'
)
WI_B = (
    '---\nexport prerender = false\nimport WithIsland from "../components/WithIsland.bstro"\n---\n'
    '<html><body><main><WithIsland server:defer label="wi-tmpl">'
    '<p class="slotted">slot-body-text</p><p slot="fallback">wi-fb</p></WithIsland>'
    '<WithIsland server:defer label="wi-slot"><p class="slotted">slotted-island</p><p slot="fallback">wi-fb2</p></WithIsland>'
    '</main></body></html>\n'
)

ASTRO_FILES = {
    "src/components/Card.astro": CARD_ASTRO,
    "src/components/Outer.astro": OUTER_ASTRO,
    "src/pages/slots.astro": SLOTS_A,
    "src/pages/long.astro": LONG_A,
    "src/pages/nested.astro": NEST_A,
}
BLOOD_FILES = {
    "src/components/Card.bstro": CARD_BLOOD,
    "src/components/Outer.bstro": OUTER_BLOOD,
    "src/components/WithIsland.bstro": WITH_ISL_BLOOD,
    "src/islands/Counter.bstro": open(os.path.join(FX_ISL, "Counter.bstro")).read(),
    "src/islands/Counter.island.blood": open(os.path.join(FX_ISL, "Counter.island.blood")).read(),
    "src/pages/slots.bstro": SLOTS_B,
    "src/pages/long.bstro": LONG_B,
    "src/pages/nested.bstro": NEST_B,
    "src/pages/with-island.bstro": WI_B,
}


class _AstroServer(_HeadersAstro):
    def __init__(self, port):
        super().__init__()
        self.dir = os.path.join(TMP, "astro-r6-serverdefer")
        self.port = port

    def get(self, path):
        return self.req(path)

    def build(self):
        saved = rt_headers.ASTRO
        rt_headers.ASTRO = ASTRO_FILES
        try:
            return super().build()
        finally:
            rt_headers.ASTRO = saved


def bs_calls(html):
    out = []
    for m in re.finditer(r'__bsSI\(document\.currentScript,("(?:[^"\\]|\\.)*")(?:,("(?:[^"\\]|\\.)*"))?\)', html):
        out.append((json.loads(m.group(1)), json.loads(m.group(2)) if m.group(2) else None))
    return out


def bs_fetch(s, call):
    url, token = call
    if token is None:
        return s.get(url)
    return s.req(url, method="POST", headers={"Content-Type": "application/json"}, data=json.dumps({"p": token}))


def astro_calls(html):
    out = []
    for sc in re.findall(r'<script[^>]*data-island-id="[^"]*"[^>]*>(.*?)</script>', html, re.S):
        mu = re.search(r'fetch\(("(?:[^"\\]|\\.)*")', sc)
        if not mu:
            continue
        url = json.loads(mu.group(1))
        if "method: 'POST'" in sc or '"POST"' in sc or "method: 'post'" in sc:
            fields = {}
            for k in ("encryptedComponentExport", "encryptedProps", "encryptedSlots"):
                mk = re.search(k + r':\s*("(?:[^"\\]|\\.)*")', sc)
                fields[k] = json.loads(mk.group(1)) if mk else ""
            out.append(("POST", url, fields))
        else:
            out.append(("GET", url, None))
    return out


def astro_fetch(a, call):
    method, url, fields = call
    if method == "GET":
        return a.get(url)
    return a.req(url, method="POST", headers={"Content-Type": "application/json"}, data=json.dumps(fields))


SCRIPT_RE = re.compile(r"<script[^>]*>.*?</script>", re.S)


def strip_scripts(h):
    return SCRIPT_RE.sub("", h)


def headers_of(r):
    return {k.lower(): v for k, v in r.headers.items()}


def suites():
    s = Site("r6-sd", BLOOD_FILES, output="server")
    tw = _AstroServer(fixed_port(__name__, 0))
    su = Suite(s, AREA, SUSPECT)
    state = {"a_ok": False, "a_log": ""}

    # Build/start Astro twin around Suite.run; preflight checks `state`.
    orig_run = su.run

    def run_all():
        state["a_ok"] = tw.build() and tw.start()
        state["a_log"] = tail(tw.log, 500)
        try:
            orig_run()
        finally:
            tw.stop()
    su.run = run_all

    def guard(fn):
        def wrapped(site):
            if not state["a_ok"]:
                return False, "Astro SSR twin did not build/start: " + state["a_log"]
            return fn(site)
        return wrapped

    def t(name, astro_doc, expect, fn, browser=False):
        su.t(name, astro_doc, expect, guard(fn) if not browser else fn, browser=browser)

    # 1. Page shell parity + secrecy + markers
    def shells(site):
        out = []
        ok = True
        for p, cnt, fallbacks, secrets in [
            ("/slots", 4, ["fb-one", "fb-two"], ["OnlyFb", "Full", "Multi", "HdrOnly", "only-h", "bold", "foot-one-a"]),
            ("/long", 1, ["fb-long"], ["LongPost", "alpha beta gamma"]),
            ("/nested", 1, ["outer-fb"], ["outer-lab-1", "in-slot", "in-fb"]),
        ]:
            ra, rb = tw.get(p), site.get(p)
            ha, hb = ra.text, rb.text
            ua = astro_calls(ha)
            ub = bs_calls(hb)
            ma = strip_scripts(ha).count("[if astro]>server-island-start<![endif]")
            mb = strip_scripts(hb).count("[if astro]>server-island-start<![endif]")
            line = ra.status == 200 and rb.status == 200 and len(ua) == cnt and len(ub) == cnt and ma == cnt and mb == cnt
            bad = []
            if not line:
                bad.append("status=%d/%d calls=%d/%d markers=%d/%d" % (ra.status, rb.status, len(ua), len(ub), ma, mb))
            for f in fallbacks:
                if f not in ha or f not in hb:
                    line = False
                    bad.append("missing fallback %s" % f)
            for sec in secrets:
                if sec in ha or sec in hb:
                    line = False
                    bad.append("leaked %s (a=%s b=%s)" % (sec, sec in ha, sec in hb))
            ok = ok and line
            out.append("%s: %s%s" % (p, "ok" if line else "FAIL", (" " + ",".join(bad)) if bad else ""))
        return ok, "; ".join(out)
    t("page HTML has equal fallbacks and island counts, sealed props/slots and no island content on the wire",
      DOC + "#how-it-works", "4/1/1 islands; fallbacks on page; props and slot text absent on both", shells)

    # 2. Leaf island endpoint responses equal Astro's (default/named/fallback slots)
    def leaf_islands(site):
        ha = tw.get("/slots").text
        hb = site.get("/slots").text
        ca, cb = astro_calls(ha), bs_calls(hb)
        if len(ca) != 4 or len(cb) != 4:
            return False, "call counts %d/%d" % (len(ca), len(cb))
        bad = []
        for i in range(4):
            a, b = astro_fetch(tw, ca[i]), bs_fetch(site, cb[i])
            ha_h, hb_h = headers_of(a), headers_of(b)
            same = (a.status == b.status == 200 and canon(a.text) == canon(b.text)
                    and ha_h.get("content-type", "").startswith("text/html") and hb_h.get("content-type", "").startswith("text/html")
                    and "noindex" in ha_h.get("x-robots-tag", "") and "noindex" in hb_h.get("x-robots-tag", ""))
            if not same:
                bad.append("i=%d a=%d %r b=%d %r" % (i, a.status, canon(a.text)[:180], b.status, canon(b.text)[:180]))
        return not bad, "; ".join(bad) if bad else "all 4 island responses equal Astro canon HTML, noindex + text/html"
    t("island endpoint HTML with default/named/fallback slots equals Astro (and slot fallbacks apply)",
      DOC, "4/4 endpoint responses canon-equal to Astro", leaf_islands)

    # 3. Long slot content switches to POST on both and renders equally
    def post_slots(site):
        ca = astro_calls(tw.get("/long").text)
        cb = bs_calls(site.get("/long").text)
        if len(ca) != 1 or len(cb) != 1:
            return False, "calls %r %r" % (ca, cb)
        a, b = astro_fetch(tw, ca[0]), bs_fetch(site, cb[0])
        both_post = ca[0][0] == "POST" and cb[0][1] is not None
        ok = both_post and a.status == b.status == 200 and canon(a.text) == canon(b.text) and LONG[:60] in b.text
        return ok, "astro method=%s bs post=%s status=%d/%d equal=%s" % (ca[0][0], cb[0][1] is not None, a.status, b.status, canon(a.text) == canon(b.text))
    t("large non-fallback slots travel by POST and render identically to Astro",
      DOC + " (large slot payloads use POST)", "POST on both, 200, canon-equal island HTML", post_slots)

    # 4. Nested server:defer: inside Outer template and inside Outer's non-fallback slot
    def nested(site):
        ha = tw.get("/nested").text
        hb = site.get("/nested").text
        ca, cb = astro_calls(ha), bs_calls(hb)
        if len(ca) != 1 or len(cb) != 1:
            return False, "outer calls %d/%d" % (len(ca), len(cb))
        oa, ob = astro_fetch(tw, ca[0]), bs_fetch(site, cb[0])
        if oa.status != 200 or ob.status != 200:
            return False, "outer status %d/%d" % (oa.status, ob.status)
        clean = lambda h: re.sub(r"<link[^>]*rel=[\"']preload[\"'][^>]*>", "", strip_scripts(h))
        same_markup = canon(clean(oa.text)) == canon(clean(ob.text))
        # Bloodstro nested islands inside the response are fetched by their own sealed URLs.
        inner_b = bs_calls(ob.text)
        if len(inner_b) != 2:
            return False, "bs inner island scripts in outer response = %d" % len(inner_b)
        statuses = []
        texts = []
        for call in inner_b:
            r = bs_fetch(site, call)
            statuses.append(r.status)
            texts.append(canon(strip_scripts(r.text)))
        has_in_slot = any("in-slot" in x and "in-slot" not in hb for x in texts)
        has_nested = any("nested" in x and ">9<" in x.replace(" ", "") for x in texts)
        outer_in_slot_asto = 'class="inner-slot"' in oa.text
        ok = same_markup and all(st == 200 for st in statuses) and has_in_slot and has_nested and outer_in_slot_asto
        return ok, "outer_markup_eq=%s inner statuses=%s texts=%r" % (same_markup, statuses, texts)
    t("nested server:defer (in island template and inside a non-fallback slot) renders and nests sealed calls",
      DOC + " (nested server islands)", "outer HTML non-script canon equal to Astro; both nested islands render 200", nested)

    # 5. Tamper and method rejection parity
    def tamper(site):
        hb = site.get("/slots").text
        cb = bs_calls(hb)
        u0 = cb[0][0]
        tok = u0.split("?p=", 1)[1]
        bad_tok = tok[:-3] + ("A" if tok[-3] != "A" else "B") + tok[-2:]
        base = u0.split("?p=", 1)[0]
        bs_bad = [
            site.get(base + "?p=" + bad_tok),
            site.get(base),
            site.get(base.replace("/Card", "/Other") + "?p=" + bad_tok),
            site.req(u0, method="PUT"),
        ]
        ca = astro_calls(tw.get("/slots").text)
        aurl = ca[0][1]
        parts = urlsplit(aurl)
        q = parse_qsl(parts.query)
        qa = [(k, ("A" + v[1:]) if k == "p" and v else v) for k, v in q]
        a_bad_tok = tw.get(urlunsplit(("", "", parts.path, urlencode(qa), "")))
        a_missing = tw.get(parts.path)
        a_put = tw.req(aurl, method="PUT")
        ok = all(r.status == 400 for r in bs_bad[:3]) and bs_bad[3].status in (400, 405)
        ok = ok and a_bad_tok.status == 400 and a_missing.status == 400 and a_put.status in (400, 405)
        return ok, "bs=%s astro tamper=%d missing=%d put=%d" % ([r.status for r in bs_bad], a_bad_tok.status, a_missing.status, a_put.status)
    t("tampered props, missing token and wrong HTTP method are refused (4xx like Astro, 400 on tamper)",
      DOC, "Bloodstro 400 on tamper/missing; Astro 400 on tamper/missing; 400/405 on PUT", tamper)

    # 6. Client island inside a server island response gets manifest + loader and fetchable wasm
    def island_assets(site):
        hb = site.get("/with-island").text
        cb = bs_calls(hb)
        if len(cb) != 2:
            return False, "calls %d" % len(cb)
        r0 = bs_fetch(site, cb[0])
        r1 = bs_fetch(site, cb[1])
        ok_tag = '<bloodstro-island' in r0.text and 'component="Counter"' in r0.text and 'client="load"' in r0.text
        m = re.search(r'src=\\+"([^"\\]+)', r0.text)
        m_wasm = re.search(r'\\+"Counter\\+":\\+"([^"\\]+)', r0.text)
        has_tail = "bs-islands" in r0.text and "(function(h)" in r0.text and 'type=\\"module\\"' in r0.text
        lw_ok = True
        lw_status = "inline"
        if m:
            lw = site.get(m.group(1).replace("\\/", "/"))
            lw_ok = lw.status == 200
            lw_status = lw.status
        wr = None
        if m_wasm:
            wu = m_wasm.group(1).replace("\\/", "/").split("#")[0]
            wr = site.get(wu)
        ok_slot = "<p class=\"slotted\">slot-body-text</p>" in r0.text
        ok = (r0.status == r1.status == 200 and ok_tag and has_tail and ok_slot and lw_ok
              and wr is not None and wr.status == 200)
        return ok, "tags=%s tail=%s slot=%s loader=%s wasm=%s" % (ok_tag, has_tail, ok_slot, lw_status, wr.status if wr else None)
    t("client islands rendered inside a server island response ship manifest + loader + fetchable wasm",
      "docs.astro.build/en/guides/server-islands + Bloodstro island manifest", "bloodstro-island tag, merge tail, loader 200, wasm 200", island_assets)

    # Browser check (SKIP cleanly without BS_VISUAL=1)
    def browser(site):
        script = os.path.join(HERE, "_compiler_r6_sd_browser.py")
        env = dict(ENV, SD_BS_URL=site.url, SD_BS_PORT=str(site.port))
        r = subprocess.run([BROWSER_PY, script], capture_output=True, text=True, timeout=180, env=env)
        if r.returncode != 0:
            return False, "browser script failed: " + (r.stderr or r.stdout)[-400:]
        data = json.loads(r.stdout.strip().splitlines()[-1])
        return data.get("ok") is True, json.dumps(data)
    t("Chromium: deferred islands with slots replace fallbacks and counter islands hydrate and respond to clicks",
      DOC, "outer/slots rendered; hydrated counter click increments 5->6 with no page errors", browser, browser=True)

    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
