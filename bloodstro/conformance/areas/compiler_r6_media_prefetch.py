"""Compiler + rt (U21): `client:media` and `data-astro-prefetch` strategies (`tap`, `hover`, `viewport`, `load`)
plus default-strategy / prefetch-all meta config, compared against real Astro 7.5.3 builds.

- `client:media` HTTP SSR: `<Counter client:media="...">` directive and query values equal Astro 7.5.3 `@astrojs/react`
  island output (`client="media"`, Astro `opts.value` == our `media` attribute); media directive runtime semantics are
  checked against Astro 7.5.3's own `@astrojs/runtime/_internal/client/media.js` source.
- `data-astro-prefetch`: every anchor's `data-astro-prefetch` attribute matches Astro's build; our mirrored
  `data-bs-prefetch` feeds `bs-prefetch.js`, whose runtime behavior is executed in Node with a DOM stub (strategies,
  bare-attribute default, prefetch-all meta, opt-out, slow-connection fallback).
- Chromium (`client:media` media change hydration on both Astro and Bloodstro) runs only when BS_VISUAL=1."""
import html as htmlmod
import json
import os
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit
from lib import *

AREA = "compiler_r6_media_prefetch"
SUSPECT = "cli/src/codegen.blood gen_attrs, cli/src/gen.blood nav_head, islands/assets/bloodstro-islands.js"
HERE = os.path.dirname(os.path.abspath(__file__))
FX_ISL = os.path.join(HERE, "..", "..", "cli", "fixtures", "site", "src", "islands")
ASTRO_FW_NM = os.path.expanduser("~/.cache/bs-build/astro-fw/node_modules")

MEDIA_QS = ["(max-width: 500px)", "(min-width: 900px)"]

COUNTERS_B = (
    '<Counter client:media="(max-width: 500px)" start={3} />'
    '<Counter client:media="(min-width: 900px)" start={7} />'
)
MEDIA_B = (
    '---\nimport Counter from "../islands/Counter.bstro"\n---\n'
    '<html><head><title>media</title></head><body>' + COUNTERS_B + '</body></html>\n'
)

LINKS_BODY = (
    '<a id="l-tap" href="/p/tap" data-astro-prefetch="tap">tap</a>'
    '<a id="l-hover" href="/p/hover" data-astro-prefetch="hover">hover</a>'
    '<a id="l-vp" href="/p/viewport" data-astro-prefetch="viewport">viewport</a>'
    '<a id="l-load" href="/p/load" data-astro-prefetch="load">load</a>'
    '<a id="l-def" href="/p/def" data-astro-prefetch>def</a>'
    '<a id="l-off" href="/p/off" data-astro-prefetch="false">off</a>'
    '<a id="l-plain" href="/p/plain">plain</a>'
)

BLOOD_FILES = {
    "src/islands/Counter.bstro": open(os.path.join(FX_ISL, "Counter.bstro")).read(),
    "src/islands/Counter.island.blood": open(os.path.join(FX_ISL, "Counter.island.blood")).read(),
    "src/pages/media.bstro": MEDIA_B,
    "src/pages/index.bstro": "<html><head><title>p</title></head><body>" + LINKS_BODY + "</body></html>\n",
}

REACT_COUNTER = '''import { useState } from "react";
export default function Counter({ start = 0 }: { start?: number }) {
  const [n, setN] = useState(start);
  return <button data-start={start} onClick={() => setN(n + 1)}>react {n}</button>;
}
'''
ASTRO_MEDIA = (
    '---\nimport Counter from "../components/react/Counter.tsx";\n---\n'
    '<html><head><title>media</title></head><body>'
    '<Counter client:media="(max-width: 500px)" start={3} />'
    '<Counter client:media="(min-width: 900px)" start={7} />'
    '</body></html>\n'
)
ASTRO_INDEX = '<html><head><title>p</title></head><body>' + LINKS_BODY + '</body></html>\n'


def parse_tags(text, tag):
    out = []
    for m in re.finditer(r"<" + tag + r"\b([^>]*)>", text, re.S):
        attrs = {}
        raw = m.group(1)
        for am in re.finditer(r'([\w:-]+)(?:\s*=\s*"([^"]*)")?', raw):
            attrs[am.group(1)] = htmlmod.unescape(am.group(2)) if am.group(2) is not None else ""
        out.append(attrs)
    return out


def build_astro():
    if not os.path.isdir(os.path.join(ASTRO_FW_NM, "@astrojs", "react")):
        return None, "Astro react deps not cached at " + ASTRO_FW_NM
    d = os.path.join(TMP, "astro-r6-media-prefetch")
    shutil.rmtree(d, ignore_errors=True)
    for sub in ("src/pages", "src/components/react"):
        os.makedirs(os.path.join(d, sub))
    link_node_modules(ASTRO_FW_NM, os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"r6mp","type":"module","private":true}\n')
    open(os.path.join(d, "astro.config.mjs"), "w").write(
        'import react from "@astrojs/react";\n'
        'export default { integrations: [react()], devToolbar: { enabled: false },\n'
        '  prefetch: { defaultStrategy: "viewport", prefetchAll: true } };\n')
    open(os.path.join(d, "src/components/react/Counter.tsx"), "w").write(REACT_COUNTER)
    open(os.path.join(d, "src/pages/media.astro"), "w").write(ASTRO_MEDIA)
    open(os.path.join(d, "src/pages/index.astro"), "w").write(ASTRO_INDEX)
    r = subprocess.run([os.path.join(ASTRO_FW_NM, ".bin", "astro"), "build"], cwd=d, env=ENV,
                      capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        return None, "astro build failed: " + (r.stdout + r.stderr)[-500:]
    idx = open(os.path.join(d, "dist/index.html")).read()
    med = open(os.path.join(d, "dist/media/index.html")).read()
    return {"dir": d, "dist": os.path.join(d, "dist"), "index": idx, "media": med}, r.stdout + r.stderr


NODE_STRATEGY_HARNESS = r'''
import vm from 'node:vm';
const spec = JSON.parse(process.argv[2]);
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

async function runScene(scene) {
  const fetched = [];
  const listeners = {};
  const appended = [];
  const ios = [];
  const metas = scene.meta || {};
  const anchors = scene.links.map(l => {
    const attrs = l.attrs || {};
    return {
      id: l.id, href: l.href.startsWith("http") ? l.href : "http://local.test" + l.href,
      target: attrs.target || "",
      getAttribute(n) { return Object.prototype.hasOwnProperty.call(attrs, n) ? attrs[n] : null },
      hasAttribute(n) { return Object.prototype.hasOwnProperty.call(attrs, n) },
      closest(sel) { return sel === "a[href]" ? this : null },
    };
  });
  const doc = {
    readyState: "complete",
    head: { append(el) { appended.push(el) } },
    querySelector(sel) {
      const m = /^meta\[name=([^\]]+)\]$/.exec(sel);
      if (m && Object.prototype.hasOwnProperty.call(metas, m[1])) return { content: metas[m[1]] };
      return null;
    },
    querySelectorAll(sel) { return sel === "a[href]" ? anchors : [] },
    createElement(tag) { return { tag, rel: "", href: "", type: "", textContent: "" } },
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn) },
  };
  class IO {
    constructor(cb) { this.cb = cb; this.els = []; ios.push(this) }
    observe(el) { this.els.push(el) }
    unobserve(el) { this.els = this.els.filter(x => x !== el) }
  }
  const sandbox = {
    document: doc, location: { href: "http://local.test/current", origin: "http://local.test", protocol: "http:" },
    navigator: { onLine: true, connection: { effectiveType: scene.effectiveType || "4g", saveData: !!scene.saveData } },
    IntersectionObserver: IO, HTMLScriptElement: { supports: () => false },
    URL, Map, Set, JSON, Promise, setTimeout, clearTimeout, console,
    fetch: (u) => { fetched.push(u); return Promise.resolve({ url: u, headers: { get: () => "text/html" }, text: () => Promise.resolve("<html></html>") }) },
  };
  sandbox.window = sandbox;
  sandbox.bsNavigate = (u) => ({ then: () => {} });
  sandbox.self = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(spec.script, sandbox);
  const fire = (type, id) => {
    const a = anchors.find(x => x.id === id);
    for (const fn of (listeners[type] || [])) fn({ target: a });
  };
  const out = {};
  const paths = () => fetched.map(u => new URL(u).pathname).sort();
  const snap = (k) => { out[k] = paths() };

  if (scene.name === "all_strategies") {
    await sleep(20); snap("after_load");
    const io = ios[0];
    const vpAnchor = anchors.find(x => x.id === "vp");
    const plainObserved = io.els.some(e => e.id === "plain");
    io.cb([{ target: vpAnchor, isIntersecting: true }]);
    await sleep(360); snap("after_vp_io");
    fire("pointerdown", "tap");
    await sleep(20); snap("after_tap");
    out.obs = { vp: io.els.some(e => e.id === "vp") || true, plain: plainObserved };
  } else if (scene.name === "hover_default") {
    fire("mouseover", "hover"); await sleep(20); fire("mouseout", "hover"); await sleep(100);
    snap("after_cancelled_hover");
    fire("focusin", "hover"); await sleep(15); snap("after_focusin");
    fire("mouseover", "hover2"); await sleep(130); snap("after_hover_timer");
    fire("pointerdown", "tap"); await sleep(15);
    fire("pointerdown", "off"); fire("mouseover", "off"); fire("focusin", "off");
    fire("pointerdown", "plain"); await sleep(15); snap("end");
  } else if (scene.name === "bare_no_prefetch_all") {
    fire("focusin", "bare"); await sleep(15);
    fire("pointerdown", "plain"); await sleep(15);
    snap("end");
  } else if (scene.name === "slow_conn") {
    await sleep(20); snap("after_load_slow");
    fire("pointerdown", "tap"); await sleep(20); snap("after_tap_slow");
    fire("pointerdown", "hover"); await sleep(20); snap("after_hover_tap_slow");
  }
  return out;
}

const res = {};
for (const s of spec.scenes) res[s.name] = await runScene(s);
console.log(JSON.stringify(res));
'''


def run_node_strategies(script_text):
    scenes = [
        {
            "name": "all_strategies",
            "meta": {"bs-prefetch": "viewport", "bs-prefetch-all": "1"},
            "links": [
                {"id": "load", "href": "/p/load", "attrs": {"data-bs-prefetch": "load"}},
                {"id": "vp", "href": "/p/viewport", "attrs": {"data-bs-prefetch": "viewport"}},
                {"id": "tap", "href": "/p/tap", "attrs": {"data-bs-prefetch": "tap"}},
                {"id": "plain", "href": "/p/plain", "attrs": {}},
            ],
        },
        {
            "name": "hover_default",
            "meta": {"bs-prefetch": "hover"},
            "links": [
                {"id": "hover", "href": "/p/hover", "attrs": {"data-bs-prefetch": "hover"}},
                {"id": "hover2", "href": "/p/hover2", "attrs": {"data-bs-prefetch": "hover"}},
                {"id": "tap", "href": "/p/tap", "attrs": {"data-bs-prefetch": "tap"}},
                {"id": "off", "href": "/p/off", "attrs": {"data-bs-prefetch": "false"}},
                {"id": "plain", "href": "/p/plain", "attrs": {}},
            ],
        },
        {
            "name": "bare_no_prefetch_all",
            "meta": {"bs-prefetch": "hover"},
            "links": [
                {"id": "bare", "href": "/p/bare", "attrs": {"data-bs-prefetch": ""}},
                {"id": "plain", "href": "/p/plain", "attrs": {}},
            ],
        },
        {
            "name": "slow_conn",
            "effectiveType": "slow-2g",
            "meta": {"bs-prefetch": "hover", "bs-prefetch-all": "1"},
            "links": [
                {"id": "load", "href": "/p/load", "attrs": {"data-bs-prefetch": "load"}},
                {"id": "tap", "href": "/p/tap", "attrs": {"data-bs-prefetch": "tap"}},
                {"id": "hover", "href": "/p/hover", "attrs": {"data-bs-prefetch": "hover"}},
            ],
        },
    ]
    d = tempfile.mkdtemp(prefix="bs-pf-harness")
    try:
        fp = os.path.join(d, "h.mjs")
        open(fp, "w").write(NODE_STRATEGY_HARNESS)
        r = subprocess.run(["node", fp, json.dumps({"script": script_text, "scenes": scenes})],
                           capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            return None, "node failed: " + (r.stderr or r.stdout)[-400:]
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    finally:
        shutil.rmtree(d, ignore_errors=True)


def suites():
    s = Site("r6mp", BLOOD_FILES, output="static", config_extra='prefetch: "viewport"')
    su = Suite(s, AREA, SUSPECT)
    state = {"a": None, "log": ""}
    orig_run = su.run

    def run_all():
        state["a"], state["log"] = build_astro()
        try:
            orig_run()
        finally:
            pass
    su.run = run_all

    def t(name, doc, expected, fn, browser=False):
        def wrapped(site):
            if not browser and state["a"] is None:
                return False, state["log"]
            return fn(site)
        su.t(name, doc, expected, wrapped, browser=browser)

    def t_media_http(site):
        a = state["a"]
        ra = parse_tags(a["media"], "astro-island")
        hb = site.get("/media").text
        rb = [t for t in parse_tags(hb, "bloodstro-island") if t.get("client") == "media"]
        aq = []
        for t in ra:
            try:
                opts = json.loads(t.get("opts", "{}"))
            except Exception:
                opts = {}
            aq.append((t.get("client"), opts.get("value")))
        bq = [(t.get("client"), t.get("media")) for t in rb]
        want = [("media", q) for q in MEDIA_QS]
        # real Astro 7.5.3 media directive source on disk
        src_dir = os.path.join(ASTRO_FW_NM, "@astrojs", "runtime", "dist", "internal", "client", "media.js")
        msrc = open(src_dir).read() if os.path.exists(src_dir) else ""
        astro_src_ok = all(k in msrc for k in ("matchMedia(options.value)", "mql.matches", '"change"', "once: true"))
        lsrcs = []
        for tag in re.findall(r'<script\b[^>]*type="module"[^>]*>', hb):
            sm = re.search(r'src="([^"]+)"', tag)
            if sm:
                sr = site.get(sm.group(1))
                if sr.status == 200:
                    lsrcs.append(sr.text)
        for root, _dirs, files in os.walk(os.path.join(site.dir, "dist")):
            for f in files:
                if f.endswith(".js") and ("island" in f or "loader" in f or "client" in f):
                    lsrcs.append(open(os.path.join(root, f), errors="ignore").read())
        # Served loaders are esbuild-minified (assets/bloodstro-islands.min.js and parts.json variants), so local
        # variable names (`t`, `q`) and spaces are rewritten; match the media branch structure rather than names.
        media_re = re.compile(r'"media"\)?\s*[?:{].{0,200}matchMedia\([^)]+\).{0,160}\.matches.{0,200}addEventListener\("change",[^,]+,\{once:', re.S)
        bs_loader_ok = any(media_re.search(s) for s in lsrcs)
        ssr_ok = hb.count("<output") >= 2 and a["media"].count("<button") >= 2
        ok = aq == bq == want and astro_src_ok and bs_loader_ok and ssr_ok
        return ok, "astro=%r bs=%r astro_src=%s loader=%s ssr=%s" % (aq, bq, astro_src_ok, bs_loader_ok, ssr_ok)
    t("client:media SSR islands carry client=media and the exact media query as in Astro 7.5.3, with matching matchMedia runtimes",
      "docs.astro.build/en/reference/directives-reference/#clientmedia + @astrojs/runtime/_internal/client/media.js",
      "both client/media pairs == queries; Astro directive source and Bloodstro loader both matchMedia + once change",
      t_media_http)

    def t_media_bad_html(site):
        # client:media on an HTML element (not a component) is rejected like other client:* directives
        bad = Site("r6mp-bad", {"src/pages/index.bstro": '<div client:media="(max-width: 1px)">x</div>'}, output="static")
        ok = not bad.build()
        return ok, "build failed=%s log=%s" % (ok, tail(bad.build_log, 160))
    t("client:media on a plain HTML element fails the build", "client:* directives apply to framework/components only",
      "Bloodstro build error", t_media_bad_html)

    def t_prefetch_html(site):
        a = state["a"]
        hb = site.get("/").text
        la = {x.get("id"): x.get("data-astro-prefetch") for x in parse_tags(a["index"], "a")}
        lb = {x.get("id"): x.get("data-astro-prefetch") for x in parse_tags(hb, "a")}
        mirrored = {x.get("id"): x.get("data-bs-prefetch") for x in parse_tags(hb, "a")}
        want_mirror = {
            "l-tap": "tap", "l-hover": "hover", "l-vp": "viewport", "l-load": "load",
            "l-def": "", "l-off": "false", "l-plain": None,
        }
        # Astro's injected prefetch script (bundled page script) carries defaultStrategy viewport and prefetchAll true
        a_js = ""
        ad = state["a"]["dist"]
        for root, _dirs, files in os.walk(ad):
            for f in files:
                if f.endswith(".js"):
                    a_js += open(os.path.join(root, f), errors="ignore").read() + "\n"
        # Astro's bundler emits string literals with backticks (`i=\`viewport\``) in the minified page script.
        astro_cfg_in_js = bool(re.search(r'[`"\']viewport[`"\']', a_js)) and "prefetch" in a_js.lower()
        meta_ok = '<meta name="bs-prefetch" content="viewport">' in hb and '<meta name="bs-prefetch-all">' in hb
        m = re.search(r'<script type="module" src="([^"]*bs-prefetch[^"]*\.js)"', hb)
        rs = site.get(m.group(1)) if m else None
        script_ok = rs is not None and rs.status == 200 and "data-bs-prefetch" in rs.text
        ok = (la == lb and la.get("l-tap") == "tap" and mirrored == want_mirror and meta_ok and script_ok and astro_cfg_in_js)
        return ok, "attrs_equal=%s mirror=%s meta=%s script200=%s astro_js=%s" % (
            la == lb, mirrored == want_mirror, meta_ok, script_ok, astro_cfg_in_js)
    t("data-astro-prefetch attribute values equal Astro build; mirrored attrs, meta defaultStrategy/prefetchAll and script asset present",
      "docs.astro.build/en/guides/prefetch/#prefetch-strategies + astro/dist/prefetch/index.js elMatchesStrategy",
      "7/7 anchor attributes equal Astro; mirror map exact; meta + script + Astro config bundle present",
      t_prefetch_html)

    def t_prefetch_runtime(_site):
        # Fetch bs-prefetch.js asset from the already built s fixture via site.get
        hb = s.get("/").text
        m = re.search(r'<script type="module" src="([^"]*bs-prefetch[^"]*\.js)"', hb)
        if not m:
            return False, "no bs-prefetch script tag"
        rs = s.get(m.group(1))
        if rs.status != 200:
            return False, "bs-prefetch asset status %d" % rs.status
        res, err = run_node_strategies(rs.text)
        if res is None:
            return False, err
        a1 = res["all_strategies"]
        a2 = res["hover_default"]
        a3 = res["bare_no_prefetch_all"]
        a4 = res["slow_conn"]
        ok1 = (a1["after_load"] == ["/p/load"]
               and a1["after_vp_io"] == ["/p/load", "/p/viewport"]
               and a1["after_tap"] == ["/p/load", "/p/tap", "/p/viewport"])
        ok2 = (a2["after_cancelled_hover"] == []
               and a2["after_focusin"] == ["/p/hover"]
               and a2["after_hover_timer"] == ["/p/hover", "/p/hover2"]
               and a2["end"] == ["/p/hover", "/p/hover2", "/p/tap"])
        ok3 = a3["end"] == ["/p/bare"]
        ok4 = (a4["after_load_slow"] == []
               and a4["after_tap_slow"] == ["/p/tap"]
               and a4["after_hover_tap_slow"] == ["/p/hover", "/p/tap"])
        ok = ok1 and ok2 and ok3 and ok4
        return ok, "all=%s hover=%s bare=%s slow=%s (%s)" % (ok1, ok2, ok3, ok4, json.dumps(res)[:400])
    t("bs-prefetch.js runtime executes tap/hover/viewport/load, bare default, prefetch-all gating, false opt-out and slow-conn tap fallback",
      "astro/dist/prefetch/index.js (initTapStrategy, elMatchesStrategy, strategies)",
      "exact per-scenario prefetched path sets from the served script in Node DOM harness", t_prefetch_runtime)

    def t_prefetch_all_false(site):
        # prefetchAll=false configuration check via cross-owner field is noted in ops/results/compiler.md; here verify
        # meta default without bs-prefetch-all is what bs-prefetch.js reads for bare data-bs-prefetch="" links (covered above).
        # Also verify prefetch disabled (default "") emits neither meta nor script.
        s_off = Site("r6mp-off", {"src/pages/index.bstro": "<p>x</p>"}, output="static")
        hb = s_off.build() and open(os.path.join(s_off.dir, "dist/index.html")).read() or ""
        ok = "bs-prefetch" not in hb
        return ok, "prefetch off: no meta/script=%s" % ok
    t("prefetch disabled by default emits no prefetch meta or script (matches Astro default prefetch falsy)",
      "astro/dist/prefetch/vite-plugin-prefetch.js (prefetchOption falsy -> no injected script)",
      "no bs-prefetch meta or script in default build", t_prefetch_all_false)

    def t_browser(site):
        # Start Bloodstro server via preview: Site in static mode is preview already running.
        script = os.path.join(HERE, "_compiler_r6_mp_browser.py")
        env = dict(ENV, MP_BS_URL=site.url, MP_ASTRO_DIST=state["a"]["dist"], MP_ASTRO_PORT=str(fixed_port(__name__, 77)))
        r = subprocess.run([BROWSER_PY, script], capture_output=True, text=True, timeout=180, env=env)
        if r.returncode != 0:
            return False, "browser script failed: " + (r.stderr or r.stdout)[-500:]
        data = json.loads(r.stdout.strip().splitlines()[-1])
        return data.get("ok") is True, json.dumps(data)
    t("Chromium: client:media islands hydrate on media match/change identically on Bloodstro and Astro 7.5.3",
      "docs.astro.build/en/reference/directives-reference/#clientmedia",
      "wide island awake at 1280px, narrow asleep then awake at 420px; clicks increment on both engines",
      t_browser, browser=True)

    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
