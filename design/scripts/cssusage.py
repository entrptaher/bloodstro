# usage: cssusage.py <base-url> <out.json> [extra paths]: per page, the selectors (media|selector) that match, either theme.
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (lead's visual phase)")
import sys, json, re, urllib.request
from playwright.sync_api import sync_playwright
base, out = sys.argv[1].rstrip("/"), sys.argv[2]
sm = urllib.request.urlopen(base + "/sitemap-0.xml").read().decode()
pages = sorted({re.sub(r"^https?://[^/]+", "", u) or "/" for u in re.findall(r"<loc>([^<]+)</loc>", sm)}) + ["/does-not-exist"] + sys.argv[3:]
JS = r"""() => {
  const strip = s => s.replace(/::?(hover|focus-visible|focus-within|focus|active|visited|before|after|selection|placeholder|marker|-webkit-[a-z-]+|first-letter|first-line)(\([^)]*\))?/g, '').trim() || '*';
  const out = [];
  const walk = (list, media) => { for (const r of list) {
    if (r.selectorText !== undefined) { for (const s of r.selectorText.split(/,(?![^(]*\))/)) { let m; try { m = !!document.querySelector(strip(s)) } catch (e) { m = true } if (m) out.push(media + '|' + s.trim()) } }
    else if (r.cssRules) walk(r.cssRules, (media ? media + ' ' : '') + (r.conditionText || r.name || '')) } };
  for (const sh of document.styleSheets) { try { walk(sh.cssRules, '') } catch (e) {} }
  return out;
}"""
res = {"pages": {}}
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 900})
    for u in pages:
        pg.goto(base + u); pg.wait_for_timeout(250)
        a = pg.evaluate(JS)
        pg.evaluate("document.documentElement.dataset.theme='light'")
        l = pg.evaluate(JS)
        res["pages"][u] = sorted(set(a) | set(l))
    b.close()
json.dump(res, open(out, "w"))
print(len(pages), "pages")
