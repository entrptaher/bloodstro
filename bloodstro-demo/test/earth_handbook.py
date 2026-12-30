"""Run against the static preview or the server build. Requires Pillow and Playwright."""
import io
import json
import os
import re
import sys
from pathlib import Path
from urllib.request import urlopen

from PIL import Image
from playwright.sync_api import expect, sync_playwright

base = sys.argv[1].rstrip("/")
src = Path(__file__).resolve().parents[1] / "src"
chapters = {f.stem: json.loads(f.read_text()) for f in (src / "data/earth").glob("*.json")}
guide_count = len(list((src / "content/handbook").glob("*.md")))
photos = [photo for chapter in chapters.values() for photo in chapter["frames"]]


def get(path):
    with urlopen(base + path, timeout=10) as response:
        return response.read()


def documents():
    records = json.loads(get("/docs/handbook/search.json"))
    pages = {r["url"].split("#")[0] for r in records}
    original = json.loads(get("/docs/search.json"))
    assert len(original) == 6 and {r["url"] for r in original} <= pages
    assert guide_count >= 12 and len(pages) == len(original) + guide_count
    for path in pages:
        html = get(path).decode()
        for row in records:
            url, _, anchor = row["url"].partition("#")
            if url == path and anchor:
                assert f'id="{anchor}"' in html, row
    assert len(re.findall("<picture>", get("/gallery").decode())) == 3


def photographs():
    assert len(photos) == len({p["code"] for p in photos}) >= 16
    for photo in photos:
        code = photo["code"]
        html = get("/gallery/earth/" + code).decode()
        assert "https://images.nasa.gov/details/" + code in html
        assert photo["credit"] in html
        for size, field in [("small", "small_width"), ("medium", "width")]:
            path = f"/earth/{size}/{code}.jpg"
            image = Image.open(io.BytesIO(get(path)))
            assert image.format == "JPEG" and image.width == photo[field]
            assert f"{path} {image.width}w" in html
            if size == "medium":
                assert image.height == photo["height"]
            image.verify()


def browse(browser):
    page = browser.new_page(java_script_enabled=False, viewport={"width": 320, "height": 720})
    page.goto(base + "/gallery/earth")
    for slug, chapter in chapters.items():
        page.locator(f'label[for="{slug}"]').click()
        expect(page.locator(".orbit-grid a:visible")).to_have_count(len(chapter["frames"]))
    page.locator('label[for="all"]').click()
    expect(page.locator(".orbit-grid a:visible")).to_have_count(len(photos))
    for suffix in [""] + ["/" + slug for slug in chapters]:
        path = "/atlas" + suffix
        page.goto(base + path)
        expect(page.locator("html")).to_have_attribute("lang", "en")
        page.locator('header a[lang="fr"]').click()
        expect(page).to_have_url(base + "/fr" + path)
        expect(page.locator("html")).to_have_attribute("lang", "fr")
        expect(page.locator('header a[aria-current="page"]')).to_have_text("Français")
        expect(page.locator('link[hreflang="en"]')).to_have_attribute("href", "https://fieldnotes.example" + path)
        if suffix:
            frames = chapters[suffix[1:]]["frames"]
            assert [img.get_attribute("alt") for img in page.locator("figure img").all()] == [f["fr_alt"] for f in frames]
    page.goto(base + "/docs/handbook")
    expect(page.locator("#handbook-query")).to_be_hidden()
    expect(page.locator(".docs-side details a")).to_have_count(guide_count)
    page.close()


def search(browser):
    page = browser.new_page(reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "/docs/handbook")
    query = page.locator("#handbook-query")
    hits = page.locator(".handbook-search li a")
    query.fill("PRIORITY   route")
    expect(hits.first).to_have_attribute("href", "/docs/guides/routing#route-priority")
    query.fill("pixel ratio")
    expect(hits.first).to_have_attribute("href", "/docs/handbook/images#read-the-srcset")
    query.fill("zzz-unmatched")
    expect(page.locator(".handbook-search [role=status]")).to_contain_text("No results")
    query.fill("")
    expect(hits).to_have_count(0)
    query.fill("read srcset")
    hits.first.click()
    expect(page).to_have_url(base + "/docs/handbook/images#read-the-srcset")
    expect(page.locator("#read-the-srcset")).to_have_text("Read the srcset")
    page.route("**/docs/handbook/search.json", lambda route: route.abort())
    page.reload()
    expect(page.locator(".handbook-search [role=status]")).to_contain_text("Search unavailable")
    expect(page.locator(".docs-side details a")).to_have_count(guide_count)
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    documents()
    photographs()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"), args=["--no-sandbox"])
        browse(browser)
        search(browser)
        browser.close()
    print("Gallery, atlas, handbook and search checks passed.")
