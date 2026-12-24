"""Build/dev: HMR like Astro 7.5.3 dev (Vite): a style-only edit updates the styles without reloading the page, an
island edit re-mounts that island without reloading the rest, any other edit reloads (docs.astro.build/en/guides/
styling/, Vite HMR). Checked in Chromium (areas/_hmr_browser.py) against `bloodstro dev`."""
import json
from lib import *
import lib

SUSPECT = "cli/src/dev.blood (classify_change, build id kind), rt/src/server.blood (dev_head client)"
AREA = "build_dev_hmr"
PY = "/home/ubuntu/dev/bloodstro/islands/.venv/bin/python"
FIX = "/home/ubuntu/dev/bloodstro/cli/fixtures/site/src/islands"

FILES = {
    "src/pages/index.bstro": "---\nimport Counter from \"../islands/Counter.bstro\"\n---\n<html><head><title>h</title></head><body>"
                             "<h1>One</h1><p class=\"t\">text</p><Counter client:load start={3} />"
                             "<style>\n  p.t { color: rgb(255, 0, 0); }\n</style></body></html>\n",
    "src/islands/Counter.island.blood": open(os.path.join(FIX, "Counter.island.blood")).read(),
    "src/islands/Counter.bstro": open(os.path.join(FIX, "Counter.bstro")).read(),
}


def suites():
    if not lib.browser_ready():
        # browser-only area: runs in the visual phase (BS_VISUAL=1); every check is a SKIP until then
        for n in ("style edit applies without a page reload", "island edit re-mounts that island only", "markup edit reloads the page"):
            lib.skip(AREA, n)
        return []
    s = Site("build-dev-hmr", FILES, output="static", mode="dev")

    def gen_only():
        # `bloodstro dev` builds by itself; a prior `build` would hide the first dev build
        s.generate()
        s.build_ok = True
        return True
    s.build = gen_only
    su = Suite(s, AREA, SUSPECT)
    cache = {}

    def probe():
        if "r" not in cache:
            r = subprocess.run([PY, os.path.join(HERE, "areas", "_hmr_browser.py"), s.url, s.dir], capture_output=True,
                               text=True, timeout=400)
            cache["r"] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-600:]}
        return cache["r"]

    def css(site):
        r = probe()
        ok = r.get("css_secs") is not None and r.get("css_mark") == 1 and r.get("css_count") == "5" == r.get("count_before")
        return ok, r
    su.t("style edit applies without a page reload", "Vite HMR: CSS updates are applied without reloading; component state survives",
         "p.t turns blue, window mark and island count (5) kept", css)

    def island(site):
        r = probe()
        ok = (r.get("island_secs") is not None and r.get("island_mark") == 1 and r.get("island_count") == "3"
              and r.get("island_count_after_click") == "4")
        return ok, r
    su.t("island edit re-mounts that island only", "framework components hot-update in place (Astro dev); the page is not reloaded",
         "new island markup, count back to start 3 and interactive (4 after a click), window mark kept", island)

    def full(site):
        r = probe()
        return r.get("full_secs") is not None and r.get("full_mark") == "gone" and not r.get("errors"), r
    su.t("markup edit reloads the page", "a .astro template edit triggers a full page reload",
         "new heading, window mark gone, no page errors", full)
    return [su]
