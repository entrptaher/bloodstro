"""Compiler: failures pages propagate with `?`. A failing `get_image()` (`bloodstro.extras.img.Error`) fails the build
like Astro's `getImage`, and a working one is usable with `?` (no try/catch needed). FRAMEWORK_BUGS #21."""
import struct, zlib
from lib import *

AREA = "compiler_failures"
SUSPECT = "cli/src/gen.blood extend_fails"


def png(w, h):
    raw = b"".join(b"\x00" + b"\xc0\x10\x20" * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def page(src):
    return ('---\nlet op = bloodstro.extras.img.Optimizer { out_dir: "${ctx.out_dir}/_bs/img", url_prefix: "${ctx.base}/_bs/img/", cache_dir: ".bloodstro/cache/img" }\n'
            'let bytes = std.sys.Fs.read("%s")?\n'
            'let r = op.get_image(bytes.view_of(), "pic", bloodstro.extras.img.Options { width: .Some(8), format: .Webp })?\n'
            '---\n<p>{r.src}|{r.width}</p>\n') % src


class ImgFailure:
    def __init__(self, good):
        self.good = good
        name = "cfail-ok" if good else "cfail-bad"
        self.site = Site(name, {"src/pages/index.bstro": page("src/assets/p.png")}, output="static")

    def run(self):
        s = self.site
        s.generate()
        os.makedirs(os.path.join(s.dir, "src/assets"), exist_ok=True)
        open(os.path.join(s.dir, "src/assets/p.png"), "wb").write(png(16, 12) if self.good else b"not an image")
        r = subprocess.run([BIN, "build"], cwd=s.dir, env=ENV, capture_output=True, text=True, timeout=900)
        log = r.stdout + r.stderr
        if self.good:
            html = open(os.path.join(s.dir, "dist/index.html")).read() if r.returncode == 0 else ""
            ok = r.returncode == 0 and "/_bs/img/" in html and "|8</p>" in html
            record(AREA, "get_image() with `?` in frontmatter builds", "Astro: `await getImage(...)` in frontmatter",
                   "build succeeds, the page shows the optimized URL and width 8", ok, "rc=%d %s" % (r.returncode, tail(html or log, 300)), "", SUSPECT)
        else:
            ok = r.returncode != 0 and "image" in log and "decode" in log
            record(AREA, "a failing get_image() with `?` fails the build with the image error", "Astro: a getImage that throws fails `astro build`",
                   "non-zero exit, message says the image could not be decoded", ok, "rc=%d %s" % (r.returncode, tail(log, 300)), "", SUSPECT)


def suites():
    return [ImgFailure(True), ImgFailure(False)]
