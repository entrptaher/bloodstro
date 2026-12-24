# layout-shift sources on / and /blog (preview on 4480): bloodstro/islands/.venv/bin/python design/scripts/cls_probe.py
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (lead's visual phase)")
from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as p:
    b=p.chromium.launch(); 
    for u in ("/","/blog"):
        pg=b.new_page(viewport={"width":412,"height":823})
        pg.add_init_script("""window.__ls=[];new PerformanceObserver(l=>{for(const e of l.getEntries()){window.__ls.push({v:e.value,t:Math.round(e.startTime),src:(e.sources||[]).map(s=>(s.node&&s.node.nodeName?(s.node.nodeName+'.'+(s.node.className&&s.node.className.baseVal!==undefined?s.node.className.baseVal:s.node.className)+' '+(s.node.textContent||'').slice(0,30)):'?')+' '+JSON.stringify(s.previousRect)+'->'+JSON.stringify(s.currentRect))})}}).observe({type:'layout-shift',buffered:true})""")
        pg.goto("http://127.0.0.1:4480"+u); pg.wait_for_timeout(3000)
        for e in pg.evaluate("window.__ls"): print(u,e)
    b.close()
