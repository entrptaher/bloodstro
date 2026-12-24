"""Demo: `/gallery` (`<Picture>` with webp sources, png fallback, widths 480/960) and `/gallery/notes` (a Markdown page whose
relative images are optimized, content d4de82d). Compared with the Astro twin (astro:assets `<Picture>`, sharp; markdown images):
per picture the source types, srcset width descriptors, fallback format, alt, width/height, loading and decoding are equal,
and every referenced file is served with the format and pixel size its descriptor claims. The thumbnail comes from `get_image()` (Astro `getImage`)."""
import io, re
from lib import *
import _demo

DOC = "docs.astro.build/en/reference/modules/astro-assets/#picture-"


def pictures(h):
    out = []
    for p in re.findall(r"<picture>(.*?)</picture>", h, re.S):
        srcs = [dict(re.findall(r'([\w-]+)="([^"]*)"', s)) for s in re.findall(r"<source\b([^>]*)>", p)]
        img = dict(re.findall(r'([\w-]+)="([^"]*)"', re.search(r"<img\b([^>]*)>", p).group(1)))
        out.append((srcs, img))
    return out


def facts(pics):
    f = []
    for srcs, img in pics:
        f.append(dict(sources=[(s.get("type"), [d.split()[1] for d in s.get("srcset", "").split(", ")]) for s in srcs],
                      fallback=img.get("src", "").rsplit(".", 1)[-1], img_ws=[d.split()[1] for d in img.get("srcset", "").split(", ") if d],
                      **{k: img.get(k) for k in ("alt", "width", "height", "loading", "decoding")}))
    return f


def md_imgs(h):
    return [{k: v for k, v in re.findall(r'([\w-]+)="([^"]*)"', t) if k != "src"} | {"ext": re.search(r'src="[^"]*\.(\w+)"', t).group(1)}
            for t in re.findall(r"<img\b[^>]*>", re.search(r"<main[^>]*>(.*)</main>", h, re.S).group(1))]


def suites():
    s = _demo.DemoSite()
    tw = _demo.AstroTwin()
    su = Suite(s, "demo_gallery", "bloodstro-demo/src/pages/gallery, extras/src/img.blood (<Picture>), extras/src/imgmd.blood")

    def twin(path):
        if not tw.build():
            return None
        return tw.page(path)

    def pic(site):
        a, b = site.get("/gallery").text, twin("/gallery")
        if b is None:
            return False, "Astro twin did not build/has no /gallery: " + tail(tw.log)
        fa, fb = facts(pictures(a)), facts(pictures(b))
        return len(fa) == 3 and fa == fb, "ours=%r | astro=%r" % (fa[:1], fb[:1])
    su.t("<Picture>: same sources, widths, fallback format, alt, size and loading attributes", DOC, "3 pictures, equal facts", pic)

    def files(site):
        from PIL import Image
        bad = []
        n = 0
        for srcs, img in pictures(site.get("/gallery").text):
            for s_ in srcs + [img]:
                for d in s_.get("srcset", "").split(", "):
                    url, w = d.split()
                    r = site.get(url)
                    n += 1
                    try:
                        im = Image.open(io.BytesIO(r.body))
                        want = s_.get("type", "image/png").split("/")[1]
                        if r.status != 200 or im.format.lower() != want or "%dw" % im.width != w:
                            bad.append((url, r.status, im.format, im.size, w))
                    except Exception as e:  # noqa
                        bad.append((url, r.status, repr(e)))
        return n == 12 and not bad, "%d files, bad=%r" % (n, bad[:3])
    su.t("every srcset file is served in its format at its declared width", DOC, "12 files ok", files)

    def sizes(site):
        a, b = site.get("/gallery").text, twin("/gallery") or ""
        sa, sb = "sizes=" in re.search(r"<picture>.*?</picture>", a, re.S).group(0), "sizes=" in (re.search(r"<picture>.*?</picture>", b, re.S) or re.search("", "")).group(0)
        return sa == sb, "sizes attribute: ours=%s astro=%s" % (sa, sb)
    su.t("no sizes attribute without an image layout", "Astro 7.5.3 writes sizes only for layout=constrained/full-width (getSizesAttribute)", "same as Astro",
         sizes, suspect="FRAMEWORK_BUGS #17, extras/src/img.blood")

    def md(site):
        a, b = site.get("/gallery/notes").text, twin("/gallery/notes")
        if b is None:
            return False, "twin has no /gallery/notes"
        ia, ib = md_imgs(a), md_imgs(b)
        ta, tb = _demo.main_text(a), _demo.main_text(b)
        return len(ia) == 2 and ia == ib and ta == tb, "imgs ours=%r astro=%r | text equal %s" % (ia, ib, ta == tb)
    su.t("Markdown images: same attributes (alt, title, width, height, lazy, async, webp) and text", "docs.astro.build/en/guides/images/#images-in-markdown-files",
         "equal", md)
    def thumb(site):
        def tag(h):
            m = re.search(r'<p class="thumb"[^>]*>(<img\b[^>]*>)', h)
            return dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(1))) if m else {}
        a, b = tag(site.get("/gallery").text), tag(twin("/gallery") or "")
        if not a.get("src") or not b.get("src"):
            return False, "ours=%r astro=%r" % (a, b)
        f = site.get(a["src"])
        from PIL import Image
        im = Image.open(io.BytesIO(f.body)) if f.status == 200 else None
        keys = ("width", "height", "alt", "loading", "decoding")
        ok = all(a.get(k) == b.get(k) for k in keys) and a["src"].endswith(".webp") and b["src"].endswith(".webp") and im is not None \
            and im.format == "WEBP" and (im.width, im.height) == (int(a["width"]), int(a["height"]))
        return ok, "ours=%r astro=%r file=%s" % ({k: a.get(k) for k in keys + ("src",)}, {k: b.get(k) for k in keys}, im and (im.format, im.size))
    su.t("get_image(): same width/height for a 320 px WebP, the file has that size", "docs.astro.build/en/reference/modules/astro-assets/#getimage",
         "320x213 webp on both", thumb)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
