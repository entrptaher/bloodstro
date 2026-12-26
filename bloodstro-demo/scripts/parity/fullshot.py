#!/usr/bin/env python3
"""Full-page screenshots of a Bloodstro page and its Astro twin at 1280 px and 390 px wide, and their pixel difference.
usage: fullshot.py BS_BASE ASTRO_BASE name=path[,astro_path] ...   (run with bloodstro/islands/.venv/bin/python: Playwright;
the pixel step re-runs this file with the system python3, which has Pillow)
Writes _work/shots/demo-<name>-{bs,astro}-{full,390}.webp and $BS_DEMO_WS/results/shot-<name>-{full,390}.json
({ae, total}). Differing pixels: per-channel difference above 13 of 255 (5%); where the pages have different heights the
extra rows of the taller page all count as differing. prefers-reduced-motion is set so animations do not decide the result."""
import fcntl, io, json, os, subprocess, sys

import os
SHOTS = os.environ.get("SHOTS_DIR") or os.path.expanduser("~/.cache/bloodstro-design/shots")
os.makedirs(SHOTS, exist_ok=True)
RES = os.path.join(os.path.expanduser(os.environ.get("BS_DEMO_WS", "~/.cache/bs-demo")), "results")


def diff(a, b):
    from PIL import Image, ImageChops
    w, h = max(a.width, b.width), max(a.height, b.height)
    pa, pb = Image.new("RGB", (w, h), (255, 0, 255)), Image.new("RGB", (w, h), (0, 255, 0))
    pa.paste(a, (0, 0))
    pb.paste(b, (0, 0))
    d = ImageChops.difference(pa, pb).convert("L").point(lambda v: 255 if v > 13 else 0)
    return sum(d.histogram()[255:]), w * h


def compare_files(name, label):
    """System python (Pillow): diff two PNGs, write the webp copies and the result JSON."""
    from PIL import Image
    tmp = os.path.join(RES, "..", "shots-tmp")
    imgs = [Image.open(os.path.join(tmp, "%s-%s-%s.png" % (name, side, label))).convert("RGB") for side in ("bs", "astro")]
    for side, im in zip(("bs", "astro"), imgs):
        im.save(os.path.join(SHOTS, "demo-%s-%s-%s.webp" % (name, side, label)), quality=80)
    ae, total = diff(*imgs)
    json.dump(dict(ae=ae, total=total, sizes=[imgs[0].size, imgs[1].size]), open(os.path.join(RES, "shot-%s-%s.json" % (name, label)), "w"))
    print("%-20s %-4s AE=%d of %d (%.2f%%) sizes %s %s" % (name, label, ae, total, 100.0 * ae / total, imgs[0].size, imgs[1].size))


def main():
    if os.environ.get("BS_VISUAL") != "1" and sys.argv[1] != "--compare":
        print("fullshot.py: skipped (browser phase; set BS_VISUAL=1)")
        return
    if sys.argv[1] == "--compare":
        for spec in sys.argv[2:]:
            compare_files(*spec.split(":"))
        return
    from playwright.sync_api import sync_playwright
    bs, astro = sys.argv[1], sys.argv[2]
    tmp = os.path.join(RES, "..", "shots-tmp")
    os.makedirs(tmp, exist_ok=True)
    todo = []
    os.makedirs(RES, exist_ok=True)
    lock = open("/tmp/bloodstro-shot.lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX)   # one chrome at a time, machine-wide
    with sync_playwright() as p:
        # one Chromium for the whole run; reduced motion so the drips' timing never shows up as a diff
        b = p.chromium.launch(args=["--no-sandbox", "--force-prefers-reduced-motion"])
        for spec in sys.argv[3:]:
            name, paths = spec.split("=", 1)
            pb, _, pa = paths.partition(",")
            pa = pa or pb
            for label, width in (("full", 1280), ("390", 390)):
                for side, url in (("bs", bs + pb), ("astro", astro + pa)):
                    ctx = b.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce", device_scale_factor=1)
                    ctx.add_init_script("document.documentElement.dataset.shot = ''")   # still-frame mode
                    pg = ctx.new_page()
                    pg.goto(url, wait_until="networkidle")
                    # scroll through the page so client:visible islands start, then wait until every island has hydrated
                    # (bloodstro-island[hydrated]; Astro's astro-island drops `ssr`), so hydration timing is not a diff
                    pg.evaluate("async () => { for (let y = 0; y < document.body.scrollHeight; y += 600) { scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); } scrollTo(0, 0); }")
                    try:
                        pg.wait_for_function("""() => [...document.querySelectorAll('bloodstro-island:not([client=only])')].every(e => e.hasAttribute('hydrated'))
                                                && [...document.querySelectorAll('astro-island')].every(e => !e.hasAttribute('ssr'))""", timeout=8000)
                    except Exception as e:  # noqa: a page whose island never starts is shot as it is
                        print("%s %s %s: islands not all hydrated (%s)" % (name, side, label, str(e).splitlines()[0][:80]))
                    pg.wait_for_timeout(400)
                    pg.screenshot(path=os.path.join(tmp, "%s-%s-%s.png" % (name, side, label)), full_page=True)
                    ctx.close()
                todo.append("%s:%s" % (name, label))
        b.close()
    lock.close()
    subprocess.run(["python3", os.path.abspath(__file__), "--compare"] + todo, check=True)


if __name__ == "__main__":
    main()
