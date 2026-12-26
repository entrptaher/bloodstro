# usage: overflow.py <step> [width] -> scrollWidth per page on both twins (servers on 4480/4481), mobile shots to _work/shots/design-<page>-<step>-m[-astro].png
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (browser check)")
import sys
from playwright.sync_api import sync_playwright
step=sys.argv[1]; W=int(sys.argv[2]) if len(sys.argv)>2 else 390
pages={"home":"/","routes":"/routes","hello":"/hello","frhello":"/fr/hello","gallery":"/gallery","showcase":"/showcase","blog":"/blog","post":"/blog/islands-explained","about":"/about","data":"/data","styles":"/styles","directives":"/directives","docs":"/docs","hooks":"/hooks","transitions":"/transitions","paginate":"/paginate","slots":"/slots","scripts":"/scripts","fonts":"/fonts","search":"/search","404":"/nope"}
only=sys.argv[3].split(",") if len(sys.argv)>3 else None
out=os.path.expanduser("~/.cache/bloodstro-design/shots/"); os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch()
    for n,u in pages.items():
        if only and n not in only: continue
        r=[]
        for port,sfx in ((4480,""),(4481,"-astro")):
            pg=b.new_page(viewport={"width":W,"height":800}); pg.goto(f"http://127.0.0.1:{port}{u}"); pg.wait_for_timeout(600)
            sw=pg.evaluate("document.documentElement.scrollWidth")
            off=pg.evaluate("""()=>{const w=innerWidth;return [...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>w+1&&getComputedStyle(e).position!='fixed').slice(0,4).map(e=>e.tagName.toLowerCase()+'.'+e.className)}""")
            r.append((sw,off))
            if n in ("home","routes","hello","gallery","showcase"): pg.screenshot(path=f"{out}design-{n}-{step}-m{sfx}.png")
            pg.close()
        flag="OVER" if max(r[0][0],r[1][0])>W else "ok"
        print(n,flag,r[0][0],r[1][0],r[0][1] if r[0][0]>W else "")
    b.close()
