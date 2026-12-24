"""Demo: `/fonts`, a local font through the Fonts API (content 99aba57, local provider): @font-face rules, the css variable stack,
the preload link and any metric-adjusted fallback face, compared with the twin's `fonts` config + `<Font cssVariable preload />`
(hashes masked as in content_fonts.py). Neither build writes a fallback face for this family (one @font-face each). The served font file must be the declared one."""
import re
from lib import *
import _demo
from content_fonts import mask

DOC = "docs.astro.build/en/guides/fonts/"


def font_bits(h):
    m = re.search(r"<head>(.*)</head>", h, re.S)
    head = m.group(1) if m else ""
    return (sorted(mask(x) for x in re.findall(r"@font-face\{[^}]*\}", head)), [mask(x) for x in re.findall(r":root\{[^}]*--font-quote[^}]*\}", head)],
            [mask(x) for x in re.findall(r'<link rel="preload" href="/_(?:bs|astro)/fonts/[^>]*>', head)])


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_fonts", "bloodstro-demo/src/pages/fonts.bstro, extras/src/fonts.blood")

    def same(site):
        a = site.get("/fonts").text
        b = tw.page("/fonts") if tw.build() else None
        if b is None:
            return False, "twin did not build / no /fonts: " + tail(tw.log)
        fa, fb = font_bits(a), font_bits(b)
        return fa == fb and len(fa[0]) >= 1 and len(fa[2]) == 1, "ours=%r | astro=%r" % (fa, fb)
    su.t("@font-face, --font-quote stack and preload link equal Astro's (hashes masked)", DOC, "equal", same)

    def served(site):
        h = site.get("/fonts").text
        m = re.search(r'<link rel="preload" href="(/_bs/fonts/[^"]+)"', h)
        if not m:
            return False, "no preload link"
        r = site.get(m.group(1))
        want = open(_demo.DEV + "/bloodstro-demo/src/assets/fonts/FieldSerifItalic.ttf", "rb").read()
        return r.status == 200 and r.body == want, "status %d, %d bytes (want %d)" % (r.status, len(r.body), len(want))
    su.t("the preloaded file is the declared font", DOC, "same bytes", served)

    def text(site):
        a = site.get("/fonts").text
        b = tw.page("/fonts") or ""
        return _demo.main_text(a) == _demo.main_text(b) and _demo.head_fields(a) == _demo.head_fields(b), _demo.main_text(a)[:200]
    su.t("page text and head fields equal", "Astro twin page", "equal", text)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
