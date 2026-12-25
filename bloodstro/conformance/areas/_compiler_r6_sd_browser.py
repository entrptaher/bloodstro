"""Browser check for compiler_r6_serverdefer (run with BROWSER_PY, only when BS_VISUAL=1)."""
import json, os
from playwright.sync_api import sync_playwright

base = os.environ["SD_BS_URL"]
out = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))

    page.goto(base + "/slots", wait_until="networkidle")
    page.wait_for_function("document.querySelectorAll('section.card').length === 4", timeout=15000)
    out["slots_cards"] = page.locator("section.card").count()
    out["slot_default_bold"] = page.locator("section.card").nth(1).locator(".body b").inner_text()
    out["slot_header_em"] = page.locator("section.card").nth(1).locator(".head em").inner_text()
    out["slot_fallback_applied"] = "def-body" in page.locator("section.card").nth(0).inner_text()
    out["footer_items"] = page.locator("section.card").nth(1).locator(".foot li").count()

    page.goto(base + "/with-island", wait_until="networkidle")
    page.wait_for_selector('bloodstro-island[hydrated] [data-bs="inc"]', timeout=20000)
    page.wait_for_function("document.querySelectorAll('bloodstro-island[hydrated]').length >= 2", timeout=20000)
    counts = page.locator("bloodstro-island output[data-bs=count]").all_inner_texts()
    # template island (start=5) is first inside .wi; click its increment
    btn = page.locator(".wi bloodstro-island [data-bs='inc']").first
    btn.click()
    page.wait_for_timeout(200)
    after = page.locator("bloodstro-island output[data-bs=count]").all_inner_texts()
    out["before_counts"] = counts
    out["after_counts"] = after
    out["errors"] = errs
    b.close()

out["ok"] = (
    out.get("slots_cards") == 4
    and out.get("slot_default_bold") == "bold"
    and out.get("slot_header_em") == "H"
    and out.get("slot_fallback_applied") is True
    and out.get("footer_items") == 2
    and "6" in out.get("after_counts", [])
    and "6" not in out.get("before_counts", [])
    and not out.get("errors")
)
print(json.dumps(out))
