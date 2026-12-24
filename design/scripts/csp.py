# usage: csp.py <base-url>...  -> CSP console violations per page (server builds)
import os as _os, sys as _sys
if _os.environ.get("BS_VISUAL") != "1": _sys.exit("browser check: runs only with BS_VISUAL=1 (lead's visual phase)")
import sys
from playwright.sync_api import sync_playwright
pages = ["/cookies", "/island", "/session", "/"]
with sync_playwright() as p:
    b = p.chromium.launch()
    for base in sys.argv[1:]:
        for u in pages:
            pg = b.new_page(); msgs = []
            pg.on("console", lambda m: msgs.append(m.text) if "Content Security Policy" in m.text or "Refused" in m.text else None)
            r = pg.goto(base + u); pg.wait_for_timeout(1200)
            csp = (r.headers.get("content-security-policy") or "")[:60] if r else ""
            print(f"{base}{u} status={r.status if r else '-'} csp={'yes' if csp else 'no'} violations={len(msgs)}", msgs[:2])
            pg.close()
    b.close()
