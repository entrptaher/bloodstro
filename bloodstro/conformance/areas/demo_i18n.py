"""Demo: i18n section (`/hello`, `/fr/hello`, rt 158cb28). Default locale `en` without prefix, `fr` under `/fr`, switcher links
from `ctx.locale_url` / `getRelativeLocaleUrl`. Static pages are compared with the static twin; routing (fallback fr -> en,
default-locale prefix, unknown pages) is compared between server builds of the demo and the twin (fallback is configured only
in the Astro server build, see astro.config.mjs)."""
import re
from lib import *
import _demo
from demo_cookies import SsrDemo, SsrTwin

DOC = "docs.astro.build/en/guides/internationalization/"
ROUTING_PATHS = ["/fr/about", "/fr/hello", "/hello", "/fr/nope", "/fr"]
# prerendered pages in server output: FRAMEWORK_BUGS #16 (query dropped on the fallback redirect, no Location on the default-prefix 404)
DETAIL_PATHS = ["/fr/about?x=1", "/en/hello"]


def switcher(h):
    m = re.search(r'<nav[^>]*aria-label="Language"[^>]*>(.*?)</nav>', h, re.S)
    if not m:
        return None
    return [tuple(sorted(re.findall(r'(\w[\w-]*)="([^"]*)"', a))) for a in re.findall(r"<a ([^>]*)>", m.group(1))]


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_i18n", "bloodstro-demo/src/pages/{hello,fr/hello}.bstro, components/LangSwitch.bstro, rt/src/x_i18n.blood")
    for path in ["/hello", "/fr/hello"]:
        def same(site, path=path):
            r = site.get(path)
            if not tw.build():
                return False, "Astro twin did not build: " + tail(tw.log)
            theirs = tw.page(path)
            if theirs is None:
                return False, "twin has no " + path
            a, b = _demo.main_text(r.text), _demo.main_text(theirs)
            sa, sb = switcher(r.text), switcher(theirs)
            return a == b and sa == sb and sa and _demo.head_fields(r.text) == _demo.head_fields(theirs), "switch ours=%r astro=%r | ours=%r | astro=%r" % (sa, sb, a[:200], b[:200])
        su.t(path + ": text, current locale, locale URLs and switcher links equal", DOC + "#getrelativelocaleurl", "equal", same)

    ss = SsrDemo()
    stw = SsrTwin()
    sv = Suite(ss, "demo_i18n", "rt/src/gate.blood i18n routing (fallback, default-locale prefix)")

    def routing(site, paths=ROUTING_PATHS):
        if not stw.start():
            return False, "Astro server twin did not start: " + tail(stw.t.log)
        rows = []
        for p in paths:
            a, b = site.req(p), stw.get(p)
            fa = (a.status, a.h("location"))
            fb = (b.status, b.h("location"))
            rows.append((p, fa, fb))
        bad = [r for r in rows if r[1] != r[2]]
        first = dict((r[0], r[1]) for r in rows).get(paths[0])
        return not bad and (paths is not ROUTING_PATHS or first == (302, "/about")), "differences %r | all %r" % (bad, rows)
    sv.t("server routing: fallback fr -> en, default-locale prefix, unknown pages: same status and Location", DOC + "#fallback",
         "/fr/about -> 302 /about on both; every listed path equal", routing)
    sv.t("server routing details: query kept on the fallback redirect, Location on the default-prefix 404", DOC + "#fallback",
         "/fr/about?x=1 -> /about?x=1; /en/hello -> 404 with Location /hello (Astro 7.5.3)", lambda site: routing(site, DETAIL_PATHS),
         suspect="FRAMEWORK_BUGS #16, rt/src/gate.blood (prerendered pages in server output)")

    orig = sv.run
    def run():
        try:
            orig()
        finally:
            stw.stop()
    sv.run = run
    return [su, sv]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
