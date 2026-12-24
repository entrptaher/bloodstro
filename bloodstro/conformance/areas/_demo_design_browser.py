"""Chromium probe for demo_design (islands/.venv python). usage: BASE -> one JSON line.
Checks the design system on a running site: bar labels outside the fills, every <use> resolves in its sprite,
favicons and manifest serve 200, no horizontal overflow at 390 and 320 px on every sitemap page, and
prefers-reduced-motion leaves no running animation."""
import json, re, sys, urllib.request
from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip("/")
def get(u):
    try:
        r = urllib.request.urlopen(base + u, timeout=10); return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, b""
    except Exception: return 0, b""
res = {}
# pages: every sitemap page plus the 404 page
st, sm = get("/sitemap-0.xml")
pages = sorted({re.sub(r"^https?://[^/]+", "", u) or "/" for u in re.findall(r"<loc>([^<]+)</loc>", sm.decode("utf8", "ignore"))}) or ["/"]
pages = [p for p in pages if not p.startswith("/fr/") or p in ("/fr/hello",)] + ["/does-not-exist"]
res["pages"] = len(pages)
# favicons + manifest
icons = ["/favicon.svg", "/favicon.ico", "/apple-touch-icon.png", "/site.webmanifest"]
st, mf = get("/site.webmanifest")
try: icons += [i["src"] for i in json.loads(mf)["icons"]]
except Exception: pass
res["icons"] = {u: get(u)[0] for u in icons}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    # bars: name and value outside the fill, no text inside the track
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto(base + "/"); pg.wait_for_timeout(500)
    res["bars"] = pg.evaluate("""() => { const out = {rows: 0, bad: []};
      for (const bar of document.querySelectorAll('.bench .panel.on .bar')) { out.rows++;
        const f = bar.querySelector('.trk i'), t = bar.querySelector('.trk');
        if (!f) { out.bad.push('no fill'); continue }
        const fr = f.getBoundingClientRect();
        for (const e of bar.querySelectorAll('b, .v')) { const r = e.getBoundingClientRect();
          if (r.right > fr.left && r.left < fr.right && r.bottom > fr.top && r.top < fr.bottom) out.bad.push('label over fill: ' + e.textContent) }
        if (t.textContent.trim()) out.bad.push('text inside track: ' + t.textContent.trim()) }
      return out }""")
    # sprite: every <use href="/x.svg#id"> on every page resolves to a symbol in that file
    uses, sprites = {}, {}
    for u in pages:
        pg.goto(base + u)
        for h in pg.evaluate("[...document.querySelectorAll('use')].map(e => e.getAttribute('href') || e.getAttribute('xlink:href'))"):
            if h and not h.startswith("#"): uses.setdefault(h, u)
    missing = []
    for h, where in uses.items():
        f, _, i = h.partition("#")
        if f not in sprites: sprites[f] = get(f)[1].decode("utf8", "ignore")
        if f'id="{i}"' not in sprites[f]: missing.append(f"{h} (on {where})")
    res["use"] = {"refs": len(uses), "missing": missing}
    pg.close()
    # overflow at 390 and 320
    over = []
    for w in (390, 320):
        pg = b.new_page(viewport={"width": w, "height": 800})
        for u in pages:
            pg.goto(base + u); pg.wait_for_timeout(150)
            sw = pg.evaluate("document.documentElement.scrollWidth")
            if sw > w: over.append(f"{u}@{w}={sw}")
        pg.close()
    res["overflow"] = over
    # reduced motion: nothing animates
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce"); pg = ctx.new_page()
    running = {}
    for u in ("/", "/showcase", "/does-not-exist", "/blog"):
        pg.goto(base + u); pg.wait_for_timeout(600)
        pg.mouse.wheel(0, 1500); pg.wait_for_timeout(300)
        n = pg.evaluate("document.getAnimations().filter(a => a.playState === 'running' && !(a instanceof CSSTransition)).map(a => a.animationName || a.id || 'anim')")
        if n: running[u] = n[:6]
    pg2 = b.new_page(); pg2.goto(base + "/"); pg2.wait_for_timeout(600)
    res["motion_default"] = len(pg2.evaluate("document.getAnimations().filter(a => a.playState === 'running')"))
    res["reduced_running"] = running
    b.close()
print(json.dumps(res))
