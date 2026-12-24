#!/usr/bin/env python3
"""Splits design/site/global.src.css (the one source of the Field Notes stylesheet) into a small shared core plus
per-feature files, written identically to bloodstro-demo/src/styles/ and astro-compare/src/styles/:

  global.css    core: tokens, fonts, base type, header/nav, footer, stamps, code, blood motif   (Base layout)
  home.css      hero, parity table, tag cloud                                                     (pages/index)
  bench.css     benchmark card                                                                    (BenchCard)
  cards.css     post cards, tag lists, reading-time bars                                          (PostCard, TagList)
  post.css      article, TOC, prose, callouts, reading progress, highlight tokens                 (Article, Post/Md/Docs layouts)
  docs.css      docs theme                                                                        (Docs layout)
  showcase.css  showcase cards                                                                    (pages/showcase)
  notfound.css  404 scene                                                                         (pages/404)
  search.css    search box and results                                                            (Search island, pages/search)
  demo.css      feature demo pages (routes, i18n, directives, cookies, ...)                       (those pages)

Each rule goes to the bucket of its selector; selector lists that span buckets are split per selector, @media/@supports
blocks are split per bucket (same condition), @keyframes go with the bucket whose rules use them (core when shared).
Within a bucket the source order is kept. Run after editing the source: python3 design/split_css.py"""
import re, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "design/site/global.src.css"
TARGET = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT   # a repo root or a workspace with bloodstro-demo/ + astro-compare/ (or demo/ + astro/)
OUTS = [TARGET / d / "src/styles" for d in (("bloodstro-demo", "astro-compare") if not (TARGET / "demo").exists() else ("demo", "astro"))]
ORDER = ["global", "home", "bench", "cards", "post", "docs", "showcase", "notfound", "search", "demo"]
B = [  # first match wins; tested against one selector (no commas)
 ("docs", r"\.docs|\.bs-aside|\.bs-tabs"),
 ("bench", r"\.bench\b|\.tabs\b|\.panel\b|\.row\b|(^|[\s>])\.k\b|\.bar\b|\.trk\b|\.vd\b|\.fn\b|\.ph\b|\.note\b"),
 ("home", r"\.hero\b|\.cloud\b|(?<!not\()\.parity\b|\.pnote\b"),
 ("cards", r"\.card\b|\.tags\b|\.rt\b"),
 ("showcase", r"\.show\b|\.show-"),
 ("notfound", r"\.scene\b|\.tape\b"),
 ("search", r"\[role=\"?search\"?\]|site-search|input\[type=\"?search\"?\]|ul\[aria-live\]"),
 ("post", r"^article\b|\barticle[\s:>]|\.toc\b|\.prose\b|\.callout\b|\.tok-|pre\.bs-code|\.bank-table\b"),
 ("demo", r"\.cmp-|\.vt-|\.dir\b|\.dir-|\.routes\b|\.route-kind|\.pg-|\.ck-|\.lang\b|\.notes\b|\.splat|\.swatches|\.sw\b|\.sw-grid|\.greet|\.btn-red|\.cache-log|\.c-miss|\.c-stale|\.ledger|\.bank|\.thumb\b|\.contact|\.lede\b|\.shot\b|\.quote\b|output\b|button\[aria-label=\"?(Increment|Decrement)"),
]
def bucket(sel):
    s = sel.strip()
    for name, rx in B:
        if re.search(rx, s): return name
    return "global"

def parse(css, i=0, end=None):
    """-> list of ('rule', sel, body) | ('block', prelude, [children]) | ('at', text) | ('comment', text)"""
    out = []; n = len(css)
    while i < n:
        if css.startswith("/*", i):
            j = css.index("*/", i) + 2; out.append(("comment", css[i:j])); i = j; continue
        if css[i] == "}": return out, i + 1
        if css[i].isspace(): i += 1; continue
        # read prelude up to { or ; (respecting strings and parens)
        j = i; depth = 0; q = None
        while j < n:
            c = css[j]
            if q:
                if c == "\\": j += 2; continue
                if c == q: q = None
            elif c in "\"'": q = c
            elif c == "(": depth += 1
            elif c == ")": depth -= 1
            elif depth == 0 and c in "{;": break
            j += 1
        pre = css[i:j].strip()
        if j >= n: break
        if css[j] == ";": out.append(("at", pre + ";")); i = j + 1; continue
        if pre.startswith("@") and not pre.startswith("@font-face") and not pre.startswith("@keyframes") and not pre.startswith("@page"):
            kids, i = parse(css, j + 1); out.append(("block", pre, kids)); continue
        # rule or keyframes/font-face: body up to matching }
        k = j + 1; d = 1; q = None
        while k < n and d:
            c = css[k]
            if q:
                if c == "\\": k += 2; continue
                if c == q: q = None
            elif c in "\"'": q = c
            elif c == "{": d += 1
            elif c == "}": d -= 1
            k += 1
        out.append(("rule", pre, css[j + 1:k - 1])); i = k
    return out, i

def split_sel(sel):
    parts, depth, cur = [], 0, ""
    for c in sel:
        if c == "(": depth += 1
        if c == ")": depth -= 1
        if c == "," and depth == 0: parts.append(cur.strip()); cur = ""
        else: cur += c
    return parts + [cur.strip()]

def distribute(nodes, buckets, wrap, kf_use):
    for t in nodes:
        if t[0] == "comment":
            continue
        if t[0] == "at":
            buckets["global"].append(wrap(t[1])); continue
        if t[0] == "block":
            pre, kids = t[1], t[2]
            sub = {b: [] for b in ORDER}
            distribute(kids, sub, lambda x: x, kf_use)
            for b in ORDER:
                if sub[b]: buckets[b].append(wrap(pre + "{" + "".join(sub[b]) + "}"))
            continue
        sel, body = t[1], t[2]
        if sel.startswith("@keyframes"):
            name = sel.split()[1]
            buckets[kf_use.get(name, "global")].append(wrap(sel + "{" + body.strip() + "}")); continue
        if sel.startswith("@"):
            buckets["global"].append(wrap(sel + "{" + body.strip() + "}")); continue
        groups = {}
        for s in split_sel(sel): groups.setdefault(bucket(s), []).append(s)
        for b, ss in groups.items(): buckets[b].append(wrap(",".join(ss) + "{" + body.strip() + "}"))

def keyframe_users(nodes, acc):
    for t in nodes:
        if t[0] == "block": keyframe_users(t[2], acc)
        elif t[0] == "rule" and not t[1].startswith("@"):
            names = re.findall(r"animation(?:-name)?\s*:\s*([^;]+)", t[2])
            for v in names:
                for w in re.findall(r"[A-Za-z_][\w-]*", v):
                    for s in split_sel(t[1]): acc.setdefault(w, set()).add(bucket(s))

def main():
    css = SRC.read_text()
    nodes, _ = parse(css)
    acc = {}; keyframe_users(nodes, acc)
    kf_use = {k: (next(iter(v)) if len(v) == 1 else "global") for k, v in acc.items()}
    buckets = {b: [] for b in ORDER}
    distribute(nodes, buckets, lambda x: x, kf_use)
    head = "/* generated by design/split_css.py from design/site/global.src.css; edit the source, then run the script */\n"
    for out in OUTS:
        for b in ORDER:
            body = "\n".join(buckets[b]) + "\n"
            (out / f"{b}.css").write_text(head + body)
    for b in ORDER: print(f"{b:9s} {sum(len(x) for x in buckets[b]):6d} bytes, {len(buckets[b])} rules")
main()
