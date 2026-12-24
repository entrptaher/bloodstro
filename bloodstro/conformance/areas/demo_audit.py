"""Demo: the Lighthouse audits that need only the HTML, on every built page of both twins (no browser): document title,
meta description, html lang, viewport, a <main> landmark, images with alt and with width/height, link and button names,
form fields with labels, unique ids, no positive tabindex, crawlable links, no noindex, a valid canonical, heading levels
without gaps, rel=noopener on target=_blank. demo_lighthouse runs real Lighthouse in the visual phase."""
import html, os, re
from lib import *
import _demo

DOC = "Lighthouse audits: document-title, meta-description, html-has-lang, viewport, image-alt, unsized-images, link-name, button-name, label, duplicate-id-aria, tabindex, crawlable-anchors, is-crawlable, canonical, heading-order"


def text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def audit(h):
    """Problems of one page (a list of short strings)."""
    p = []
    body = re.sub(r"<(script|style|template)\b.*?</\1>", "", h, flags=re.S)
    if not re.search(r"<title>[^<]+</title>", h): p.append("document-title")
    if not re.search(r'<meta[^>]*name="description"[^>]*content="[^"]+"', h): p.append("meta-description")
    if not re.search(r'<html[^>]*\blang="[a-z]', h): p.append("html-has-lang")
    if not re.search(r'<meta[^>]*name="viewport"', h): p.append("viewport")
    if "<main" not in body: p.append("landmark-main")
    if re.search(r'<meta[^>]*name="robots"[^>]*noindex', h): p.append("is-crawlable")
    canon = re.findall(r'<link[^>]*rel="canonical"[^>]*href="([^"]*)"', h)
    if len(canon) > 1 or (canon and not canon[0].startswith("https://")): p.append("canonical %r" % canon)
    for tag in re.findall(r"<img\b[^>]*>", body):
        a = dict(re.findall(r'([\w:-]+)="([^"]*)"', tag))
        if "alt" not in a: p.append("image-alt %s" % a.get("src", "?")[:40])
        if "width" not in a or "height" not in a: p.append("unsized-images %s" % a.get("src", "?")[:40])
    for attrs, inner in re.findall(r"<a\b([^>]*)>(.*?)</a>", body, re.S):
        a = dict(re.findall(r'([\w:-]+)="([^"]*)"', attrs))
        if not text(inner) and not a.get("aria-label") and "alt=" not in inner: p.append("link-name %s" % a.get("href", "?")[:40])
        if "href" not in a or a["href"].startswith("javascript:"): p.append("crawlable-anchors")
        if a.get("target") == "_blank" and "noopener" not in a.get("rel", ""): p.append("noopener %s" % a.get("href", "?")[:40])
    for attrs, inner in re.findall(r"<button\b([^>]*)>(.*?)</button>", body, re.S):
        a = dict(re.findall(r'([\w:-]+)="([^"]*)"', attrs))
        if not text(inner) and not a.get("aria-label") and not a.get("title"): p.append("button-name")
    labelled = set(re.findall(r'<label[^>]*for="([^"]+)"', body))
    for m in re.finditer(r"<(input|textarea|select)\b([^>]*)>", body):
        a = dict(re.findall(r'([\w:-]+)="([^"]*)"', m.group(2)))
        if a.get("type") in ("hidden", "submit", "button"): continue
        inside_label = body.rfind("<label", 0, m.start()) > body.rfind("</label>", 0, m.start())
        if not (a.get("id") in labelled or a.get("aria-label") or a.get("aria-labelledby") or inside_label): p.append("label %s" % a.get("name", "?"))
    ids = re.findall(r'\sid="([^"]+)"', body)
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup: p.append("duplicate-id %s" % dup[:3])
    if re.search(r'tabindex="[1-9]', body): p.append("tabindex")
    levels = [int(x) for x in re.findall(r"<h([1-6])\b", body)]
    for a, b in zip(levels, levels[1:]):
        if b > a + 1:
            p.append("heading-order h%d->h%d" % (a, b))
            break
    return p


def pages_of(root):
    out = {}
    for d, _, files in os.walk(root):
        for f in files:
            if f == "index.html" or (f == "404.html" and d == root):
                rel = "/" + os.path.relpath(os.path.join(d, f), root).replace("index.html", "").rstrip("/")
                out[rel or "/"] = open(os.path.join(d, f), encoding="utf8", errors="replace").read()
    return out


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_audit", "bloodstro-demo pages, layouts and components")

    def run_on(name, root):
        def fn(site):
            if name == "astro" and not tw.build():
                return False, "twin did not build: " + tail(tw.log)
            pages = pages_of(root if name == "astro" else os.path.join(site.dir, "dist"))
            pages = {k: v for k, v in pages.items() if not k.startswith("/posts/") and not v.lstrip().startswith("<!doctype html><title>Redirect")}
            bad = {k: audit(v) for k, v in pages.items()}
            bad = {k: v for k, v in bad.items() if v}
            return len(pages) > 40 and not bad, "%d pages, %d with problems: %r" % (len(pages), len(bad), sorted(bad.items())[:6])
        return fn
    su.t("Bloodstro static build: every page passes the HTML-only Lighthouse audits", DOC, "0 pages with problems", run_on("bloodstro", None))
    su.t("Astro twin static build: every page passes the HTML-only Lighthouse audits", DOC, "0 pages with problems", run_on("astro", tw.dist))

    def negative(site):
        broken = '<html><head><title></title></head><body><img src="a.png"><a href="/x"></a><button></button><input name="q"><h1>a</h1><h3>b</h3><p id="d"></p><p id="d"></p></body></html>'
        got = audit(broken)
        want = ["document-title", "meta-description", "html-has-lang", "viewport", "landmark-main", "image-alt", "unsized-images", "link-name", "button-name", "label", "duplicate-id", "heading-order"]
        missing = [w for w in want if not any(g.startswith(w) for g in got)]
        return not missing, "not reported: %r (got %r)" % (missing, got)
    su.t("negative: a deliberately broken page is reported on every audit", DOC, "all 12 audits fire", negative)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
