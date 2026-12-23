#!/usr/bin/env python3
"""Playwright checks of the three islands against a running site. usage: islands.py http://127.0.0.1:4411
Run with the venv in bloodstro/islands/.venv (see bloodstro/islands/test/browser/run.sh)."""
import sys
from playwright.sync_api import sync_playwright
base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4411").rstrip("/")
fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok: fails.append(name)
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context()
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    # Search (client:idle)
    page.goto(base + "/search")
    page.wait_for_selector("bloodstro-island[component=Search][hydrated]", timeout=10000)
    page.fill("input[type=search]", "css")
    page.wait_for_selector('a[href^="/blog/"]', timeout=5000)
    hits = page.locator('a[href^="/blog/"]').count()
    check("search: 'css' lists posts", hits >= 2, hits)
    check("search: result links to a post", page.locator('a[href^="/blog/"]').first.get_attribute("href").startswith("/blog/"))
    page.fill("input[type=search]", "zzzzqqq")
    page.wait_for_function("document.querySelectorAll('main a[href^=\"/blog/\"]').length === 0", timeout=3000)
    check("search: no hits clears the list", True)
    # Counter (client:visible)
    page.goto(base + "/about")
    page.locator("button[aria-label=Increment]").scroll_into_view_if_needed()
    page.wait_for_selector("bloodstro-island[component=Counter][hydrated]", timeout=10000)
    page.click('button[aria-label="Increment"]'); page.click('button[aria-label="Increment"]')
    check("counter: increments", page.inner_text("output") == "2", page.inner_text("output"))
    page.click('button[aria-label="Decrement"]')
    check("counter: decrements", page.inner_text("output") == "1", page.inner_text("output"))
    # Theme toggle (client:load)
    page.goto(base + "/")
    page.wait_for_selector("bloodstro-island[component=ThemeToggle][hydrated]", timeout=10000)
    page.click('button[aria-label="Toggle theme"]')
    check("theme: dark after click", page.evaluate("document.documentElement.dataset.theme") == "dark")
    page.reload()
    check("theme: persisted over reload", page.evaluate("document.documentElement.dataset.theme") == "dark")
    page.wait_for_selector("bloodstro-island[component=ThemeToggle][hydrated]", timeout=10000)
    page.click('button[aria-label="Toggle theme"]')
    check("theme: light after second click", page.evaluate("document.documentElement.dataset.theme") == "light")
    # a page without an island ships no island script
    page.goto(base + "/blog/why-static-first")
    check("post page loads only the theme island", page.locator("bloodstro-island").count() == 1)
    check("no console/page errors", not errors, errors)
    b.close()
print("FAILED" if fails else "all island checks passed")
sys.exit(1 if fails else 0)
