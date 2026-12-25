"""Chromium check for U21 client:media (run only when BS_VISUAL=1).
Serves Astro 7.5.3's built dist on a local port and compares media-query hydration against Bloodstro:
a wide-only island hydrates at 1280px while a narrow-only island stays asleep, and narrowing to 420px wakes the narrow one."""
import functools
import http.server
import json
import os
import sys
from playwright.sync_api import sync_playwright

bs_url = os.environ["MP_BS_URL"]
astro_dir = os.environ["MP_ASTRO_DIST"]
port = int(os.environ["MP_ASTRO_PORT"])


def probe_bs(page):
    page.goto(bs_url + "/media", wait_until="networkidle")
    tags = page.locator("bloodstro-island")
    wide_sel = "bloodstro-island:nth-of-type(2) [data-bs=\"inc\"]"
    out_wide = "bloodstro-island:nth-of-type(2) output[data-bs=\"count\"]"
    wide_asleep_narrow = "hydrated" not in (tags.nth(0).get_attribute("class") or "") and tags.nth(0).get_attribute("hydrated") is None
    # wait for wide island to hydrate, then click it
    page.wait_for_function("document.querySelectorAll('bloodstro-island')[1].hasAttribute('hydrated')", timeout=15000)
    w0 = page.locator(out_wide).inner_text()
    page.locator(wide_sel).click()
    page.wait_for_function(f"document.querySelector('bloodstro-island:nth-of-type(2) output[data-bs=\\'count\\']').textContent.trim() !== '{w0}'", timeout=5000)
    w1 = page.locator(out_wide).inner_text()
    narrow_before = tags.nth(0).get_attribute("hydrated")
    page.set_viewport_size({"width": 420, "height": 800})
    page.wait_for_function("document.querySelectorAll('bloodstro-island')[0].hasAttribute('hydrated')", timeout=15000)
    n0 = page.locator("bloodstro-island:nth-of-type(1) output[data-bs='count']").inner_text()
    page.locator("bloodstro-island:nth-of-type(1) [data-bs='inc']").click()
    page.wait_for_function(f"document.querySelector('bloodstro-island:nth-of-type(1) output[data-bs=\\'count\\']').textContent.trim() !== '{n0}'", timeout=5000)
    n1 = page.locator("bloodstro-island:nth-of-type(1) output[data-bs='count']").inner_text()
    return {"wide_asleep_narrow": wide_asleep_narrow, "narrow_before": narrow_before, "w": [w0, w1], "n": [n0, n1]}


def probe_astro(page):
    page.goto(f"http://127.0.0.1:{port}/media/", wait_until="networkidle")
    btn0 = page.locator("astro-island:nth-of-type(1) button")
    btn1 = page.locator("astro-island:nth-of-type(2) button")
    # wide island (index 1) hydrates at 1280px; click until its count increments
    b0 = btn1.inner_text()
    for _ in range(20):
        page.wait_for_timeout(150)
        btn1.click()
        if btn1.inner_text() != b0:
            break
    w1 = btn1.inner_text()
    # narrow island (index 0) is not hydrated yet: clicking does not change its label
    a0 = btn0.inner_text()
    btn0.click()
    page.wait_for_timeout(300)
    narrow_stayed = btn0.inner_text() == a0
    page.set_viewport_size({"width": 420, "height": 800})
    w_for_n = None
    for _ in range(30):
        page.wait_for_timeout(150)
        btn0.click()
        if btn0.inner_text() != a0:
            w_for_n = btn0.inner_text()
            break
    return {"narrow_stayed": narrow_stayed, "w": [b0, w1], "a": [a0, w_for_n]}


def main():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    handler = functools.partial(Quiet, directory=astro_dir)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    import threading
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 1280, "height": 800})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            r_bs = probe_bs(pg)
            pg2 = b.new_page(viewport={"width": 1280, "height": 800})
            pg2.on("pageerror", lambda e: errs.append(str(e)))
            r_a = probe_astro(pg2)
            b.close()
        ok = (r_bs["wide_asleep_narrow"] and r_bs["narrow_before"] is None
              and int(r_bs["w"][1]) == int(r_bs["w"][0]) + 1
              and int(r_bs["n"][1]) == int(r_bs["n"][0]) + 1
              and r_a["narrow_stayed"] and r_a["w"][1] and r_a["w"][0] and r_a["w"][1] != r_a["w"][0]
              and r_a["a"][1] and r_a["a"][1] != r_a["a"][0])
        print(json.dumps({"ok": ok, "bs": r_bs, "astro": r_a, "errs": errs}))
    finally:
        srv.shutdown()
        srv.server_close()


main()
