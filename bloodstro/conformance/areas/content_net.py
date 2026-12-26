"""Network content at build time (PARITY_PLAN L160, L95, L96, L40, L97): HTTP loaders (generic JSON API checked against a real Astro
loader, RSS/Atom, GitHub releases, Notion, Airtable, PocketBase against a local fixture server), `bloodstro.loaders.net`
from a page's frontmatter (the site gets the loaders package, TLS client and Net/Dns effects), inferSize and remote
images for the image service, and the on-demand /_bs/image endpoint fetching an allowlisted remote image.
The fixture server is a Python thread on this area's fixed port; the Blood page and the Astro twin fetch from it."""
from lib import *
import json, http.server, socketserver, threading, struct, zlib, glob

SUSPECT = "loaders/src/*.blood, cli/src/gen.blood (extend_net)"


def make_png(w, h):
    rows = b""
    for y in range(h):
        rows += b"\x00" + b"".join(bytes([(x * 7 + y * 3) % 256, (x * 3) % 256, (y * 5) % 256]) for x in range(w))

    def ch(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b"")


ITEMS = [{"id": "a", "name": "Alpha", "n": 1}, {"id": 2, "name": "Beta", "tags": ["x", "y"]}, {"id": "c", "name": "Gamma", "nested": {"k": True}}]
RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>T</title>
<item><title>One</title><link>https://e.test/1</link><description>First</description><pubDate>Mon, 01 Jan 2024 00:00:00 GMT</pubDate><guid>g1</guid></item>
<item><title>Two</title><link>https://e.test/2</link><description>Second</description><pubDate>Tue, 02 Jan 2024 00:00:00 GMT</pubDate></item></channel></rss>"""
ATOM = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>A</title>
<entry><title>Uno</title><link href="https://e.test/u"/><id>urn:u</id><updated>2024-01-03T00:00:00Z</updated><summary>S</summary></entry></feed>"""
RELEASES = [{"tag_name": "v1.1.0", "name": "One-one", "draft": False}, {"tag_name": "v1.0.0", "name": "One", "draft": False}]
PNG = make_png(40, 20)
LOG = []


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body)
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p, _, q = self.path.partition("?")
        LOG.append(("GET", self.path, self.headers.get("Authorization", "")))
        if p == "/api/items":
            self.send(200, {"data": {"items": ITEMS}})
        elif p == "/feed.xml":
            self.send(200, RSS, "application/rss+xml")
        elif p == "/atom.xml":
            self.send(200, ATOM, "application/atom+xml")
        elif p == "/repos/o/r/releases":
            self.send(200, RELEASES)
        elif p == "/v0/base1/tbl":
            if "offset=o2" in q:
                self.send(200, {"records": [{"id": "rec2", "fields": {"Name": "Two"}}]})
            else:
                self.send(200, {"records": [{"id": "rec1", "fields": {"Name": "One", "n": 1}}], "offset": "o2"})
        elif p == "/api/collections/posts/records":
            if "page=2" in q:
                self.send(200, {"items": [{"id": "p2", "title": "Second"}], "page": 2, "totalPages": 2})
            else:
                self.send(200, {"items": [{"id": "p1", "title": "First"}], "page": 1, "totalPages": 2})
        elif p == "/img/pic.png":
            self.send(200, PNG, "image/png")
        elif p == "/img/gone.png":
            self.send(404, "no")
        elif p == "/css2" or p.endswith(".css"):
            self.send(200, "@font-face { font-family: 'Fix'; font-style: normal; font-weight: 400; src: url(http://127.0.0.1:%d/f/fix.ttf) format('truetype'); }" % self.server.server_address[1], "text/css")
        elif p == "/f/fix.ttf":
            try:
                self.send(200, open("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "rb").read(), "font/ttf")
            except OSError:
                self.send(404, "no")
        else:
            self.send(404, {"message": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode()
        LOG.append(("POST", self.path, self.headers.get("Authorization", ""), body))
        if self.path == "/v1/databases/db1/query":
            if "start_cursor" in body:
                self.send(200, {"results": [{"id": "n2", "properties": {"t": "two"}}], "has_more": False, "next_cursor": None})
            else:
                self.send(200, {"results": [{"id": "n1", "properties": {"t": "one"}}], "has_more": True, "next_cursor": "cur2"})
        else:
            self.send(404, {})


class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


_srv = None


def serve():
    """Starts the fixture server on first use (run.py checks the area's ports before any suite runs, so not at import)."""
    global _srv
    port = fixed_port("content_net", 0)
    if _srv is None:
        _srv = Srv(("127.0.0.1", port), H)
        threading.Thread(target=_srv.serve_forever, daemon=True).start()
    return "http://127.0.0.1:%d" % port


class NetSite(Site):
    def build(self):
        serve()
        return Site.build(self)


NEEDS = "std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots, std.sys.Clock, std.sys.Random"


def page(base):
    return """---
export prerender = true
fn dump(tag: str, es: Vec<bloodstro.content.RawEntry>) -> Vec<str> {
    let out: Vec<str> = []
    for e in es { out.push("${tag}|${e.id}|${e.json}") }
    out
}
pub fn run(base: str) -> Vec<str> needs { %(n)s } {
    let out: Vec<str> = []
    let a = try { bloodstro.loaders.net.json_api(bloodstro.loaders.JsonApi { url: "${base}/api/items", items: "data.items" })? } catch { _ => { out.push("api|ERR"); [] } }
    for l in dump("api", a.clone()) { out.push(l.clone()) }
    let f = try { bloodstro.loaders.net.feed("${base}/feed.xml")? } catch { _ => { out.push("rss|ERR"); [] } }
    for l in dump("rss", f.clone()) { out.push(l.clone()) }
    let at = try { bloodstro.loaders.net.feed("${base}/atom.xml")? } catch { _ => { out.push("atom|ERR"); [] } }
    for l in dump("atom", at) { out.push(l.clone()) }
    let g = try { bloodstro.loaders.net.github_releases("o", "r", "tok", base)? } catch { _ => { out.push("gh|ERR"); [] } }
    for l in dump("gh", g.clone()) { out.push(l.clone()) }
    let n = try { bloodstro.loaders.net.notion_database("db1", "ntok", base)? } catch { _ => { out.push("notion|ERR"); [] } }
    for l in dump("notion", n.clone()) { out.push(l.clone()) }
    let t = try { bloodstro.loaders.net.airtable("base1", "tbl", "atok", base)? } catch { _ => { out.push("airtable|ERR"); [] } }
    for l in dump("airtable", t.clone()) { out.push(l.clone()) }
    let p = try { bloodstro.loaders.net.pocketbase(base, "posts", "")? } catch { _ => { out.push("pb|ERR"); [] } }
    for l in dump("pb", p.clone()) { out.push(l.clone()) }
    out
}
let lines = run("%(b)s")
---
<pre id="o">{std.text.join(lines, "\\n")}</pre>
""" % {"n": NEEDS, "b": base}


ASTRO_CONFIG = """
import { defineCollection } from 'astro:content';
const base = '%s';
const api = { loader: { name: 'api', load: async ({ store }) => {
  const j = await (await fetch(base + '/api/items')).json();
  store.clear();
  for (const it of j.data.items) store.set({ id: String(it.id), data: it });
} } };
export const collections = { api: defineCollection(api) };
"""
ASTRO_PAGE = """---
import { getCollection } from 'astro:content';
const es = await getCollection('api');
---
<pre id="o">{es.map((e) => `api|${e.id}|${JSON.stringify(e.data)}`).join('\\n')}</pre>
"""


def grab(t, pid):
    import html as Hh
    m = re.search(r'<pre id="%s">(.*?)</pre>' % pid, t or "", re.S)
    return Hh.unescape(m.group(1)) if m else None


def have_net():
    import urllib.request
    try:
        urllib.request.urlopen("https://fonts.googleapis.com/css2?family=Inter:wght@400", timeout=8).read(10)
        return True
    except Exception:
        return False


FONT_ASTRO_CFG = """
import { defineConfig, fontProviders } from 'astro/config';
export default defineConfig({ devToolbar: { enabled: false }, fonts: [
  { provider: fontProviders.google(), name: 'Inter', cssVariable: '--font-inter', weights: [400, 700], styles: ['normal'], subsets: ['latin'] },
  { provider: fontProviders.fontsource(), name: 'Roboto Mono', cssVariable: '--font-mono', weights: [400], styles: ['normal'], subsets: ['latin'] },
] });
"""
FONT_ASTRO_PAGE = """---
import { Font } from 'astro:assets';
---
<html><head><Font cssVariable="--font-inter" preload /><Font cssVariable="--font-mono" /></head><body>x</body></html>
"""
FONT_PAGE = """---
export prerender = true
pub fn fam(out: str, name: str, var: str, vs: Vec<bloodstro.extras.fonts.FontVariant>, preload: bool) -> str needs { std.sys.Fs } {
    let f = bloodstro.extras.fonts.FontFamily { name: name.clone(), css_variable: var.clone(), variants: vs.clone(), fallbacks: ["sans-serif"], preload }
    try { bloodstro.extras.fonts.render_family(f, bloodstro.extras.fonts.FontOptions { out_dir: "${out}/_bs/fonts" })?.head } catch { _ => "error" }
}
pub fn run(out: str) -> str needs { std.sys.Fs, %(n)s } {
    let a: Vec<bloodstro.extras.fonts.FontVariant> = try { bloodstro.loaders.net.google_font("Inter", ["400", "700"], ["normal"], ["latin"], ".bloodstro/cache/fonts", "")? } catch { _ => [] }
    let b: Vec<bloodstro.extras.fonts.FontVariant> = try { bloodstro.loaders.net.fontsource_font("roboto-mono", ["400"], ["normal"], ["latin"], ".bloodstro/cache/fonts", "")? } catch { _ => [] }
    "${fam(out, "Inter", "--font-inter", a, true)}${fam(out, "Roboto Mono", "--font-mono", b, false)}"
}
let head = run(ctx.out_dir.clone())
---
<div id="fonts" set:html={head}></div>
""" % {"n": NEEDS}


def fmask(t):
    t = re.sub(r"([A-Za-z]+(?: [A-Za-z]+)*)-[0-9a-f]{16}", r"\1-H", t)
    t = re.sub(r"/_(?:astro|bs)/fonts/[0-9a-f]+\.(ttf|woff2)", r"/fonts/F.\1", t)
    return t


AVIF_MOCK = "#!/bin/sh\nfor a; do last=$a; done\nfor a; do case $a in *.png) in=$a;; esac; done\n{ printf '\\000\\000\\000\\030ftypavif'; cat \"$in\"; } > \"$last\"\n"
AVIF_BLOOD = """---
---
<div id="i"><Image src="src/assets/x.png" alt="a" widths={[20, 40]} format="avif" /></div>
<div id="p"><Picture src="src/assets/x.png" alt="a" widths={[20, 40]} formats="avif,webp" fallback="png" /></div>
"""
AVIF_ASTRO = """---
import { Image, Picture } from 'astro:assets';
import x from '../assets/x.png';
---
<div id="i"><Image src={x} alt="a" widths={[20, 40]} format="avif" /></div>
<div id="p"><Picture src={x} alt="a" widths={[20, 40]} formats={['avif', 'webp']} fallback="png" /></div>
"""


class AvifSite(Site):
    """A build with `avifenc` pointing at a mock (BLOODSTRO_AVIFENC) or, with mock=None, with no avifenc at all."""
    def __init__(self, name, files, mock):
        Site.__init__(self, name, files, output="static")
        self.mock = mock

    def build(self):
        self.generate()
        env = dict(ENV)
        env.pop("BLOODSTRO_AVIFENC", None)
        if self.mock:
            env["BLOODSTRO_AVIFENC"] = self.mock
        r = subprocess.run([BIN, "build"], cwd=self.dir, env=env, capture_output=True, text=True, timeout=600)
        self.build_log = (r.stdout or "") + (r.stderr or "")
        self.build_ok = r.returncode == 0
        return self.build_ok


def img_config(port):
    return ("namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n        site: \"https://fixture.test\"\n        output: .Server\n    }\n}\n\n"
            "pub fn image() -> bloodstro.extras.imgsvc.ImageConfig {\n    bloodstro.extras.imgsvc.ImageConfig { remote_patterns: [bloodstro.extras.imgsvc.RemotePattern { protocol: \"http\", hostname: \"127.0.0.1\", port: \"%d\" }] }\n}\n" % port)


def suites():
    base = "http://127.0.0.1:%d" % fixed_port("content_net", 0)
    tw = Twin("cnet")
    su = Suite(NetSite("content-net", {"src/pages/n.bstro": page(base)}, output="static"), "content_net", SUSPECT)

    def out(s):
        p = os.path.join(s.dir, "dist", "n", "index.html")
        t = open(p).read() if os.path.exists(p) else ""
        res = {}
        for ln in (grab(t, "o") or "").split("\n"):
            tag, _, rest = ln.partition("|")
            res.setdefault(tag, []).append(rest)
        return res

    def parse(lst):
        r = []
        for x in lst or []:
            i, _, j = x.partition("|")
            r.append((i, json.loads(j) if j else None))
        return r

    def api(s):
        if not tw.built:
            tw.build({"content.config.ts": ASTRO_CONFIG % base}, {"l": ASTRO_PAGE})
        ours = parse(out(s).get("api"))
        astro = parse(out_astro().get("api"))
        return sorted(ours, key=lambda x: x[0]) == sorted(astro, key=lambda x: x[0]) and len(ours) == 3, "ours=%r astro=%r" % (ours, astro)

    def out_astro():
        res = {}
        for ln in (grab(tw.pages.get("l"), "o") or "").split("\n"):
            tag, _, rest = ln.partition("|")
            res.setdefault(tag, []).append(rest)
        return res
    su.t("loaders: generic JSON API entries equal an Astro loader over the same endpoint", "astro:content loader store.set", "3 entries, same data", api)

    def feed(s):
        o = parse(out(s).get("rss"))
        a = parse(out(s).get("atom"))
        ok = [i for i, _ in o] == ["g1", "https://e.test/2"] and o[0][1]["title"] == "One" and o[0][1]["description"] == "First" \
            and [i for i, _ in a] == ["urn:u"] and a[0][1]["link"] == "https://e.test/u"
        return ok, "rss=%r atom=%r" % (o, a)
    su.t("loaders: RSS 2.0 and Atom feeds", "@ascorbic/feed-loader fields", "guid/id, title, link, description", feed)

    def gh(s):
        r = parse(out(s).get("gh"))
        sent = [x for x in LOG if x[1].startswith("/repos/o/r/releases")]
        return [i for i, _ in r] == ["v1.1.0", "v1.0.0"] and sent and sent[0][2] == "Bearer tok", "%r %r" % (r, sent[:1])
    su.t("loaders: GitHub releases (tag_name ids, bearer token)", "astro-loader-github-releases", "2 releases", gh)

    def notion(s):
        r = parse(out(s).get("notion"))
        posts = [x for x in LOG if x[0] == "POST"]
        return [i for i, _ in r] == ["n1", "n2"] and len(posts) >= 2 and posts[0][2] == "Bearer ntok", "%r %r" % (r, posts)
    su.t("loaders: Notion database follows next_cursor", "astro-loader-notion", "2 pages over 2 requests", notion)

    def airtable(s):
        r = parse(out(s).get("airtable"))
        return [(i, d) for i, d in r] == [("rec1", {"Name": "One", "n": 1}), ("rec2", {"Name": "Two"})], repr(r)
    su.t("loaders: Airtable follows offset, data = fields", "astro-airtable-loader", "2 records", airtable)

    def pb(s):
        r = parse(out(s).get("pb"))
        return [i for i, _ in r] == ["p1", "p2"], repr(r)
    su.t("loaders: PocketBase pages through totalPages", "astro-loader-pocketbase", "2 records", pb)
    suites_out = [su]
    # remote images on the on-demand endpoint: allowlist (403), fetch + resize (200), upstream error; Astro is @astrojs/node's /_image
    fport = fixed_port("content_net", 0)
    isu = Suite(NetSite("content-net-img", {"src/pages/index.bstro": "<p>i</p>\n", "bloodstro.config.blood": img_config(fport)}, output="server"), "content_net", SUSPECT)
    import _twin
    astro_srv = _twin.AstroServer("cnetimg", {"src/pages/index.astro": "<p>i</p>\n"}, fixed_port("content_net", 1),
                                  extra=", image: { remotePatterns: [{ protocol: 'http', hostname: '127.0.0.1', port: '%d' }] }" % fport)

    def decode(b):
        import io
        from PIL import Image as PI
        try:
            im = PI.open(io.BytesIO(b))
            return im.size, im.format
        except Exception:
            return None, None

    def remote_cases(s):
        if astro_srv.proc is None:
            if not (astro_srv.build() and astro_srv.start()):
                return None, "astro: " + tail(astro_srv.log, 400)
        okq = "http://127.0.0.1:%d/img/pic.png" % fport
        cases = {
            "listed": (okq, "w=20&f=png"),
            "unlisted": ("http://127.0.0.1:%d/img/pic.png" % (fport + 2), "w=20&f=png"),
            "missing": ("http://127.0.0.1:%d/img/gone.png" % fport, "w=20&f=png"),
        }
        from urllib.parse import quote
        res = {}
        for k, (href, rest) in cases.items():
            q = "href=%s&%s" % (quote(href, safe=""), rest)
            o = s.get("/_bs/image?" + q)
            a = astro_srv.req("/_image?" + q)
            res[k] = ((o.status, decode(o.body)[0]),
                      (a.status, decode(a.body)[0]))
        return res, ""

    def check(kind):
        def fn(s):
            res, why = remote_cases(s)
            if res is None:
                return False, why
            o, a = res[kind]
            return o == a, "ours=%s astro=%s" % (o, a)
        return fn
    isu.t("remote images: an allowlisted remote image is fetched and resized by /_bs/image like Astro's /_image", "astro/dist/assets/endpoint/generic.js", "200 and the same size as Astro", check("listed"))
    isu.t("remote images: a remote host or port outside remotePatterns is 403", "astro image remotePatterns", "same status as Astro", check("unlisted"))
    isu.t("remote images: an allowlisted remote that answers 404 gives the same status as Astro", "astro/dist/assets/endpoint/generic.js", "same status as Astro", check("missing"))
    suites_out.append(isu)
    import atexit
    atexit.register(astro_srv.stop)
    # AVIF through `avifenc`: a mock binary stands in for libavif (none is installed here); Astro (sharp) gives the markup shape
    mock = os.path.join(TMP, "avifenc-mock")
    os.makedirs(TMP, exist_ok=True)
    open(mock, "w").write(AVIF_MOCK)
    os.chmod(mock, 0o755)
    png = make_png(80, 40)
    atw = Twin("cavif")
    asu = Suite(AvifSite("content-avif", {"src/assets/x.png": png, "src/pages/a.bstro": AVIF_BLOOD}, mock), "content_net", SUSPECT)
    nsu = Suite(AvifSite("content-avif-none", {"src/assets/x.png": png, "src/pages/a.bstro": AVIF_BLOOD}, None), "content_net", SUSPECT)

    def avif_html(s):
        p = os.path.join(s.dir, "dist", "a", "index.html")
        return open(p).read() if os.path.exists(p) else ""

    def shape(t):
        def div(i):
            m = re.search(r'<div id="%s">(.*?)</div>' % i, t, re.S)
            return m.group(1) if m else ""
        r = {}
        for i in ("i", "p"):
            d = div(i)
            r[i] = {"types": re.findall(r'<source[^>]*type="([^"]+)"', d), "ws": re.findall(r"\s(\d+)w", d),
                    "exts": sorted(set(re.findall(r"\.(avif|webp|png|jpg)[\s\"]", d)))}
        return r

    def avif_ok(s):
        if not atw.built:
            atw.build({}, {})
            os.makedirs(os.path.join(atw.dir, "src", "assets"), exist_ok=True)
            open(os.path.join(atw.dir, "src", "assets", "x.png"), "wb").write(png)
            open(os.path.join(atw.dir, "src", "pages", "a.astro"), "w").write(AVIF_ASTRO)
            r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=atw.dir, env=ENV, capture_output=True, text=True, timeout=300)
            p = os.path.join(atw.dir, "dist", "a", "index.html")
            atw.pages["a"] = open(p).read() if os.path.exists(p) else None
            atw.log = r.stdout + r.stderr
        o = shape(avif_html(s))
        a = atw.pages.get("a")
        if a is None:
            return False, "astro twin failed: " + tail(atw.log, 300)
        t = shape(a)
        files = glob.glob(os.path.join(s.dir, "dist", "_bs", "img", "*.avif"))
        magic = all(open(f, "rb").read(12)[4:12] == b"ftypavif" for f in files)
        return o == t and len(files) >= 2 and magic, "ours=%s astro=%s avif files=%d magic=%s" % (o, t, len(files), magic)
    asu.t("avif: format=\"avif\" runs avifenc (mock via BLOODSTRO_AVIFENC): <Image> and <Picture> markup equals Astro's, files are AVIF",
          "astro:assets with sharp AVIF", "same srcset widths, source types and extensions as Astro", avif_ok)

    def avif_none(s):
        h = avif_html(s)
        warn = "avifenc not found" in s.build_log
        no_avif = not re.search(r"\.avif", h) and ".webp" in h
        return s.build_ok and warn and no_avif, "ok=%s warn=%s html=%s log=%s" % (s.build_ok, warn, h[:200], tail(s.build_log, 300))
    nsu.t("avif: without avifenc the build warns and writes lossy WebP", "docs: AVIF optional (avifenc)", "warning `avifenc not found`, .webp files", avif_none)
    suites_out += [asu, nsu]
    if have_net():
        ftw = Twin("cnetfonts")
        fsu = Suite(NetSite("content-net-fonts", {"src/pages/f.bstro": FONT_PAGE}, output="static"), "content_net", SUSPECT)

        def fonts(s):
            if not ftw.built:
                ftw.build({}, {})
                open(os.path.join(ftw.dir, "astro.config.mjs"), "w").write(FONT_ASTRO_CFG)
                open(os.path.join(ftw.dir, "src", "pages", "f.astro"), "w").write(FONT_ASTRO_PAGE)
                r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=ftw.dir, env=ENV, capture_output=True, text=True, timeout=300)
                p = os.path.join(ftw.dir, "dist", "f", "index.html")
                ftw.pages["f"] = open(p).read() if os.path.exists(p) else None
                ftw.log = r.stdout + r.stderr
            o = s.get("/f")
            m2 = re.search(r'<div id="fonts">(.*?)</div>', o.text, re.S)
            a = ftw.pages.get("f")
            if not m2 or a is None:
                return False, "status %d %s | astro=%s" % (o.status, o.text[:300], tail(ftw.log, 400))
            m3 = re.search(r"<head>(.*)</head>", a, re.S)

            def split(h):
                return sorted(re.findall(r"@font-face\{.*?\}", h)) + re.findall(r":root\{[^}]*\}", h) + re.findall(r"<link[^>]*>", h)
            ours, theirs = split(fmask(m2.group(1))), split(fmask(m3.group(1)))
            return ours == theirs and len(ours) > 4, "ours=%s\nastro=%s" % (ours, theirs)
        fsu.t("fonts: google() and fontsource() providers download at build time and give Astro's @font-face, fallback faces and preload",
              "docs.astro.build/en/reference/font-provider-reference/ (google, fontsource)", "same CSS and links as Astro", fonts)
        suites_out.append(fsu)
    return suites_out
