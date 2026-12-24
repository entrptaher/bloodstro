#!/usr/bin/env python3
"""Reference implementation of build-time unused-CSS removal (SCORE #9), for compiler-agent / build-agent to port to Blood.

Per page: collect the tokens the page can ever match (tag names, class names, ids, attribute names in the HTML, plus every
identifier-like word in the page's scripts, inline and linked, so classes/attributes toggled by islands survive), then keep
a selector only if every class, id, tag and attribute it names is in that set. Conservative on purpose (PurgeCSS-style token
presence, no structural matching): pseudo-classes/elements are ignored, :not(...)/:is(...)/:where(...)/:has(...) arguments
are ignored, :root/html/body/* always pass. @media/@supports recurse; @keyframes are kept when a kept rule names them;
@font-face is kept when a kept rule uses its family (or always, with --keep-fonts).

usage: css_prune.py <dist> [--write <outdir>] [--apply] | <dist> --modules [--inline-max 4096]   prints brotli bytes per page before/after (median, max).
--apply rewrites the dist in place: each page links one pruned stylesheet /_pruned/<page>.css (for screenshot checks)."""
import sys, os, re, glob, statistics, brotli
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
src = open(os.path.join(os.path.dirname(__file__), "..", "split_css.py")).read().replace("\nmain()\n", "\n")
NS = {"__file__": os.path.join(os.path.dirname(__file__), "..", "split_css.py")}; exec(compile(src, "split_css", "exec"), NS)
parse, split_sel = NS["parse"], NS["split_sel"]

WORD = re.compile(r"[A-Za-z_][\w-]*")
def page_tokens(dist, html):
    toks = set(["html", "body", ":root", "*"])
    for tag, attrs in re.findall(r"<([a-zA-Z][\w-]*)([^>]*)>", html):
        toks.add("t:" + tag.lower())
        for name, val in re.findall(r'([\w:-]+)(?:\s*=\s*"([^"]*)")?', attrs):
            toks.add("a:" + name.lower())
            if name == "class": toks.update("c:" + c for c in val.split())
            if name == "id": toks.add("i:" + val)
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, re.S)
    for s in re.findall(r'<script[^>]+src="([^"]+)"', html) + re.findall(r'<link[^>]+rel="modulepreload"[^>]+href="([^"]+)"', html):
        p = os.path.join(dist, s.split("?")[0].lstrip("/"))
        if os.path.exists(p): scripts.append(open(p, encoding="utf8", errors="ignore").read())
    # island binaries: Blood islands are wasm; class names they set live in their data section
    for w in re.findall(r'"(/[^"]+\.wasm)"', html):
        p = os.path.join(dist, w.lstrip("/"))
        if os.path.exists(p): scripts.append(" ".join(x.decode() for x in re.findall(rb"[\x20-\x7e]{2,}", open(p, "rb").read())))
    for s in scripts:
        for w in WORD.findall(s): toks.update(("c:" + w, "i:" + w, "a:" + w.lower(), "t:" + w.lower()))
    return toks

STRIP_FN = re.compile(r":(not|is|where|has|nth-[a-z-]+|lang|dir)\((?:[^()]|\([^()]*\))*\)")
STRIP_PSEUDO = re.compile(r"::?[a-zA-Z-]+")
def selector_needs(sel):
    s = STRIP_FN.sub("", sel)
    attrs = []
    def keep_attr(m): attrs.append(m.group(1).lower()); return " "
    s = re.sub(r"\[([\w:-]+)[^\]]*\]", keep_attr, s)
    s = STRIP_PSEUDO.sub("", s)
    need = {"a:" + a for a in attrs}
    for m in re.finditer(r"\.([\w-]+)|#([\w-]+)|(?<![\w.#:-])([a-zA-Z][\w-]*)", s):
        c, i, t = m.groups()
        if False: pass
        elif c: need.add("c:" + c)
        elif i: need.add("i:" + i)
        elif t and t.lower() not in ("html", "body"): need.add("t:" + t.lower())
    return need

def collect(nodes, toks, kept_text):
    """pass 1: bodies of the rules that stay (to decide @keyframes and @font-face)."""
    for t in nodes:
        if t[0] == "block": collect(t[2], toks, kept_text)
        elif t[0] == "rule" and not t[1].startswith("@"):
            if any(selector_needs(x) <= toks for x in split_sel(t[1])): kept_text.append(t[2])

def emit(nodes, toks, used, keep_fonts):
    out = []
    for t in nodes:
        if t[0] == "comment": continue
        if t[0] == "at": out.append(t[1]); continue
        if t[0] == "block":
            sub = emit(t[2], toks, used, keep_fonts)
            if sub: out.append(t[1] + "{" + sub + "}")
            continue
        sel, body = t[1], t[2]
        if sel.startswith("@keyframes"):
            if re.search(r"(?<![\w-])" + re.escape(sel.split()[1]) + r"(?![\w-])", used): out.append(sel + "{" + body + "}")
            continue
        if sel.startswith("@font-face"):
            fam = re.search(r'font-family:\s*"?([^";]+)"?', body)
            if keep_fonts or (fam and fam.group(1) in used): out.append(sel + "{" + body + "}")
            continue
        if sel.startswith("@"): out.append(sel + "{" + body + "}"); continue
        keep = [x for x in split_sel(sel) if selector_needs(x) <= toks]
        if keep: out.append(",".join(keep) + "{" + body + "}")
    return "".join(out)

def css_of(dist, html):
    out = []
    for href in re.findall(r'<link[^>]+rel="?stylesheet"?[^>]*href="([^"]+)"', html):
        p = os.path.join(dist, href.split("?")[0].lstrip("/"))
        if os.path.exists(p): out.append(open(p, encoding="utf8").read())
    out += re.findall(r"<style[^>]*>(.*?)</style>", html, re.S)
    return "\n".join(dict.fromkeys(out))

def main():
    dist = sys.argv[1]; wr = sys.argv[sys.argv.index("--write") + 1] if "--write" in sys.argv else None
    before, after = [], []
    for f in glob.glob(os.path.join(dist, "**", "*.html"), recursive=True):
        html = open(f, encoding="utf8", errors="ignore").read()
        css = css_of(dist, html)
        if not css: continue
        nodes, _ = parse(css); toks = page_tokens(dist, html)
        kept = []; collect(nodes, toks, kept)
        used = " ".join(kept) + " " + " ".join(re.findall(r"--[\w-]+:[^;}]*", css))   # custom properties may carry font stacks
        pr = emit(nodes, toks, used, "--keep-fonts" in sys.argv)
        b0, b1 = len(brotli.compress(css.encode(), quality=11)), len(brotli.compress(pr.encode(), quality=11))
        before.append(b0); after.append(b1)
        if "--apply" in sys.argv:
            rel = os.path.relpath(f, dist).replace(os.sep, "_") + ".css"; os.makedirs(os.path.join(dist, "_pruned"), exist_ok=True)
            open(os.path.join(dist, "_pruned", rel), "w").write(pr)
            h2 = re.sub(r'<link[^>]+rel="?stylesheet"?[^>]*>', "", html, count=0)
            h2 = re.sub(r"<style[^>]*>.*?</style>", "", h2, flags=re.S)
            open(f, "w").write(h2.replace("</head>", f'<link rel="stylesheet" href="/_pruned/{rel}"></head>', 1))
        if wr:
            p = os.path.join(wr, os.path.relpath(f, dist) + ".css"); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(pr)
    print(f"{len(before)} pages  brotli per page: before median {statistics.median(before)/1024:.1f} KB max {max(before)/1024:.1f}  ->  after median {statistics.median(after)/1024:.1f} KB max {max(after)/1024:.1f}")
def modules(dist, inline_max):
    """The lead's chosen form (REQUESTS 4f36e14): every shared stylesheet is pruned against the union of the tokens of the
    pages that link it; a pruned module under inline_max bytes is inlined into those pages, the rest stay files."""
    users, toks_of = {}, {}
    for f in glob.glob(os.path.join(dist, "**", "*.html"), recursive=True):
        html = open(f, encoding="utf8", errors="ignore").read()
        hrefs = re.findall(r'<link[^>]+rel="?stylesheet"?[^>]*href="([^"]+)"', html)
        if not hrefs: continue
        toks_of[f] = page_tokens(dist, html)
        for h in hrefs: users.setdefault(h.split("?")[0], []).append(f)
    out, page_bytes = {}, {}
    for h, pages in sorted(users.items()):
        p = os.path.join(dist, h.lstrip("/"))
        if not os.path.exists(p): continue
        css = open(p, encoding="utf8").read(); nodes, _ = parse(css)
        toks = set().union(*(toks_of[x] for x in pages))
        kept = []; collect(nodes, toks, kept)
        used = " ".join(kept) + " " + " ".join(re.findall(r"--[\w-]+:[^;}]*", css))
        pr = emit(nodes, toks, used, False)
        br0, br1 = len(brotli.compress(css.encode(), quality=11)), len(brotli.compress(pr.encode(), quality=11))
        inline = len(pr.encode()) < inline_max
        out[h] = (len(css), len(pr), br0, br1, len(pages), inline)
        for x in pages: page_bytes.setdefault(x, [0, 0]); page_bytes[x][0] += br0; page_bytes[x][1] += br1
    for h, (r0, r1, b0, b1, n, inl) in out.items():
        print(f"{h:40s} {n:3d} pages  raw {r0:6d} -> {r1:6d}  br {b0:5d} -> {b1:5d}  {'inline' if inl else 'file'}")
    v0 = sorted(a for a, b in page_bytes.values()); v1 = sorted(b for a, b in page_bytes.values())
    print(f"per page (sum of brotli module sizes): median {statistics.median(v0)/1024:.1f} -> {statistics.median(v1)/1024:.1f} KB, max {max(v0)/1024:.1f} -> {max(v1)/1024:.1f} KB; files per page median {statistics.median(sum(1 for h in out if x in users[h] and not out[h][5]) for x in page_bytes)}")

if "--modules" in sys.argv:
    modules(sys.argv[1], int(sys.argv[sys.argv.index("--inline-max") + 1]) if "--inline-max" in sys.argv else 4096)
else:
    main()
