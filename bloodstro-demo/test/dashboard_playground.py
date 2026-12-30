"""Browser checks for a server build of Field Notes. Run from the built demo directory."""

import os
import socket
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


def dashboard(browser, url):
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    response = page.goto(url + "/dashboard")
    assert response.status == 200 and "no-store" in response.headers["cache-control"]
    status = page.locator('[data-bs="status"]')
    total = page.locator('[data-bs="total"]')
    notes = page.locator(".dash-notes li")
    expect(status).to_have_text("Live · 5s")
    feed = page.request.get(url + "/api/dashboard.json")
    assert feed.ok and "no-store" in feed.headers["cache-control"]
    before = feed.json()
    expect(total).to_have_text(str(before["total"]))

    def sign(name, message):
        result = page.request.post(url + "/guestbook", form={"author": name, "message": message},
                                   max_redirects=0)
        assert result.status == 303

    message = 'A "quoted" note & <strong>literal</strong> café'
    sign("River", message)
    expect(total).to_have_text(str(before["total"] + 1), timeout=10000)
    expect(notes.first.locator("span")).to_have_text(message)
    expect(notes.first.locator("meter")).to_have_attribute("value", str(len(message)))
    expect(notes.first.locator("span strong")).to_have_count(0)
    page.locator('[data-bs="pause"]').click()
    expect(status).to_have_text("Paused")
    sign("River", "Another entry")
    page.route("**/api/dashboard.json", lambda route: route.fulfill(status=503), times=1)
    page.get_by_role("button", name="Refresh").click()
    expect(status).to_contain_text("Stale")
    expect(total).to_have_text(str(before["total"] + 1))
    page.get_by_role("button", name="Refresh").click()
    expect(total).to_have_text(str(before["total"] + 2))
    expect(status).to_have_text("Paused")
    for n in range(7):
        sign("River", f"Note {n}")
    page.locator('[data-bs="pause"]').click()
    expect(total).to_have_text(str(before["total"] + 9))
    expect(status).to_have_text("Live · 5s")
    expect(notes).to_have_count(6)
    expect(notes.first.locator("span")).to_have_text("Note 6")
    expect(notes.last.locator("span")).to_have_text("Note 1")
    after = page.request.get(url + "/api/dashboard.json").json()
    expect(page.locator('[data-bs="writers"]')).to_have_text(str(after["writers"]))
    characters = before["characters"] + len(message) + len("Another entry") + 7 * len("Note 0")
    expect(page.locator('[data-bs="characters"]')).to_have_text(str(characters))
    assert not errors, errors
    page.close()

    static = browser.new_page(java_script_enabled=False)
    static.goto(url + "/dashboard")
    expect(static.locator(".dash-notes li").first).to_contain_text("Note 6")
    expect(static.locator('[data-bs="controls"]')).to_be_hidden()
    static.close()


def playground(browser, url):
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url + "/playground")
    counters = page.locator("bloodstro-island[component=Counter][hydrated]")
    expect(counters).to_have_count(2)
    expect(counters.first).to_have_attribute("client", "load")
    expect(counters.last).to_have_attribute("client", "idle")
    counters.first.get_by_role("button", name="Increment").click()
    expect(page.locator("output")).to_have_text(["8", "42"])

    def run(code):
        page.locator("#code").fill(code)
        page.get_by_role("button", name="Run snippet").click()
        expect(page.locator("#code")).to_have_value(code)

    page.get_by_role("link", name="Scoped CSS").click()
    expect(page.locator(".swatch")).to_have_count(2)
    page.get_by_role("link", name="Slots").click()
    expect(page.locator(".callout.tip")).to_contain_text("First draft")
    code = ('<Counter client:load start={-5} />\n'
            '<Swatch color="#234abc" label="Night" />\n'
            '<Callout type="warning" title="Caution"><b>plain text</b></Callout>')
    run(code)
    expect(counters).to_have_count(1)
    expect(page.locator("output")).to_have_text("-5")
    expect(page.locator(".swatch .chip")).to_have_css("background-color", "rgb(35, 74, 188)")
    expect(page.locator(".callout.warning")).to_contain_text("<b>plain text</b>")
    expect(page.locator(".callout b")).to_have_count(0)
    assert "code=" in page.url
    page.reload()
    expect(page.locator("output")).to_have_text("-5")
    run('<Counter client:load start={5} />\n<Swatch color="red" label="Invalid" />')
    expect(page.get_by_role("alert")).to_contain_text("Line 2")
    expect(page.locator("output")).to_have_count(0)
    run("\n".join(["<Counter client:load start={3} />"] * 7))
    expect(page.get_by_role("alert")).to_contain_text("Line 7")
    run("</textarea><img src=x>")
    expect(page.get_by_role("alert")).to_contain_text("Line 1")
    expect(page.locator(".play img")).to_have_count(0)
    page.get_by_role("link", name="Reset").click()
    expect(counters).to_have_count(2)
    assert not errors, errors
    page.close()


def main():
    with tempfile.TemporaryDirectory() as work, sync_playwright() as pw:
        # Keep all writes off the developer's guestbook, including when a test fails.
        db = Path(work) / "test.db"
        with sqlite3.connect("file:.bloodstro/content.db?mode=ro", uri=True) as src, sqlite3.connect(db) as dst:
            src.backup(dst)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        server = subprocess.Popen(
            ["./dist/server", "--in-process", "--host", "127.0.0.1", "--port", str(port)],
            env={**os.environ, "BLOODSTRO_DATABASE_FILE": str(db)},
        )
        try:
            for _ in range(100):
                try:
                    with urlopen(url + "/api/dashboard.json", timeout=1):
                        break
                except URLError:
                    if server.poll() is not None:
                        raise
                    time.sleep(.05)
            else:
                raise RuntimeError("Demo server did not start")
            browser = pw.chromium.launch()
            dashboard(browser, url)
            playground(browser, url)
            browser.close()
            print("Dashboard and playground checks passed")
        finally:
            server.terminate()
            server.wait(timeout=5)


if __name__ == "__main__":
    main()
