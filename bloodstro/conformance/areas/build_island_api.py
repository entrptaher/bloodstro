"""Build/islands: the island client API (focus, clipboard write, document key listener) in the real demo. The demo's
CopyCode island copies a code block with `ctx.clipboard_node`, Search focuses its field on `/` with `ctx.on_key` and
`ctx.focus`. The probe is Chromium (islands/.venv); the scroll listener and `clipboard_write` are covered by
islands/test/browser/run.sh (`focus_clipboard_keys_and_scroll_ops`)."""
import json, os, shutil, subprocess
from lib import *
import lib

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
if not os.path.exists(PY):
    PY = lib.BROWSER_PY
DEV = os.environ.get("BS_DEMO_SRC") or lib.REPO_ROOT
DEMO = DEV + "/bloodstro-demo"
# The island probe uses rsync --delete. Never run it on the shared demo root
# containing the Astro framework twin and the Tailwind and Lightning CSS tools.
WS = os.path.join(os.path.expanduser(os.environ.get("BS_DEMO_WS") or "~/.cache/bs-platform"), "island-api")
AREA = "build_island_api"
SUSPECT = "islands/client/ctx.blood (focus, clipboard_node, on_key), islands/assets/bloodstro-islands.js, bloodstro-demo/src/islands/{CopyCode,Search}.island.blood"


import glob
_ESB = shutil.which("esbuild") or next(iter(glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/esbuild/bin/esbuild"))), "")
if _ESB:
    lib.ENV["ESBUILD"] = _ESB  # the demo has a TypeScript script page


class IslandApiSuite:
    def __init__(self):
        self.site = Site("build-island-api", {}, output="static")
        self.mode = "preview"
        self.site.dir = WS
        self.site.port = next_port()

    def run(self):
        s = self.site
        os.makedirs(WS, exist_ok=True)
        # the demo as committed at HEAD: unfinished demo edits need framework changes that may not be committed yet
        stage = WS + ".src"
        shutil.rmtree(stage, ignore_errors=True)
        os.makedirs(stage)
        archive = subprocess.run(["git", "-C", DEV, "archive", "HEAD", "bloodstro-demo"], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", stage, "--strip-components=1"], input=archive, check=True)
        subprocess.run(["rsync", "-a", "--delete", "--exclude", "dist", "--exclude", ".bloodstro", stage + "/", WS + "/"], check=True)
        shutil.rmtree(stage, ignore_errors=True)
        # demo HEAD vs rt HEAD: prerender_paths now fails with PrerenderError; keep the probe working until the demo handles it
        pp = os.path.join(WS, "src/lib/posts.blood")
        if os.path.exists(pp):
            t = open(pp).read()
            if "bloodstro.rt.PrerenderError" not in t:
                open(pp, "w").write(t.replace("fails { std.sys.IoError, bloodstro.content.ContentError, std.NotFound, std.Malformed, std.json.Bad } {\n    // the generated route table", "fails { std.sys.IoError, bloodstro.content.ContentError, std.NotFound, std.Malformed, std.json.Bad, bloodstro.rt.PrerenderError } {\n    // the generated route table"))
        s.generate = lambda: None
        ok_build = s.build()
        started = ok_build and s.start()
        try:
            out = {}
            if started:
                r = subprocess.run([PY, os.path.join(HERE, "_island_api_browser.py"), s.url], capture_output=True, text=True, timeout=180)
                out = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        finally:
            s.stop()

        def rec(name, astro, expected, ok, actual):
            record(AREA, name, astro, expected, ok, actual, "demo built in %s" % WS, SUSPECT)
        rec("CopyCode copies the code block and flips its label", "a client island can write to the clipboard (navigator.clipboard.writeText)",
            "the button reads Copy, then Copied, the clipboard holds `bloodstro new field-notes`, the label returns to Copy",
            out.get("label0") == "Copy" and out.get("clipboard") == "bloodstro new field-notes" and out.get("label_after") == "Copy" and not out.get("errors"),
            "built=%s started=%s %s %s" % (ok_build, started, json.dumps(out)[:400], tail(s.build_log, 400)))
        rec("Search takes focus on `/` and does not type it", "a keydown listener on the document with preventDefault, then element.focus()",
            "the search field is the active element and stays empty", out.get("focused") == "q" and out.get("typed") == "",
            json.dumps({k: out.get(k) for k in ("focused", "typed")}))
        rec("islands mount again after /about -> /blog -> Back", "Astro islands survive history navigation (client router restores the page)",
            "the Counter hydrates after Back, + increments the count by one, the theme button toggles the theme, no console errors",
            out.get("back_after") is not None and out.get("back_before") is not None and int(out["back_after"]) == int(out["back_before"]) + 1
            and out.get("theme_after") not in (None, out.get("theme_before")) and out.get("back_errors") == [],
            json.dumps({k: out.get(k) for k in ("back_before", "back_after", "theme_before", "theme_after", "back_errors")})[:600])


def suites():
    # browser-only area: final visual phase (BS_VISUAL=1, the browser test phase)
    if not lib.browser_ready():
        for n in ("CopyCode copies the code block and flips its label", "Search takes focus on `/` and does not type it",
                  "islands mount again after /about -> /blog -> Back"):
            lib.skip(AREA, n)
        return []
    return [IslandApiSuite()]
