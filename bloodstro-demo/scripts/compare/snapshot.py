#!/usr/bin/env python3
"""Snapshot for the /compare section: copies the source files of the Bloodstro demo and the Astro twin that each showcase page
uses into src/data/compare/files/{bs,astro}/ (as .txt, so no build treats them as sources), measures the shipped weight of every
page from the two built sites, walks both project trees, and writes src/data/compare/manifest.json.
The same data is written to both projects (bloodstro-demo/src/data/compare and astro-compare/src/data/compare), so the twin
renders the same pages from the same JSON. Nothing in the output is written by hand.

usage: snapshot.py [--bs DIR] [--astro DIR] [--bs-dist DIR] [--astro-dist DIR] [--no-weights] [--check]
  --bs / --astro        project roots (default: the repo this script lives in)
  --bs-dist/--astro-dist built output to measure (default: <bs>/dist, <astro>/dist-static)
  --no-weights          keep the weights of the existing manifest instead of measuring
  --check               write nothing; exit 1 if the snapshot on disk differs from what would be written (source files only)
"""
import argparse, difflib, gzip, json, os, re, shutil, statistics, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEV = HERE.parents[2]
ASTRO_VERSION = "7.5.3"

LANG_BS = {".bstro": "bstro", ".astro": "astro", ".blood": "blood", ".ts": "ts", ".js": "js", ".mjs": "js", ".css": "css",
           ".md": "md", ".mdx": "mdx", ".json": "json", ".html": "html", ".tsx": "tsx"}
# Shiki has no grammar for .bstro or Blood: the twin's highlighter gets the closest one (.bstro -> astro, Blood -> rust)
LANG_SHIKI = dict(LANG_BS, **{".bstro": "astro", ".blood": "rust"})
CODE_EXT = {".bstro", ".blood", ".astro", ".ts", ".tsx", ".js", ".mjs", ".css"}
CONTENT_EXT = {".md", ".mdx", ".json", ".yaml", ".yml", ".toml", ".txt", ".html"}


# ---------------------------------------------------------------- helpers
def read(p):
    return Path(p).read_text(encoding="utf-8")


def nlines(t):
    return len(t.splitlines())


def stem_of(rel):
    n = Path(rel).name
    return n.split(".")[0]


PAGE_DIRS = ("src/pages/", "ondemand/pages/", "src/ondemand/")


def pair_key(rel):
    """Files pair by name. Pages pair by their route path (blog/[slug] <-> blog/[slug]), everything else by file stem."""
    for d in PAGE_DIRS:
        if rel.startswith(d):
            k = rel[len(d):]
            k = re.sub(r"\.(bstro|astro|blood|ts|md|mdx)$", "", k)
            k = re.sub(r"/index$", "", k) if k != "index" else k
            return "page:" + PAGE_ALIAS.get(k, k)
    return Path(rel).name.split(".")[0]


# the twin keeps its on-demand pages flat in src/ondemand/, the demo nests them like routes
PAGE_ALIAS = {"now": "cache/now", "time.json": "api/time.json"}
# files a route uses that no import points at (a directive registered in the config, a second project, an endpoint the page fetches)
EXTRA_FILES = {
    "/directives": dict(bs=["src/directives/hover.js"], astro=[]),
    "/sitemap-index.xml": dict(bs=["src/pages/sitemap-0.xml.blood"], astro=[]),
    "/docs": dict(bs=["src/pages/docs/search.json.blood"], astro=["src/pages/docs/search.json.ts"]),
    "/cache": dict(bs=["ondemand/pages/cache/now.bstro", "ondemand/pages/api/time.json.blood"], astro=["src/ondemand/now.astro", "src/ondemand/time.json.ts"]),
}
# routes made of a directory of pages
DIR_ROUTES = {"/routes", "/transitions", "/docs"}


def ext_of(rel):
    return Path(rel).suffix


def snap_id(side, rel):
    return side + "__" + re.sub(r"[^A-Za-z0-9._-]+", "_", rel).strip("_") + ".txt"


def exists(root, rel):
    return (Path(root) / rel).is_file()


# ---------------------------------------------------------------- page list
def pages_of(bs):
    """Showcase pages: every parity.json page plus the base pages of the site, one entry per route."""
    par = json.loads(read(bs / "src/data/parity.json"))
    out, seen = [], set()
    base = [("/", "Home"), ("/about", "About"), ("/blog", "Blog index"), ("/blog/why-static-first", "Blog post"), ("/search", "Search"), ("/404", "404 page")]
    rows = [dict(link=l, title=t, check="", feature="", twin=True, server_only=False) for l, t in base]
    for p in par["pages"]:
        rows.append(dict(link=p["link"], title=p["title"], check=p["check"], feature=p["feature"], twin=p["twin"], server_only=p["server_only"]))
    for r in rows:
        # a parity row without a page (empty link, e.g. a check with no demo page yet) has nothing to compare or weigh
        if not r["link"] or r["link"] in seen:
            continue
        seen.add(r["link"])
        out.append(r)
    return out


def slug_of(route):
    if route == "/":
        return "home"
    if route == "/blog/why-static-first":
        return "blog-post"
    return re.sub(r"[^a-z0-9]+", "-", route.strip("/").lower()).strip("-")


def find_page(root, route, ext_candidates, dirs):
    """Source file of a route in one project, or None."""
    r = route.strip("/") or "index"
    names = [r, r + "/index"]
    if "/" in r:
        names.append(r.rsplit("/", 1)[0] + "/[slug]")
    for d in dirs:
        for n in names:
            for e in ext_candidates:
                if exists(root, f"{d}/{n}{e}"):
                    return f"{d}/{n}{e}"
    for d in dirs:  # rest routes: paginate/[...page].bstro, docs/[...slug].bstro
        base = Path(root) / d / r
        for dd in (base, base.parent):
            if dd.is_dir():
                for e in ext_candidates:
                    hit = sorted(dd.glob("[[].*[]]" + e))
                    if hit and (dd == base or r != "index"):
                        return str(hit[0].relative_to(root))
    return None


# ---------------------------------------------------------------- imports
IMP_BS = [re.compile(r'import\s+(?:\w+\s+from\s+)?"([^"]+)"'), re.compile(r'from\s+"([^"]+)"')]
IMP_AS = [re.compile(r"import\s+(?:[\w{}\s,*]+\s+from\s+)?'([^']+)'"), re.compile(r'import\s+(?:[\w{}\s,*]+\s+from\s+)?"([^"]+)"')]


def resolve(root, frm, spec, exts):
    if not spec.startswith("."):
        return None
    base = (Path(frm).parent / spec)
    p = os.path.normpath(str(base))
    for cand in [p] + [p + e for e in exts]:
        if exists(root, cand):
            return cand
    return None


def imports(root, rel, side):
    t = read(Path(root) / rel)
    out = []
    pats = IMP_BS if side == "bs" else IMP_AS
    exts = [".bstro", ".blood", ".ts", ".js"] if side == "bs" else [".astro", ".ts", ".js", ".mjs"]
    for pat in pats:
        for m in pat.finditer(t):
            r = resolve(root, rel, m.group(1), exts)
            if r and Path(r).suffix in CODE_EXT and r not in out:
                out.append(r)
    if side == "bs":
        for m in re.finditer(r"site\.lib\.(\w+)", t):
            r = f"src/lib/{m.group(1)}.blood"
            if exists(root, r) and r not in out:
                out.append(r)
    return out


def with_siblings(root, rel, side):
    """A Bloodstro island is `X.bstro` (markup) plus `X.island.blood` (logic compiled to wasm)."""
    out = [rel]
    if side == "bs" and rel.endswith(".bstro"):
        sib = rel[:-6] + ".island.blood"
        if exists(root, sib):
            out.append(sib)
    return out


def closure(root, start, side):
    seen, todo = [], list(start)
    while todo:
        f = todo.pop(0)
        for g in with_siblings(root, f, side):
            if g not in seen:
                seen.append(g)
                todo.extend(imports(root, g, side))
    return seen


# ---------------------------------------------------------------- metrics and notes
def blocks(t, tag):
    n = 0
    for m in re.finditer(r"<%s\b[^>]*>(.*?)</%s>" % (tag, tag), t, re.S):
        n += nlines(m.group(1).strip("\n")) if m.group(1).strip() else 0
    return n


def frontmatter_lines(t):
    m = re.match(r"---\n(.*?)\n---\n", t, re.S)
    return nlines(m.group(1)) if m else 0


def sides_text(root, files):
    return "\n".join(read(Path(root) / f) for f in files)


def similar_pct(a, b):
    la = [x.strip() for x in a.splitlines() if x.strip()]
    lb = [x.strip() for x in b.splitlines() if x.strip()]
    if not la or not lb:
        return 0
    sm = difflib.SequenceMatcher(None, la, lb, autojunk=False)
    same = sum(m.size for m in sm.get_matching_blocks())
    return round(100 * same / max(len(la), len(lb)))


def note_for(kind, bs_root, bs_files, as_root, as_files):
    if not bs_files and not as_files:
        return ""
    if not as_files:
        return "Astro twin: no counterpart file (the page has no twin or the feature is not part of the twin)."
    if not bs_files:
        return "Bloodstro demo: no counterpart file; Astro needs this file and Bloodstro does not."
    tb, ta = sides_text(bs_root, bs_files), sides_text(as_root, as_files)
    lb, la = nlines(tb), nlines(ta)
    d = lb - la
    parts = [f"Bloodstro {lb} lines, Astro {la} lines ({'+' if d > 0 else ''}{d} for Bloodstro)."]
    parts.append(f"{similar_pct(tb, ta)}% of the non-blank lines are the same after trimming.")
    fb, fa = frontmatter_lines(tb), frontmatter_lines(ta)
    if fb or fa:
        parts.append(f"Frontmatter: {fb} lines of Blood against {fa} lines of TypeScript.")
    sa, ss = blocks(ta, "script"), blocks(ta, "style")
    sb, sbs = blocks(tb, "script"), blocks(tb, "style")
    if sa or sb:
        parts.append(f"Browser script inside the file: Bloodstro {sb} lines, Astro {sa} lines.")
    if ss or sbs:
        parts.append(f"Scoped style: Bloodstro {sbs} lines, Astro {ss} lines.")
    wasm = [f for f in bs_files if f.endswith(".island.blood")]
    if wasm:
        parts.append(f"The island logic is Blood ({nlines(read(Path(bs_root) / wasm[0]))} lines in {Path(wasm[0]).name}) compiled to a wasm module; the twin ships {sa} lines of browser script instead.")
    return " ".join(parts)


# ---------------------------------------------------------------- file records
class Snap:
    def __init__(self, out_dirs):
        self.files = {}  # snap id -> text
        self.ids = {}

    def add(self, side, root, rel):
        key = (side, rel)
        if key in self.ids:
            return self.ids[key]
        sid = snap_id(side, rel)
        text = read(Path(root) / rel)
        self.files[sid] = text
        self.ids[key] = sid
        return sid

    def rec(self, side, root, rel):
        sid = self.add(side, root, rel)
        t = self.files[sid]
        e = ext_of(rel)
        return dict(path=rel, snap=sid, lines=nlines(t), bytes=len(t.encode()), lang=LANG_BS.get(e, "plaintext"), lang_shiki=LANG_SHIKI.get(e, "plaintext"))


def kind_of(rel, side):
    if rel.endswith(".island.blood"):
        return "island"
    for k, d in [("page", "/pages/"), ("page", "/ondemand/"), ("layout", "/layouts/"), ("island", "/islands/"), ("component", "/components/"),
                 ("script", "/scripts/"), ("directive", "/directives/"), ("lib", "/lib/"), ("style", "/styles/")]:
        if d in "/" + rel:
            return k
    return "file"


def pair_up(bs_root, bs_list, as_root, as_list, snap):
    """Pairs files of the two projects by name (Counter.bstro + Counter.island.blood <-> Counter.astro)."""
    groups = {}
    order = []
    for side, lst in (("bs", bs_list), ("astro", as_list)):
        for f in lst:
            k = pair_key(f)
            if k not in groups:
                groups[k] = dict(bs=[], astro=[])
                order.append(k)
            groups[k][side].append(f)
    out = []
    for k in order:
        g = groups[k]
        kinds = [kind_of(f, "bs") for f in g["bs"]] or [kind_of(f, "astro") for f in g["astro"]]
        kind = "island" if "island" in kinds else kinds[0]
        if kind == "island" and not g["bs"]:
            kind = "component"
        out.append(dict(name=k[5:] if k.startswith("page:") else k, kind=kind,
                        bs=[snap.rec("bs", bs_root, f) for f in g["bs"]],
                        astro=[snap.rec("astro", as_root, f) for f in g["astro"]],
                        note=note_for(kind, bs_root, g["bs"], as_root, g["astro"])))
    return out


# ---------------------------------------------------------------- weights
def comp(b):
    import brotli
    return len(gzip.compress(b, 9, mtime=0)), len(brotli.compress(b, quality=11))


def sizes(b):
    g, r = comp(b)
    return dict(raw=len(b), gzip=g, br=r)


def add_sizes(a, b):
    return {k: a[k] + b[k] for k in ("raw", "gzip", "br")}


ZERO = dict(raw=0, gzip=0, br=0)


def dist_html(dist, route):
    if route == "/404":
        p = Path(dist) / "404.html"
    elif route == "/":
        p = Path(dist) / "index.html"
    else:
        p = Path(dist) / route.strip("/") / "index.html"
    return p if p.is_file() else None


def js_deps(dist, data, seen):
    """Relative and absolute .js paths a script imports (static and dynamic), so chunks and shared modules count."""
    out = []
    for m in re.finditer(rb'''(?:from|import)\s*\(?\s*["']([^"']+\.m?js)["']''', data):
        out.append(m.group(1).decode())
    return out


def weigh(dist, route):
    p = dist_html(dist, route)
    if not p:
        return None
    h = p.read_bytes()
    root = Path(dist)
    res = {"css": [], "js": [], "wasm": []}
    inline_css = sizes(b"".join(m.group(1) for m in re.finditer(rb"<style\b[^>]*>(.*?)</style>", h, re.S)))
    inline_js = sizes(b"".join(m.group(2) for m in re.finditer(rb"<script\b([^>]*)>(.*?)</script>", h, re.S) if b"src=" not in m.group(1) and b"application/json" not in m.group(1) and b"importmap" not in m.group(1)))
    seen = set()

    def take(url, kind):
        u = url.split("#")[0].split("?")[0]
        if not u.startswith("/") or u in seen:
            return
        f = root / u.lstrip("/")
        if not f.is_file():
            return
        seen.add(u)
        d = f.read_bytes()
        res[kind].append(dict(url=u, **sizes(d)))
        if kind == "js":
            base = Path(u).parent
            for dep in js_deps(dist, d, seen):
                du = dep if dep.startswith("/") else os.path.normpath(str(base / dep))
                take(du, "js")

    for m in re.finditer(rb'<link\b[^>]*\brel="stylesheet"[^>]*>', h):
        mm = re.search(rb'href="([^"]+)"', m.group(0))
        if mm:
            take(mm.group(1).decode(), "css")
    for m in re.finditer(rb'<(?:script\b[^>]*\bsrc|link\b[^>]*\brel="modulepreload"[^>]*\bhref)="([^"]+\.m?js)"', h):
        take(m.group(1).decode(), "js")
    for m in re.finditer(rb'<script type="application/json" id="bs-islands">([^<]*)</script>', h):
        try:
            for u in json.loads(m.group(1)).values():
                take(u, "wasm")
        except ValueError:
            pass
    tot = dict(html=sizes(h))
    for k in ("css", "js", "wasm"):
        t = dict(ZERO)
        for r in res[k]:
            t = add_sizes(t, r)
        tot[k] = t
    total = dict(ZERO)
    for k in ("html", "css", "js", "wasm"):
        total = add_sizes(total, tot[k])
    nreq = 1 + sum(len(res[k]) for k in res)
    return dict(present=True, html=tot["html"], css=tot["css"], js=tot["js"], wasm=tot["wasm"], total=total, requests=nreq,
                inline_css=inline_css, inline_js=inline_js, files=res)


def absent():
    return dict(present=False, html=dict(ZERO), css=dict(ZERO), js=dict(ZERO), wasm=dict(ZERO), total=dict(ZERO), requests=0,
                inline_css=dict(ZERO), inline_js=dict(ZERO), files=dict(css=[], js=[], wasm=[]))


def weights_of(pages, bs_dist, as_dist):
    rows = []
    for p in pages:
        r = p["route"]
        b = weigh(bs_dist, r) if bs_dist else None
        a = weigh(as_dist, r) if as_dist else None
        rows.append(dict(route=r, slug=p["slug"], title=p["title"], server_only=p["server_only"], twin=p["twin"], bs=b or absent(), astro=a or absent()))
    both = [r for r in rows if r["bs"]["present"] and r["astro"]["present"]]

    def agg(side, fn):
        return {k: fn([r[side]["total"][k] for r in both]) for k in ("raw", "gzip", "br")} if both else dict(ZERO)

    def aggk(side, key, fn):
        return {k: fn([r[side][key][k] for r in both]) for k in ("raw", "gzip", "br")} if both else dict(ZERO)

    def med(v):
        return int(statistics.median(v))

    summary = {}
    for side in ("bs", "astro"):
        summary[side] = dict(
            pages=len(both),
            total=agg(side, sum), median=agg(side, med),
            js_total=aggk(side, "js", sum), js_median=aggk(side, "js", med),
            wasm_total=aggk(side, "wasm", sum), wasm_median=aggk(side, "wasm", med),
            html_total=aggk(side, "html", sum), css_total=aggk(side, "css", sum),
            script_total={k: sum(script_of(r[side])[k] for r in both) for k in ("raw", "gzip", "br")},
            script_median={k: med([script_of(r[side])[k] for r in both]) if both else 0 for k in ("raw", "gzip", "br")},
            requests_total=sum(r[side]["requests"] for r in both), requests_median=med([r[side]["requests"] for r in both]) if both else 0)
    bs_more = [r["route"] for r in both if script_of(r["bs"])["br"] > script_of(r["astro"])["br"]]
    bs_less = [r["route"] for r in both if script_of(r["bs"])["br"] < script_of(r["astro"])["br"]]
    def folder(d):
        """The static output folder without the /compare section itself (its pages and the assets only they load)."""
        if not d:
            return None
        root = Path(d)
        allf = [f for f in root.rglob("*") if f.is_file()]
        ref = lambda fs: {u.decode() for f in fs for u in re.findall(rb'(?:href|src)="(/[^"#?]+)"', f.read_bytes())}
        cmp_html = [f for f in allf if f.suffix == ".html" and f.relative_to(root).parts[0] == "compare"]
        other_html = [f for f in allf if f.suffix == ".html" and f not in cmp_html]
        only = ref(cmp_html) - ref(other_html)
        def skip(f):
            rel = f.relative_to(root)
            base = "/" + str(rel.with_suffix("") if f.suffix in (".br", ".gz") else rel)
            return rel.parts[0] == "compare" or base in only
        files = [f for f in allf if not skip(f)]
        pre = [f for f in files if f.suffix in (".br", ".gz")]
        return dict(bytes=sum(f.stat().st_size for f in files), files=len(files),
                    bytes_no_precompressed=sum(f.stat().st_size for f in files if f not in pre), files_no_precompressed=len(files) - len(pre))
    dist = dict(bs=folder(bs_dist), astro=folder(as_dist)) if bs_dist and as_dist else None
    return dict(dist=dist, method=("Per page: the HTML document as delivered, plus every same-origin stylesheet, script (module imports followed) and wasm module it loads. "
                        "Raw is the byte count of the file, gzip is gzip -9 and brotli is brotli quality 11 of those bytes, per file, summed. Fonts, images and the "
                        "/favicon requests are not counted. Inline <script> and <style> bytes are part of the HTML figure; script compared between the builds is external JS plus wasm plus inline script, brotli. Wasm modules are counted when the page lists them in its island manifest, although the browser fetches them only when the island hydrates."),
                pages=rows, summary=summary, bs_more_script=bs_more, bs_less_script=bs_less,
                bs_dist=str(bs_dist) if bs_dist else "", astro_dist=str(as_dist) if as_dist else "")


# ---------------------------------------------------------------- trees
EXPAND = {"pages", "layouts", "components", "islands", "lib", "scripts", "directives", "ondemand", "styles", "api"}
# the compare section itself (its pages and the snapshot) is left out of both trees, so the counts describe the twins
SKIP = {"src/pages/compare", "src/data/compare"}


def tree_rows(root, tops, root_files):
    """Flat, pre-ordered rows {depth, name, kind, files, code_files, code_loc, content_files, content_loc} for the project tree."""
    root = Path(root)

    def skipped(p):
        rel = str(p.relative_to(root))
        return any(rel == x or rel.startswith(x + "/") for x in SKIP)

    def stats(d):
        cf = cl = tf = tl = af = 0
        for f in sorted(d.rglob("*")):
            if not f.is_file() or f.name.startswith(".") or skipped(f):
                continue
            e = f.suffix
            if e in CODE_EXT and e != ".html":
                cf += 1
                cl += nlines(f.read_text("utf-8"))
            elif e in CONTENT_EXT:
                tf += 1
                tl += nlines(f.read_text("utf-8"))
            else:
                af += 1
        return dict(code_files=cf, code_loc=cl, content_files=tf, content_loc=tl, asset_files=af, files=cf + tf + af)

    rows = []

    def file_row(f, depth):
        e = f.suffix
        s = dict(code_files=0, code_loc=0, content_files=0, content_loc=0, asset_files=0, files=1)
        if e in CODE_EXT:
            s.update(code_files=1, code_loc=nlines(f.read_text("utf-8")))
        elif e in CONTENT_EXT:
            s.update(content_files=1, content_loc=nlines(f.read_text("utf-8")))
        else:
            s.update(asset_files=1)
        rows.append(dict(depth=depth, name=f.name, kind="file", **s))

    def walk(d, depth, open_all=False):
        kids = sorted([k for k in d.iterdir() if not k.name.startswith(".") and not skipped(k)], key=lambda k: (k.is_file(), k.name))
        for k in kids:
            if k.is_dir():
                rows.append(dict(depth=depth, name=k.name + "/", kind="dir", **stats(k)))
                inner = open_all or k.name in {"pages", "ondemand"}
                if inner or k.name in EXPAND or depth < 2 and k.name not in {"content", "data", "assets", "fonts", "gallery"}:
                    walk(k, depth + 1, inner)
            else:
                file_row(k, depth)

    for rf in root_files:
        if (root / rf).is_file():
            file_row(root / rf, 0)
    for t in tops:
        if (root / t).is_dir():
            rows.append(dict(depth=0, name=t + "/", kind="dir", **stats(root / t)))
            walk(root / t, 1)
    total = dict(code_files=0, code_loc=0, content_files=0, content_loc=0, asset_files=0, files=0)
    for rf in root_files:
        if (root / rf).is_file():
            f = root / rf
            total["files"] += 1
            if f.suffix in CODE_EXT:
                total["code_files"] += 1
                total["code_loc"] += nlines(f.read_text("utf-8"))
            else:
                total["content_files"] += 1
                total["content_loc"] += nlines(f.read_text("utf-8"))
    for t in tops:
        if (root / t).is_dir():
            s = stats(root / t)
            for k in total:
                total[k] += s[k]
    return dict(rows=rows, total=total)


# ---------------------------------------------------------------- views (exactly the shapes the pages decode)
def slim(w):
    return {k: w[k] for k in ("present", "html", "css", "js", "wasm", "total", "requests", "inline_css", "inline_js")}


def script_of(w):
    """Script a page runs: external JS, wasm modules and inline scripts (the inline part is also inside the HTML figure)."""
    return {k: w["js"][k] + w["wasm"][k] + w["inline_js"][k] for k in ("raw", "gzip", "br")}


def make_views(pages, entries, manifest):
    rows = []
    for p in pages:
        e = entries[p["slug"]]
        bl = sum(f["lines"] for pr in e["pairs"] for f in pr["bs"])
        al = sum(f["lines"] for pr in e["pairs"] for f in pr["astro"])
        bf = sum(len(pr["bs"]) for pr in e["pairs"])
        af = sum(len(pr["astro"]) for pr in e["pairs"])
        w = e["weight"]
        rows.append(dict(slug=p["slug"], route=p["route"], title=p["title"], feature=p["feature"], twin=p["twin"], server_only=p["server_only"],
                         pairs=len(e["pairs"]), bs_files=bf, bs_lines=bl, astro_files=af, astro_lines=al,
                         weighed=w["bs"]["present"] and w["astro"]["present"], bs_br=w["bs"]["total"]["br"], astro_br=w["astro"]["total"]["br"],
                         bs_script_br=script_of(w["bs"])["br"], astro_script_br=script_of(w["astro"])["br"]))
    pe = entries["project"]
    index = dict(astro_version=manifest["astro_version"], source_commit=manifest["source_commit"], source_date=manifest["source_date"],
                 weights_commit=manifest["weights_commit"], weights_date=manifest["weights_date"], pages=rows,
                 project_pairs=len(pe["pairs"]), project_bs_lines=sum(f["lines"] for pr in pe["pairs"] for f in pr["bs"]),
                 project_astro_lines=sum(f["lines"] for pr in pe["pairs"] for f in pr["astro"]),
                 bs_total=manifest["trees"]["bs"]["total"], astro_total=manifest["trees"]["astro"]["total"])
    tree = dict(bs=manifest["trees"]["bs"], astro=manifest["trees"]["astro"])
    W = manifest["weights"]
    wrows = []
    weighed = [r for r in W["pages"] if r["bs"]["present"] and r["astro"]["present"]]
    top = max([max(r["bs"]["total"]["br"], r["astro"]["total"]["br"]) for r in weighed] or [1])
    for r in weighed:
        bsS, asS = script_of(r["bs"]), script_of(r["astro"])
        wrows.append(dict(route=r["route"], slug=r["slug"], title=r["title"], bs=slim(r["bs"]), astro=slim(r["astro"]),
                          bs_script=bsS, astro_script=asS, more_script=bsS["br"] > asS["br"],
                          bs_pct=max(1, round(100 * r["bs"]["total"]["br"] / top)), astro_pct=max(1, round(100 * r["astro"]["total"]["br"] / top))))
    skipped = [dict(route=r["route"], title=r["title"], why="server build only" if r["server_only"] else ("no Astro twin" if not r["twin"] else "not in the static build"))
               for r in W["pages"] if not (r["bs"]["present"] and r["astro"]["present"])]
    # summary chart at the top of /compare/weight: script (brotli) and requests per page, bars scaled to the largest value
    stop = max([max(r["bs_script"]["br"], r["astro_script"]["br"]) for r in wrows] or [1]) or 1
    rtop = max([max(r["bs"]["requests"], r["astro"]["requests"]) for r in wrows] or [1]) or 1
    for r in wrows:
        r.update(bs_script_pct=max(1, round(100 * r["bs_script"]["br"] / stop)), astro_script_pct=max(1, round(100 * r["astro_script"]["br"] / stop)),
                 bs_req_pct=max(1, round(100 * r["bs"]["requests"] / rtop)), astro_req_pct=max(1, round(100 * r["astro"]["requests"] / rtop)))
    weight = dict(method=W["method"], rows=wrows, skipped=skipped, summary=W["summary"], more=W["bs_more_script"], less=W["bs_less_script"])
    return dict(index=index, tree=tree, weight=weight)


# ---------------------------------------------------------------- history (one point per measurement that changed something)
def history_point(W, commit, date):
    def side(k):
        s = W["summary"][k]
        return dict(script_median_br=s["script_median"]["br"], script_total_br=s["script_total"]["br"], total_median_br=s["median"]["br"],
                    wasm_total_br=s["wasm_total"]["br"], requests_median=s["requests_median"], requests_total=s["requests_total"], pages=s["pages"])
    return dict(date=date, commit=commit, bs=side("bs"), astro=side("astro"))


def history_view(points):
    """points plus the SVG line chart of the median page's script (brotli) for both builds; coordinates in a 600x160 box."""
    W_, H_, L, R, T, B = 600, 160, 44, 12, 10, 24
    n = len(points)
    top = max([max(p["bs"]["script_median_br"], p["astro"]["script_median_br"]) for p in points] or [1]) or 1
    top = ((top + 1999) // 2000) * 2000  # round up to 2 KB
    def xy(i, v):
        x = L + (0 if n < 2 else round((W_ - L - R) * i / (n - 1)))
        y = T + round((H_ - T - B) * (1 - v / top))
        return x, y
    def line(k):
        return " ".join("%d,%d" % xy(i, p[k]["script_median_br"]) for i, p in enumerate(points))
    ticks = [dict(y=xy(0, v)[1], label="%d KB" % (v // 1000)) for v in range(0, top + 1, top // 4 if top >= 4 else 1)]
    dots = [dict(x=xy(i, 0)[0], bs_y=xy(i, p["bs"]["script_median_br"])[1], astro_y=xy(i, p["astro"]["script_median_br"])[1], label=p["date"][5:16].replace("T", " "))
            for i, p in enumerate(points)]
    return dict(points=points, width=W_, height=H_, bs_line=line("bs"), astro_line=line("astro"), ticks=ticks, dots=dots, top_kb=top // 1000)


def same_measure(a, b):
    return a["bs"] == b["bs"] and a["astro"] == b["astro"]


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bs", help="demo tree to read (default: bloodstro-demo of git HEAD, exported; see --commit)")
    ap.add_argument("--astro", help="twin tree to read (default: astro-compare of git HEAD, exported)")
    ap.add_argument("--bs-dist")
    ap.add_argument("--astro-dist")
    ap.add_argument("--no-weights", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--commit", default="", help="commit the --bs/--astro trees were exported from (and, when measuring, the measured commit)")
    ap.add_argument("--date", default="", help="commit date of --commit")
    ap.add_argument("--cli", default="", help="commit the bloodstro CLI of the measured build was built from (cached in ~/.cache/bs-compare/cli/<commit>)")
    ap.add_argument("--out", action="append", help="output dirs (default: <bs>/src/data/compare and <astro>/src/data/compare)")
    a = ap.parse_args()
    outs = [Path(o) for o in a.out] if a.out else [DEV / "bloodstro-demo/src/data/compare", DEV / "astro-compare/src/data/compare"]
    if not a.bs or not a.astro:
        # default (the demo build hook): the COMMITTED files of HEAD, never the working tree, so every snapshot names a real commit
        if a.bs or a.astro or a.commit:
            sys.exit("snapshot.py: give --bs, --astro and --commit together, or none of them (HEAD)")
        head = Path(os.environ.get("BS_COMPARE_WS", Path.home() / ".cache/bs-compare")) / "head-src"
        tmp = head.with_name("head-src.tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        subprocess.run("git -C %s archive HEAD bloodstro-demo astro-compare | tar -x -C %s" % (DEV, tmp), shell=True, check=True)
        head.mkdir(parents=True, exist_ok=True)
        subprocess.run(["rsync", "-a", "-c", "--delete", str(tmp) + "/", str(head) + "/"], check=True)
        shutil.rmtree(tmp, ignore_errors=True)
        a.bs, a.astro = str(head / "bloodstro-demo"), str(head / "astro-compare")
        a.commit = subprocess.run(["git", "-C", str(DEV), "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True).stdout.strip()
        a.date = subprocess.run(["git", "-C", str(DEV), "show", "-s", "--format=%cI", "HEAD"], capture_output=True, text=True).stdout.strip()
        if not a.bs_dist:
            a.no_weights = True  # nothing measured in this mode
    bs, ast = Path(a.bs).resolve(), Path(a.astro).resolve()
    bs_dist = Path(a.bs_dist) if a.bs_dist else bs / "dist"
    as_dist = Path(a.astro_dist) if a.astro_dist else ast / "dist-static"

    snap = Snap(outs)
    pages = []
    for p in pages_of(bs):
        route = p["link"]
        bs_page = find_page(bs, route, [".bstro", ".blood", ".mdx", ".md"], ["src/pages", "ondemand/pages"])
        as_page = find_page(ast, route, [".astro", ".ts", ".md", ".mdx"], ["src/pages", "src/ondemand"]) if p["twin"] else None
        if route == "/blog/why-static-first":
            bs_page = "src/pages/blog/[slug].bstro"
            as_page = "src/pages/blog/[slug].astro"
        pages.append(dict(route=route, slug=slug_of(route), title=p["title"], check=p["check"], feature=p["feature"], twin=p["twin"],
                          server_only=p["server_only"], bs_page=bs_page or "", astro_page=as_page or ""))

    # shared files: everything the Base layout pulls in, plus the libraries, styles, config, middleware, schema (shown once on /compare/project)
    base_bs = closure(bs, ["src/layouts/Base.bstro"], "bs")
    base_as = closure(ast, ["src/layouts/Base.astro"], "astro")
    libs_bs = sorted(str(f.relative_to(bs)) for f in (bs / "src/lib").glob("*.blood"))
    libs_as = sorted(str(f.relative_to(ast)) for f in (ast / "src/lib").glob("*.ts"))
    shared_bs = set(base_bs + libs_bs)
    shared_as = set(base_as + libs_as)

    def dir_files(root, route, dirs, exts):
        out = []
        for d in dirs:
            base = Path(root) / d / route.strip("/")
            if base.is_dir():
                for f in sorted(base.rglob("*")):
                    if f.suffix in exts and f.is_file():
                        out.append(str(f.relative_to(root)))
        return out

    for p in pages:
        sb = [p["bs_page"]] if p["bs_page"] else []
        sa = [p["astro_page"]] if p["astro_page"] else []
        if p["route"] in DIR_ROUTES:
            sb += [f for f in dir_files(bs, p["route"], ["src/pages"], {".bstro"}) if f not in sb]
            if p["twin"]:
                sa += [f for f in dir_files(ast, p["route"], ["src/pages"], {".astro"}) if f not in sa]
        ex = EXTRA_FILES.get(p["route"], dict(bs=[], astro=[]))
        sb += [f for f in ex["bs"] if exists(bs, f) and f not in sb]
        sa += [f for f in ex["astro"] if exists(ast, f) and f not in sa]
        bsf = [f for f in closure(bs, sb, "bs") if f not in shared_bs]
        asf = [f for f in closure(ast, sa, "astro") if f not in shared_as]
        p["bs_page"] = p["bs_page"] or (sb[0] if sb else "")
        p["astro_page"] = p["astro_page"] or (sa[0] if sa else "")
        p["pairs"] = pair_up(bs, bsf, ast, asf, snap)
        if p["route"] == "/sitemap-index.xml" and not asf:
            p["pairs"][0]["note"] = "Astro has no page file for this: the @astrojs/sitemap integration in astro.config.mjs generates sitemap-index.xml and sitemap-0.xml. Bloodstro writes both from two endpoint files and one library call."
        # shared files this page uses
        p["uses_shared"] = sorted(set(f for f in closure(bs, sb, "bs") if f in shared_bs))

    # project-level pairs (config, schema, middleware, actions, layout, styles, libraries)
    proj = []

    def project_pair(name, kind, bsf, asf, note=None):
        bsf = [f for f in bsf if exists(bs, f)]
        asf = [f for f in asf if exists(ast, f)]
        n = note if note is not None else note_for(kind, bs, bsf, ast, asf)
        proj.append(dict(name=name, kind=kind,
                         bs=[snap.rec("bs", bs, f) for f in bsf], astro=[snap.rec("astro", ast, f) for f in asf], note=n))

    project_pair("config", "config", ["bloodstro.config.blood"], ["astro.config.mjs"])
    project_pair("content schema", "schema", ["src/lib/posts.blood"], ["src/content.config.ts", "src/live.config.ts"])
    project_pair("middleware", "middleware", ["src/middleware.blood"], ["src/middleware.ts"])
    act_bs = [f for f in ["src/actions.blood"] if exists(bs, f)]
    act_as = [f for f in ["src/actions/index.ts", "src/actions.ts"] if exists(ast, f)]
    project_pair("actions", "actions", act_bs, act_as,
                 None if (act_bs or act_as) else "Neither project has an actions file yet (src/actions.blood, src/actions/index.ts).")
    project_pair("layout", "layout", ["src/layouts/Base.bstro"], ["src/layouts/Base.astro"])
    for f in base_bs:
        if f != "src/layouts/Base.bstro" and f.endswith(".bstro"):
            g = stem_of(f)
            project_pair(g, "component", with_siblings(bs, f, "bs"), [f"src/components/{g}.astro"])
    project_pair("posts library", "lib", ["src/lib/posts.blood"], ["src/lib/posts.ts"])
    project_pair("docs library", "lib", ["src/lib/docs.blood"], ["src/lib/docs.ts"])
    project_pair("global styles", "style", ["src/styles/global.css"], ["src/styles/global.css"])

    # weights
    old = None
    mp = outs[0] / "manifest.json"
    if mp.exists():
        old = json.loads(mp.read_text())
    if a.no_weights:
        weights = old["weights"] if old and old.get("weights") else weights_of(pages, None, None)
    else:
        weights = weights_of(pages, bs_dist if bs_dist.is_dir() else None, as_dist if as_dist.is_dir() else None)

    manifest = dict(
        astro_version=ASTRO_VERSION,
        # the commit whose files this snapshot holds, and the commit whose builds the weights were measured on
        # (demo_compare checks the files against the first and rebuilds the second)
        source_commit=a.commit, source_date=a.date,
        weights_commit=(old or {}).get("weights_commit", "") if a.no_weights else a.commit,
        weights_date=(old or {}).get("weights_date", "") if a.no_weights else a.date,
        weights_cli=(old or {}).get("weights_cli", "") if a.no_weights else a.cli,
        pages=pages, project=proj,
        trees=dict(
            bs=tree_rows(bs, ["src", "ondemand", "public"], ["bloodstro.config.blood"]),
            astro=tree_rows(ast, ["src", "public"], ["astro.config.mjs", "tsconfig.json", "package.json"])),
        weights=weights)

    if a.check:
        bad = []
        for o in outs:
            for sid, t in snap.files.items():
                f = o / "files" / sid
                if not f.is_file() or f.read_text("utf-8") != t:
                    bad.append(str(f))
        sys.exit(1 if bad else 0)

    # one data entry per compare page with the file texts inlined, read by the pages as a data collection at build time
    # (a .bstro page cannot import_raw source text: the compiler rewrites calls like slots.render( inside string literals too)
    def full(pr):
        return dict(pr, bs=[dict(f, text=snap.files[f["snap"]]) for f in pr["bs"]], astro=[dict(f, text=snap.files[f["snap"]]) for f in pr["astro"]])

    entries = {}
    wmap = {w["slug"]: w for w in (weights or {}).get("pages", [])}
    empty_w = dict(present=False, html=dict(ZERO), css=dict(ZERO), js=dict(ZERO), wasm=dict(ZERO), total=dict(ZERO), requests=0, inline_css=dict(ZERO), inline_js=dict(ZERO))
    for p in pages:
        w = wmap.get(p["slug"])
        wd = dict(bs={k: v for k, v in w["bs"].items() if k != "files"}, astro={k: v for k, v in w["astro"].items() if k != "files"}) if w else dict(bs=empty_w, astro=empty_w)
        entries[p["slug"]] = dict(p, pairs=[full(x) for x in p["pairs"]], weight=wd, project=False)
    entries["project"] = dict(route="", slug="project", title="Project files", check="", feature="", twin=True, server_only=False, bs_page="", astro_page="",
                              pairs=[full(x) for x in proj], uses_shared=[], weight=dict(bs=empty_w, astro=empty_w), project=True)

    views = make_views(pages, entries, manifest)
    hp = outs[0] / "history.json"
    hist = json.loads(hp.read_text())["points"] if hp.exists() else []
    if not a.no_weights and weights and weights["summary"]["bs"]["pages"]:
        pt = history_point(weights, a.commit, a.date)
        if not hist or not same_measure(hist[-1], pt):
            hist.append(pt)
    views["history"] = history_view(hist)
    for o in outs:
        o.mkdir(parents=True, exist_ok=True)
        for name, v in views.items():
            (o / f"{name}.json").write_text(json.dumps(v, indent=1) + "\n", encoding="utf-8")
        shutil.rmtree(o / "pages", ignore_errors=True)
        (o / "pages").mkdir(parents=True, exist_ok=True)
        for slug, e in entries.items():
            (o / "pages" / f"{slug}.json").write_text(json.dumps(e, indent=1) + "\n", encoding="utf-8")
        shutil.rmtree(o / "files", ignore_errors=True)
        (o / "files").mkdir(parents=True, exist_ok=True)
        for sid, t in snap.files.items():
            (o / "files" / sid).write_text(t, encoding="utf-8")
        (o / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    import importlib.util
    spec = importlib.util.spec_from_file_location("bs_compare_score", HERE / "score.py")
    score = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(score)
    sc = json.dumps(score.build(outs[0]), indent=1) + "\n"
    for o in outs:
        (o / "score.json").write_text(sc, encoding="utf-8")
    if outs[0].resolve() == (DEV / "bloodstro-demo/src/data/compare").resolve():
        (DEV / "_work").mkdir(exist_ok=True)
        (DEV / "_work/score.json").write_text(sc, encoding="utf-8")
    print(f"snapshot: {len(pages)} pages, {len(snap.files)} files, {len(proj)} project pairs -> " + ", ".join(str(o) for o in outs))


if __name__ == "__main__":
    main()
