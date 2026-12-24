"""Build/config: how the CLI reads `bloodstro.config.blood` (Astro 7.5.3 config reference,
docs.astro.build/en/reference/configuration-reference/). Each check builds a real project with the real CLI."""
from lib import *
import lib

SUSPECT = "cli/src/project.blood (cfg_fields, parse_cfg)"
AREA = "build_config"

PAGE = "---\nlet n: u64 = 2\n---\n<html><head><title>T</title></head><body><p id=\"v\">HOME {n}</p></body></html>\n<style>p { color: tomato }</style>\n"


def cfg(body, extra_top=""):
    return ("namespace site.config\n\n%spub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n%s\n    }\n}\n"
            % (extra_top, body))


def build(name, files, args=()):
    """Builds a fresh project `name` under TMP; returns (dir, CompletedProcess)."""
    d = os.path.join(TMP, name)
    shutil.rmtree(d, ignore_errors=True)
    for rel, text in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb" if isinstance(text, bytes) else "w") as f:
            f.write(text)
    r = None
    for attempt in range(6):
        if attempt:
            time.sleep(4)
        r = subprocess.run([BIN, "build", *args], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
        if r.returncode == 0 or "superseded" not in (r.stdout + r.stderr):
            break
    return d, r


def read(d, rel):
    p = os.path.join(d, rel)
    return open(p, errors="replace").read() if os.path.exists(p) else ""


class ConfigSuite:
    def __init__(self):
        self.site = Site("build-config", {}, output="static")
        self.mode = "preview"

    def rec(self, name, astro, expected, fn):
        try:
            ok, actual = fn()
        except Exception as e:  # noqa
            ok, actual = False, "exception: %r" % (e,)
        record(AREA, name, astro, expected, ok, actual, "fixture %s" % os.path.join(TMP, "bc-*"), SUSPECT)

    def run(self):
        names = []

        def t(name, astro, expected, fn):
            names.append(name)
            self.rec(name, astro, expected, fn)

        # braces, commas and comments inside values must not change what the CLI reads
        def tricky():
            body = ('        // output: .Server\n'
                    '        // build_format: .File\n'
                    '        site: "https://x.test/{a},b} // output: .Server"\n'
                    '        output: .Static\n'
                    '        inline_limit: 1_000_000 // not a string\n'
                    '        redirects: [bloodstro.rt.Redirect { from: "/old", to: "/new" }]')
            d, r = build("bc-tricky", {"bloodstro.config.blood": cfg(body), "src/pages/index.bstro": PAGE})
            idx = read(d, "dist/index.html")
            ok = (r.returncode == 0 and "HOME 2" in idx and not os.path.exists(os.path.join(d, "dist/server"))
                  and os.path.exists(os.path.join(d, "dist/index.html"))
                  and not os.path.exists(os.path.join(d, "dist/index.html.html")) and "<style" in idx)
            if ok:
                shutil.rmtree(d, ignore_errors=True)
            return ok, "rc=%d server_dir=%s inline_style=%s %s" % (
                r.returncode, os.path.exists(os.path.join(d, "dist/server")), "<style" in idx, tail(r.stderr, 300))
        t("config values with braces, commas and comments are read literally",
          "astro.config is evaluated as code, so a comment or a string never changes the options",
          "static build (output: .Static despite `output: .Server` in a comment and in a string), `inline_limit: 1_000_000` inlines the stylesheet, build_format stays directory",
          tricky)

        lib._cleanup(self.site, AREA, names)


def suites():
    return [ConfigSuite()]
