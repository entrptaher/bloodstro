"""Build/islands: framework island props in Astro's tagged encoding and slots, like Astro 7.5.3 with @astrojs/react.
Astro serializes props as [type, value] (Date, Map, Set, BigInt, URL, ...; @astrojs/runtime serialize.js) and the
astro-island element revives them; children become slots (<astro-slot> in the server HTML, <template
data-astro-template> for slots that are not rendered, e.g. client:only). Here `tagged:props={bloodstro.islands.tagged_props(..)}`
(islands/src/props.blood) writes the same props text, the build renders slots into the component, and the island loader
revives the props and passes the slots to the bundle. Oracle: an Astro twin of the same page (react, the same component).
No browser: the loader is driven in node (islands/test/node/framework_props.mjs)."""
import glob
from lib import *
import lib

AREA = "build_island_props"
SUSPECT = ("islands/assets/bloodstro-islands.js (framework branch), islands/src/props.blood; codegen side "
           "islands/patches/platform-fw-slots-props.py (compiler-agent), build side platform-fw-slots-build.py (build-agent)")
DEPS = os.path.expanduser("~/.cache/bs-build/fw-deps/node_modules")      # react, react-dom (build-agent's cache)
ASTRO_NM = os.path.expanduser("~/.cache/bs-build/astro-fw/node_modules")  # astro 7.5.3 + @astrojs/react
ISLANDS = os.path.join(os.environ.get("BLOODSTRO_HOME", "/home/ubuntu/dev/bloodstro"), "islands")
ESB = os.environ.get("ESBUILD") or shutil.which("esbuild") or next(iter(glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/esbuild/bin/esbuild"))), "")

CARD = """export default function Card({ when, tags, seen, big, home, children, footer }: any) {
  return <div id="card"><span id="w">{when instanceof Date ? when.toISOString() : "no"}</span><span id="m">{tags instanceof Map ? String(tags.get("a")) : "no"}</span><span id="s">{seen instanceof Set ? seen.size : "no"}</span><span id="b">{typeof big == "bigint" ? String(big + 1n) : "no"}</span><span id="u">{home instanceof URL ? home.pathname : "no"}</span>{children}{footer}</div>;
}
"""
I = "bloodstro.islands."
OURS_PAGE = ("---\nimport Card from \"../components/react/Card.tsx\"\n---\n<html><head><title>s</title></head><body>"
             "<Card client:load tagged:props={" + I + "tagged_props([(\"when\", " + I + "tag_date(\"2026-12-24T10:00:00.000Z\")), "
             "(\"tags\", " + I + "tag_map([(" + I + "tag_str(\"a\"), " + I + "tag_int(1))])), (\"seen\", " + I + "tag_set([" + I + "tag_int(1), " + I + "tag_int(2)])), "
             "(\"big\", " + I + "tag_bigint(\"12345678901234567890\") ?? " + I + "tag_null()), (\"home\", " + I + "tag_url(\"https://example.com/a/b\"))])}>"
             "<p>kid</p><i slot=\"footer\">f</i></Card><Card client:only=\"react\"><b>only</b><em slot=\"footer\">x</em></Card></body></html>\n")
ASTRO_PAGE = ("---\nimport Card from \"../components/react/Card.tsx\";\n---\n<html><head><title>s</title></head><body>"
              "<Card client:load when={new Date(\"2026-12-24T10:00:00.000Z\")} tags={new Map([[\"a\", 1]])} seen={new Set([1, 2])} big={12345678901234567890n} home={new URL(\"https://example.com/a/b\")}>"
              "<p>kid</p><i slot=\"footer\">f</i></Card><Card client:only=\"react\"><b>only</b><em slot=\"footer\">x</em></Card></body></html>\n")
CFG = "namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n        output: .Static\n    }\n}\n"


def write(d, files):
    shutil.rmtree(d, ignore_errors=True)
    for rel, text in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(text)


def islands_of(html, tag):
    """[(props attribute, inner HTML)] of each island element, Astro's `<!--astro:end-->` marker dropped."""
    out = []
    for m in re.finditer(r"<%s\b([^>]*)>(.*?)</%s>" % (tag, tag), html, re.S):
        p = re.search(r'\sprops="([^"]*)"', m.group(1))
        out.append((p.group(1) if p else None, m.group(2).replace("<!--astro:end-->", ""), m.group(1)))
    return out


class PropsSuite:
    def __init__(self):
        self.site = Site("build-island-props", {}, output="static")
        self.mode = "preview"

    def rec(self, name, astro, expected, fn):
        try:
            ok, actual = fn()
        except Exception as e:  # noqa
            ok, actual = False, "exception: %r" % (e,)
        record(AREA, name, astro, expected, ok, actual, "fixture %s" % os.path.join(TMP, "bip-*"), SUSPECT)

    def run(self):
        names = []

        def t(name, astro, expected, fn):
            names.append(name)
            self.rec(name, astro, expected, fn)

        have = os.path.isdir(os.path.join(DEPS, "react-dom")) and os.path.isdir(os.path.join(ASTRO_NM, "@astrojs", "react")) and ESB
        if not have:
            print("SKIP [%s] framework island props and slots vs Astro: needs %s, %s and esbuild" % (AREA, DEPS, ASTRO_NM), flush=True)
        else:
            def server_html():
                ad = os.path.join(TMP, "bip-astro")
                write(ad, {"package.json": '{"name":"t","type":"module"}', "src/components/react/Card.tsx": CARD, "src/pages/index.astro": ASTRO_PAGE,
                           "astro.config.mjs": 'import { defineConfig } from "astro/config";\nimport react from "@astrojs/react";\nexport default defineConfig({ devToolbar: { enabled: false }, integrations: [react()] });\n'})
                link_node_modules(ASTRO_NM, os.path.join(ad, "node_modules"))
                ar = subprocess.run(["node_modules/.bin/astro", "build"], cwd=ad, env=ENV, capture_output=True, text=True, timeout=600)
                bd = os.path.join(TMP, "bip-ours")
                write(bd, {"bloodstro.config.blood": CFG, "src/components/react/Card.tsx": CARD, "src/pages/index.bstro": OURS_PAGE})
                link_node_modules(DEPS, os.path.join(bd, "node_modules"))
                br = subprocess.run([BIN, "build"], cwd=bd, env=dict(ENV, ESBUILD=ESB), capture_output=True, text=True, timeout=900)
                a = islands_of(open(os.path.join(ad, "dist/index.html")).read(), "astro-island") if ar.returncode == 0 else []
                b = islands_of(open(os.path.join(bd, "dist/index.html")).read(), "bloodstro-island") if br.returncode == 0 else []
                tagged = len(b) == 2 and re.search(r"\stagged[\s>=]", b[0][2] + " ") is not None
                ok = len(a) == 2 and len(b) == 2 and [x[:2] for x in a] == [x[:2] for x in b] and tagged
                if ok:
                    shutil.rmtree(ad, ignore_errors=True); shutil.rmtree(bd, ignore_errors=True)
                return ok, "astro rc=%d ours rc=%d tagged=%s\nastro=%r\nours=%r %s" % (ar.returncode, br.returncode, tagged, [x[:2] for x in a], [x[:2] for x in b], tail(br.stderr, 300))
            t("framework island: tagged props and slots in the server HTML equal Astro's", "@astrojs/runtime serializeProps ([3, iso] Date, [4, ..] Map, [5, ..] Set, [6, digits] BigInt, [7, url] URL); slots render as <astro-slot>; client:only keeps <template data-astro-template>",
              "the same props attribute text and the same island content for client:load (server HTML with the revived values and slots) and client:only (templates)", server_html)

        serialize = os.path.join(ASTRO_NM, "@astrojs/runtime/dist/internal/server/serialize.js")

        def loader():
            r = []
            for f in ("bloodstro-islands.min.js", "bloodstro-islands.full.js"):
                args = ["node", os.path.join(ISLANDS, "test/node/framework_props.mjs"), os.path.join(ISLANDS, "assets", f)]
                if os.path.exists(serialize):
                    args.append(serialize)
                p = subprocess.run(args, capture_output=True, text=True, timeout=60)
                r.append((f, p.returncode, (p.stdout + p.stderr).strip()[-300:]))
            return all(x[1] == 0 for x in r), repr(r)
        t("island loader revives tagged props and passes slots to the framework bundle", "astro-island: reviveObject(JSON.parse(props)); slots from <template data-astro-template> (removed) and <astro-slot name>, not from nested islands",
          "Date, Map, Set, BigInt, URL, RegExp, Uint8Array, -Infinity and nested values come back typed; slots {default, footer, aside}; untagged props stay plain JSON (lean and full loader, node)", loader)

        lib._cleanup(self.site, AREA, names)


def suites():
    return [PropsSuite()]
