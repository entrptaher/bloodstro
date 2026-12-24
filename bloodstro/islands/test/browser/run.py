#!/usr/bin/env python3
"""Browser-level tests for Bloodstro islands (headless Chromium via Playwright, no Node).

Starts the Blood test site (examples/site) on a free port, loads its pages and checks:
server HTML exists before any JS, directives defer loading (by network request), hydration adopts
the server nodes instead of recreating them, events update only the dynamic nodes, and the
unmount / re-hydrate / props events work.

    islands/test/browser/run.sh            # builds everything, then runs this
    python run.py --site build/site --root build/_bs
"""
import argparse, gzip, json, os, socket, subprocess, sys, time, traceback
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--site", required=True, help="site binary (blood build examples/site)")
ap.add_argument("--root", required=True, help="directory served under /_bs/")
ap.add_argument("--only", help="run scenarios whose name contains this")
ap.add_argument("--lean", action="store_true", help="loader is the lean one: skip scenarios that need unmount/rehydrate/events")
args = ap.parse_args()

with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    PORT = s.getsockname()[1]
BASE = f"http://127.0.0.1:{PORT}"
env = dict(os.environ, BS_ROOT=os.path.abspath(args.root), BS_PORT=str(PORT))
server = subprocess.Popen([os.path.abspath(args.site)], env=env, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL)
for _ in range(100):
    try:
        socket.create_connection(("127.0.0.1", PORT), 0.1).close()
        break
    except OSError:
        time.sleep(0.05)
else:
    sys.exit("site did not start")

results = []


def scenario(fn):
    results.append(fn)
    return fn


class Watch:
    """Records requests, responses and console errors of a page."""

    def __init__(self, page):
        self.requests = []
        self.errors = []
        page.on("request", lambda r: self.requests.append((time.time(), r.url, r.resource_type)))
        page.on("console", lambda m: m.type in ("error", "warning") and self.errors.append(m.text))
        page.on("pageerror", lambda e: self.errors.append(str(e)))

    def urls(self, suffix=None):
        return [u for _, u, _ in self.requests if suffix is None or u.endswith(suffix) or suffix in u]

    def has(self, suffix):
        return any(suffix in u for _, u, _ in self.requests)


def hydrated(page, sel, timeout=5000):
    page.wait_for_selector(f"{sel}[hydrated]", timeout=timeout)


# Stamps every server-rendered data-bs node and counts nodes added or removed inside islands, so a
# test can prove hydration adopted the existing nodes.
STAMP = """
window.__added = 0; window.__removed = 0; window.__text = [];
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-bs]').forEach(n => n.__ssr = true);
  new MutationObserver(ms => ms.forEach(m => {
    if (m.type === 'childList') {
      window.__added += [...m.addedNodes].filter(n => n.nodeType === 1).length;
      window.__removed += [...m.removedNodes].filter(n => n.nodeType === 1).length;
      if (m.target.dataset && m.target.dataset.bs) window.__text.push(m.target.dataset.bs);
    }
    if (m.type === 'characterData' && m.target.parentElement && m.target.parentElement.dataset.bs) window.__text.push(m.target.parentElement.dataset.bs);
  })).observe(document.body, { childList: true, subtree: true, characterData: true });
});
"""


@scenario
def no_islands_means_no_js(browser):
    page = browser.new_page()
    w = Watch(page)
    page.goto(BASE + "/")
    page.wait_for_load_state("networkidle")
    assert page.inner_text("h1") == "No islands here"
    assert len(w.requests) == 1, w.requests  # the document only
    assert page.evaluate("document.querySelectorAll('script').length") == 0
    assert page.evaluate("customElements.get('bloodstro-island') === undefined")
    assert not w.errors, w.errors


@scenario
def server_html_exists_before_any_js(browser):
    ctx = browser.new_context(java_script_enabled=False)
    page = ctx.new_page()
    page.goto(BASE + "/islands")
    assert page.inner_text("#theme [data-bs=label]") == "light"
    assert page.inner_text("#search [data-bs=status]") == "Loading..."
    assert page.inner_text("#only bloodstro-island") == "loading counter"  # client:only: placeholder only
    page.goto(BASE + "/below")
    assert page.inner_text("#visible [data-bs=count]") == "10"
    assert page.inner_text("#media [data-bs=status]") == "Loading..."
    # the raw response, not the DOM, has it too
    raw = ctx.request.get(BASE + "/below").text()
    assert 'data-bs="count"' in raw and ">10</output>" in raw
    assert 'client="visible"' in raw and 'ssr' in raw
    ctx.close()


@scenario
def load_and_idle_start_early_visible_and_media_wait(browser):
    page = browser.new_page()
    w = Watch(page)
    page.goto(BASE + "/islands")
    hydrated(page, "#theme bloodstro-island")
    hydrated(page, "#search bloodstro-island")
    hydrated(page, "#only bloodstro-island")
    page.wait_for_load_state("networkidle")
    assert w.has("/_bs/bloodstro-islands.js")
    assert w.has("/_bs/theme_toggle.wasm") and w.has("/_bs/search.wasm") and w.has("/_bs/counter.wasm")
    assert w.has("/api/posts.json")
    # the search module comes before its data: the island fetches only once it runs
    t_wasm = min(t for t, u, _ in w.requests if u.endswith("/search.wasm"))
    t_data = min(t for t, u, _ in w.requests if u.endswith("/api/posts.json"))
    assert t_wasm < t_data

    page2 = browser.new_page()
    w2 = Watch(page2)
    page2.goto(BASE + "/below")
    page2.wait_for_load_state("networkidle")
    page2.wait_for_timeout(600)
    assert w2.has("/_bs/bloodstro-islands.js")  # the loader itself is tiny and always present
    assert not w2.has("counter.wasm"), "client:visible must wait for the viewport"
    assert not w2.has("search.wasm"), "client:media must wait for the query"
    assert not w2.has("/api/posts.json")
    assert page2.get_attribute("#visible bloodstro-island", "hydrated") is None
    assert not w.errors and not w2.errors, (w.errors, w2.errors)


@scenario
def visible_hydrates_on_scroll_and_adopts_nodes(browser):
    page = browser.new_page()
    page.add_init_script(STAMP)
    w = Watch(page)
    page.goto(BASE + "/below")
    page.wait_for_load_state("networkidle")
    assert not w.has("counter.wasm")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    hydrated(page, "#visible bloodstro-island")
    assert w.has("/_bs/counter.wasm")
    # true hydration: same DOM nodes, nothing added or removed, no text rewritten
    assert page.evaluate("document.querySelector('#visible [data-bs=count]').__ssr === true")
    assert page.evaluate("document.querySelector('#visible [data-bs=inc]').__ssr === true")
    assert page.evaluate("window.__added") == 0 and page.evaluate("window.__removed") == 0
    assert page.evaluate("window.__text.length") == 0, page.evaluate("window.__text")
    out = page.locator("#visible [data-bs=count]")
    handle = out.element_handle()
    assert out.inner_text() == "10"
    page.click("#visible [data-bs=inc]")
    page.click("#visible [data-bs=inc]")
    page.click("#visible [data-bs=dec]")
    assert out.inner_text() == "11"
    # only the count node changed; it is still the same element
    assert page.evaluate("window.__added") == 0 and page.evaluate("window.__removed") == 0
    assert set(page.evaluate("window.__text")) == {"count"}
    assert page.evaluate("(h) => h === document.querySelector('#visible [data-bs=count]')", handle)
    page.click("#visible [data-bs=reset]")
    assert out.inner_text() == "10"
    assert not w.errors, w.errors


@scenario
def media_directive_loads_when_query_matches(browser):
    page = browser.new_page(viewport={"width": 1000, "height": 700})
    w = Watch(page)
    page.goto(BASE + "/below")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    assert not w.has("search.wasm")
    page.set_viewport_size({"width": 1500, "height": 700})
    hydrated(page, "#media bloodstro-island")
    assert w.has("/_bs/search.wasm")
    page.fill("#media [data-bs=q]", "blood")
    page.wait_for_selector("#media [data-bs=results] li")
    assert not w.errors, w.errors


@scenario
def only_renders_client_side(browser):
    page = browser.new_page()
    w = Watch(page)
    page.goto(BASE + "/islands")
    hydrated(page, "#only bloodstro-island")
    assert page.inner_text("#only [data-bs=count]") == "3"
    assert page.locator("#only bloodstro-island p").count() == 0  # placeholder replaced
    assert page.get_attribute("#only [data-bs=inc]", "aria-label") == "increment"
    page.click("#only [data-bs=inc]")
    assert page.inner_text("#only [data-bs=count]") == "4"
    assert not w.errors, w.errors


@scenario
def theme_toggle_uses_storage_and_media(browser):
    ctx = browser.new_context(color_scheme="light")
    page = ctx.new_page()
    w = Watch(page)
    page.goto(BASE + "/islands")
    hydrated(page, "#theme bloodstro-island")
    page.wait_for_function("document.documentElement.dataset.theme === 'light'")
    page.click("#theme [data-bs=btn]")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    assert page.evaluate("document.documentElement.classList.contains('dark')")
    assert page.evaluate("localStorage.getItem('theme')") == "dark"
    assert page.inner_text("#theme [data-bs=label]") == "dark"
    assert page.get_attribute("#theme [data-bs=btn]", "aria-pressed") == "true"
    page.reload()
    hydrated(page, "#theme bloodstro-island")
    page.wait_for_function("document.documentElement.dataset.theme === 'dark'")
    page.click("#theme [data-bs=btn]")
    assert page.evaluate("localStorage.getItem('theme')") == "light"
    assert not page.evaluate("document.documentElement.classList.contains('dark')")
    assert not w.errors, w.errors
    ctx.close()
    dark = browser.new_context(color_scheme="dark")
    p2 = dark.new_page()
    p2.goto(BASE + "/islands")
    hydrated(p2, "#theme bloodstro-island")
    p2.wait_for_function("document.documentElement.dataset.theme === 'dark'")
    assert p2.evaluate("localStorage.getItem('theme')") is None  # media preference is not persisted
    dark.close()


@scenario
def search_filters_posts(browser):
    page = browser.new_page()
    page.add_init_script(STAMP)
    w = Watch(page)
    page.goto(BASE + "/islands")
    hydrated(page, "#search bloodstro-island")
    page.wait_for_function("document.querySelector('#search [data-bs=status]').textContent.includes('4 posts')")
    page.fill("#search [data-bs=q]", "blood")
    page.wait_for_function("document.querySelectorAll('#search [data-bs=results] li').length === 2")
    links = page.eval_on_selector_all("#search [data-bs=results] a", "els => els.map(e => [e.textContent, e.getAttribute('href')])")
    assert links[0] == ["Hello Blood", "/blog/hello-blood"], links
    assert links[1][0] == "Cooking with types"
    assert page.inner_text("#search [data-bs=status]") == "2 results."
    page.fill("#search [data-bs=q]", "wasm islands")
    page.wait_for_function("document.querySelectorAll('#search [data-bs=results] li').length === 1")
    assert page.inner_text("#search [data-bs=results] a") == "Islands in wasm"
    page.fill("#search [data-bs=q]", "zzzz")
    page.wait_for_function("document.querySelectorAll('#search [data-bs=results] li').length === 0")
    assert page.inner_text("#search [data-bs=status]") == "No results."
    # the form, input and list were adopted, never recreated
    assert page.evaluate("['form','q','status','results'].every(n => document.querySelector('#search [data-bs='+n+']').__ssr === true)")
    # Enter inside the form must not navigate
    page.press("#search [data-bs=q]", "Enter")
    assert page.url.endswith("/islands")
    assert w.urls("/api/posts.json").__len__() == 1
    assert not w.errors, w.errors


@scenario
def text_typed_before_hydration_is_kept(browser):
    page = browser.new_page()

    def slow(route):
        time.sleep(1.5)
        route.continue_()

    page.route("**/search.wasm", slow)
    page.goto(BASE + "/islands", wait_until="domcontentloaded")
    page.fill("#search [data-bs=q]", "pasta")  # before the island hydrates
    assert page.get_attribute("#search bloodstro-island", "hydrated") is None
    hydrated(page, "#search bloodstro-island", 10000)
    page.wait_for_function("document.querySelectorAll('#search [data-bs=results] li').length === 1")
    assert page.inner_text("#search [data-bs=results] a") == "Cooking with types"
    assert page.input_value("#search [data-bs=q]") == "pasta"


@scenario
def unmount_rehydrate_and_props_events(browser):
    page = browser.new_page()
    w = Watch(page)
    page.add_init_script("window.__ev = []; for (const t of ['hydrated','unmount','error']) document.addEventListener('bloodstro:' + t, e => window.__ev.push(t));")
    page.goto(BASE + "/below")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    hydrated(page, "#visible bloodstro-island")
    sel = "#visible bloodstro-island"
    out = page.locator("#visible [data-bs=count]")
    page.click("#visible [data-bs=inc]")
    assert out.inner_text() == "11"
    # props attribute change reaches the island
    page.evaluate(f"document.querySelector('{sel}').setAttribute('props', '{{\"start\":50}}')")
    page.wait_for_function("document.querySelector('#visible [data-bs=count]').textContent === '50'")
    # re-hydration: old instance stops (no double counting), a fresh one mounts over the same DOM
    page.evaluate("window.__ev = []")
    page.evaluate(f"document.querySelector('{sel}').dispatchEvent(new Event('bloodstro:rehydrate'))")
    page.wait_for_function("window.__ev.includes('hydrated')")
    assert page.evaluate("window.__ev").count("unmount") == 1
    assert page.get_attribute(sel, "hydrated") == ""
    page.click("#visible [data-bs=inc]")
    assert out.inner_text() == "51", out.inner_text()
    # unmount: the DOM stays, clicks do nothing
    page.evaluate(f"document.querySelector('{sel}').unmount()")
    page.wait_for_function("window.__ev.filter(e => e === 'unmount').length === 2")
    page.click("#visible [data-bs=inc]")
    assert out.inner_text() == "51"
    assert page.get_attribute(sel, "hydrated") is None
    # hydrating again from the API
    page.evaluate(f"document.querySelector('{sel}').hydrate()")
    hydrated(page, sel)
    page.wait_for_function("document.querySelector('#visible [data-bs=count]').textContent === '50'")  # state restarts from props
    page.click("#visible [data-bs=inc]")
    assert out.inner_text() == "51"
    # removing the element from the document unmounts it
    page.evaluate("window.__ev = []")
    page.evaluate(f"window.__el = document.querySelector('{sel}'); window.__el.remove()")
    assert page.evaluate("window.__el.hasAttribute('hydrated')") is False
    assert not w.errors, w.errors
    # the wasm module was fetched once and instantiated for every (re)hydration
    assert len(w.urls("counter.wasm")) == 1


@scenario
def two_islands_of_one_component_are_independent(browser):
    page = browser.new_page()
    page.goto(BASE + "/islands")
    hydrated(page, "#only bloodstro-island")
    page.evaluate("""() => {
      const copy = document.querySelector('#only bloodstro-island').cloneNode(true);
      copy.removeAttribute('hydrated'); copy.id = 'second'; copy.setAttribute('props', '{"start":100}');
      document.body.append(copy);
    }""")
    hydrated(page, "#second")
    page.click("#second [data-bs=inc]")
    assert page.inner_text("#second [data-bs=count]") == "101"
    assert page.inner_text("#only [data-bs=count]") == "3"


@scenario
def islands_remount_after_a_router_drops_the_manifest(browser):
    """A client router that restores a page from history can leave the page without <script id=bs-islands>; the
    islands of the restored body must still hydrate (the loader remembers the manifest it has read)."""
    page = browser.new_page()
    w = Watch(page)
    page.goto(BASE + "/islands")
    hydrated(page, "#only bloodstro-island")
    page.evaluate("""() => {
      document.getElementById('bs-islands').remove();
      const copy = document.querySelector('#only bloodstro-island').cloneNode(true);
      copy.removeAttribute('hydrated'); copy.id = 'restored'; copy.setAttribute('props', '{"start":10}');
      document.body.append(copy);
    }""")
    hydrated(page, "#restored")
    page.click("#restored [data-bs=inc]")
    assert page.inner_text("#restored [data-bs=count]") == "11"
    assert not w.errors, w.errors


@scenario
def framework_island_mounts_a_bundle_and_passes_props(browser):
    """`framework` islands (React/Preact/Vue/Solid bundles from the cli) import component-url and call default(el, props)."""
    page = browser.new_page()
    w = Watch(page)
    page.route("**/fw-test.js", lambda r: r.fulfill(content_type="text/javascript", body="""
      export default (el, props) => {
        window.__mounts = (window.__mounts || 0) + 1;
        const b = document.createElement('button'); let n = props.start; b.textContent = n;
        b.onclick = () => { n++; b.textContent = n };
        el.replaceChildren(b);
        return () => { window.__unmounts = (window.__unmounts || 0) + 1 };
      }"""))
    page.goto(BASE + "/islands")
    hydrated(page, "#only bloodstro-island")
    page.evaluate("""() => {
      const e = document.createElement('bloodstro-island');
      e.id = 'fw'; e.setAttribute('client', 'load'); e.setAttribute('framework', 'react'); e.setAttribute('component', 'Counter');
      e.setAttribute('component-url', '/_bs/fw-test.js'); e.setAttribute('props', '{"start":3}');
      document.body.append(e);
    }""")
    hydrated(page, "#fw")
    assert page.inner_text("#fw button") == "3"
    page.click("#fw button")
    assert page.inner_text("#fw button") == "4"
    assert page.evaluate("window.__mounts") == 1
    assert not w.errors, w.errors
    page.close()


@scenario
def broken_module_url_reports_error_and_keeps_server_html(browser):
    page = browser.new_page()
    w = Watch(page)
    page.add_init_script("window.__err = 0; document.addEventListener('bloodstro:error', () => window.__err++)")
    page.goto(BASE + "/below")
    page.evaluate("document.querySelector('#visible bloodstro-island').setAttribute('component-url', '/_bs/missing.wasm')")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_function("window.__err > 0")
    assert page.inner_text("#visible [data-bs=count]") == "10"  # server markup survives
    assert page.get_attribute("#visible bloodstro-island", "hydrated") is None


@scenario
def focus_clipboard_keys_and_scroll_ops(browser):
    ctx = browser.new_context()
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=BASE)
    page = ctx.new_page()
    w = Watch(page)
    page.goto(BASE + "/shortcuts")
    hydrated(page, "bloodstro-island")
    assert page.inner_text("[data-bs=n]") == "2"  # COUNT answered with the number of p.item
    # "/" focuses the field and the key itself is not typed into it
    page.keyboard.press("/")
    assert page.evaluate("document.activeElement && document.activeElement.dataset.bs") == "q"
    assert page.input_value("[data-bs=q]") == "", "the slash must be swallowed (preventDefault)"
    # while typing in the field "/" is text, not a shortcut
    page.keyboard.type("a/b")
    assert page.input_value("[data-bs=q]") == "a/b"
    # a key the island did not ask for, and "/" with ctrl held, do nothing
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("x")
    assert page.evaluate("document.activeElement === document.body")
    page.keyboard.press("Control+/")
    assert page.evaluate("document.activeElement === document.body")
    page.keyboard.press("/")
    assert page.evaluate("document.activeElement.dataset.bs") == "q"
    # clipboard: writes the node's text, label flips and returns after the timer
    page.click("[data-bs=copy]")
    page.wait_for_function("document.querySelector('[data-bs=copy]').textContent === 'Copied'")
    assert page.evaluate("navigator.clipboard.readText()") == "bloodstro new blog"
    page.wait_for_function("document.querySelector('[data-bs=copy]').textContent === 'Copy'", timeout=3000)
    # window scroll: payload is scrollY; Top scrolls back; Last scrolls the last p.item into view
    page.evaluate("window.scrollTo(0, 500)")
    page.wait_for_function("document.querySelector('[data-bs=y]').textContent === '500'")
    page.evaluate("document.querySelector('[data-bs=last]').click()")
    page.wait_for_function("document.getElementById('last-item').getBoundingClientRect().top < innerHeight")
    page.evaluate("document.querySelector('[data-bs=top]').click()")
    page.wait_for_function("window.scrollY === 0")
    assert not w.errors, w.errors
    ctx.close()


@scenario
def unmount_removes_global_listeners(browser):
    page = browser.new_page()
    page.goto(BASE + "/shortcuts")
    hydrated(page, "bloodstro-island")
    page.evaluate("document.querySelector('bloodstro-island').unmount()")
    page.wait_for_function("!document.querySelector('bloodstro-island').hasAttribute('hydrated')")
    page.evaluate("window.scrollTo(0, 300)")
    page.keyboard.press("/")
    page.wait_for_timeout(200)
    assert page.evaluate("document.activeElement === document.body"), "the key listener must be gone after unmount"
    assert page.inner_text("[data-bs=y]") == "0"


def sizes():
    out = {}
    for name in sorted(os.listdir(args.root)):
        p = os.path.join(args.root, name)
        raw = open(p, "rb").read()
        row = {"raw": len(raw), "gzip": len(gzip.compress(raw, 9))}
        try:
            import brotli
            row["brotli"] = len(brotli.compress(raw, quality=11))
        except ImportError:
            r = subprocess.run(["brotli", "-c", "-q", "11", p], capture_output=True)
            if r.returncode == 0:
                row["brotli"] = len(r.stdout)
        out[name] = row
    return out


FULL_ONLY = {"unmount_removes_global_listeners", "unmount_rehydrate_and_props_events", "broken_module_url_reports_error_and_keeps_server_html"}
failed = 0
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for fn in results:
            if args.only and args.only not in fn.__name__:
                continue
            if args.lean and fn.__name__ in FULL_ONLY:
                print(f"SKIP {fn.__name__} (full loader only)")
                continue
            t0 = time.time()
            try:
                fn(browser)
                print(f"PASS {fn.__name__} ({time.time() - t0:.1f}s)")
            except Exception:
                failed += 1
                print(f"FAIL {fn.__name__}")
                traceback.print_exc()
        browser.close()
finally:
    server.terminate()
    server.wait(5)

print("\nsizes (bytes):")
print(json.dumps(sizes(), indent=1))
print(f"\n{len(results) - failed if not args.only else 'n/a'} passed, {failed} failed")
sys.exit(1 if failed else 0)
