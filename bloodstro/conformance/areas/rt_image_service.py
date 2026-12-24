"""rt/extras: image service extension point (Astro `image.service.entrypoint`). A site's image endpoint answers with
bloodstro.extras.image_service.respond_with(query, cfg, service): a custom service replaces the encoder and marks every
output with a header; DefaultService is the built-in encoder; the source checks (traversal, missing file) stay."""
import struct, zlib
from lib import *

DOC = "docs.astro.build/en/reference/image-service-reference/"


def png(w, h):
    raw = b"".join(b"\x00" + bytes(v for x in range(w) for v in (x % 256, y % 256, 128, 255)) for y in range(h))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def endpoint(ns, service, decl):
    return ("namespace site.%s\n\npub const prerender: bool = false\n\n%s\n"
            "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response needs { std.sys.Fs } {\n"
            "    let cfg = bloodstro.extras.imgsvc.ImageConfig { public_dir: \"public\" }\n"
            "    let r = bloodstro.extras.image_service.respond_with(ctx.query, cfg, %s)\n"
            "    let h: str = if r.etag.is_empty() { r.headers.clone() } else { \"${r.headers}ETag: ${r.etag}\\r\\n\" }\n"
            "    http.Response { status: r.status.to_u16(), content_type: r.mime.clone(), headers: h, body: .Bytes(r.body.clone()) }\n}\n"
            % (ns, decl, service))


MARKER = """struct Marker {}

impl bloodstro.extras.image_service.ImageService for Marker {
    fn transform(s: Marker, src: [u8], t: bloodstro.extras.imgsvc.Transform, cfg: bloodstro.extras.imgsvc.ImageConfig) -> Result<bloodstro.extras.image_service.Output, str> {
        let w: u32 = t.width ?? 0
        .Ok(bloodstro.extras.image_service.Output { data: std.bytes.of_str("marked:${src.len()}:$w"), mime: "image/x-marked" })
    }
    fn headers(s: Marker, t: bloodstro.extras.imgsvc.Transform) -> str { "X-Image-Service: marker\\r\\n" }
}
"""


def suites():
    p = png(20, 10)
    files = {"public/a.png": p,
             "src/pages/image.blood": endpoint("image", "Marker {}", MARKER),
             "src/pages/image2.blood": endpoint("image2", "bloodstro.extras.image_service.DefaultService {}", "")}
    s = Site("rt-image-service", files, output="server")
    su = Suite(s, "rt_image_service", "extras/src/image_service.blood")

    def marked(s):
        r = s.req("/image?href=/a.png&w=8")
        return (r.status == 200 and r.h("x-image-service") == "marker" and r.h("content-type").startswith("image/x-marked")
                and r.text == "marked:%d:8" % len(p)), "%d %r %r %r" % (r.status, r.h("x-image-service"), r.h("content-type"), r.text[:40])
    su.t("a custom service makes every image and marks it with a header", DOC + "#transform", "X-Image-Service: marker, its own bytes", marked)

    def every(s):
        rs = [s.req("/image?href=/a.png&w=%d" % w) for w in (4, 6)]
        return all(r.h("x-image-service") == "marker" for r in rs), [(r.status, r.h("x-image-service")) for r in rs]
    su.t("the header is on every output", DOC, "both requests marked", every)

    def checks(s):
        a, b = s.req("/image?href=/../x.png"), s.req("/image?href=/missing.png")
        return a.status == 403 and b.status == 404 and not a.h("x-image-service"), (a.status, b.status)
    su.t("source checks stay built in (traversal 403, missing 404, unmarked)", DOC, "403, 404", checks)

    def default(s):
        r = s.req("/image2?href=/a.png&w=10&f=png")
        ok = r.status == 200 and r.h("content-type") == "image/png" and r.body[:8] == b"\x89PNG\r\n\x1a\n" and not r.h("x-image-service")
        w = struct.unpack(">I", r.body[16:20])[0] if ok else 0
        return ok and w == 10, "%d %r width %d" % (r.status, r.h("content-type"), w)
    su.t("DefaultService is the built-in encoder", DOC, "image/png, 10 px wide", default)
    return [su]
