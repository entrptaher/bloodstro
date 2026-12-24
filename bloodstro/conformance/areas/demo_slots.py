"""Demo: `/slots`, a component that renders its default slot as a function once per item (`slots.render("default", [item, n])`)
and a named slot as a string (compiler d4fc072). Compared with the static Astro twin (`Astro.slots.render`)."""
import re
from lib import *
import _demo

DOC = "docs.astro.build/en/reference/astro-syntax/#function-slots + docs.astro.build/en/reference/api-reference/#astroslotsrender"


def ledger(h):
    m = re.search(r'<ol class="ledger"[^>]*>.*?</aside>', h, re.S)
    return canon(re.sub(r' data-(astro|bs)-cid-[a-z0-9]+(="")?', "", m.group(0))) if m else None


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_slots", "bloodstro-demo/src/components/Ledger.bstro, cli/src/codegen.blood slots.render")

    def same(site):
        a = site.get("/slots").text
        b = tw.page("/slots") if tw.build() else None
        if b is None:
            return False, "twin did not build / no /slots: " + tail(tw.log)
        la, lb = ledger(a), ledger(b)
        return la is not None and la == lb and la.count("<li>") == 4, "ours=%r | astro=%r" % ((la or "")[:300], (lb or "")[:300])
    su.t("function slot rendered once per item with its arguments, named slot as a string: equal markup", DOC, "4 rows + note, equal", same)

    def text(site):
        a = site.get("/slots").text
        b = tw.page("/slots") or ""
        return _demo.main_text(a) == _demo.main_text(b) and _demo.head_fields(a) == _demo.head_fields(b), _demo.main_text(a)[:200]
    su.t("page text and head fields equal", "Astro twin page", "equal", text)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
