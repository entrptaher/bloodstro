#!/usr/bin/env python3
"""SCORE #9: per-page CSS. Splits global.css (design/split_css.py) and Adds stylesheet imports so each page loads the shared core (global.css, from Base) plus only
the feature files it uses (design/split_css.py writes them). Idempotent. Run from the repo root:
  python3 design/patches/css_split.py            (repo)   or   python3 design/patches/css_split.py ~/.cache/bs-design (workspace)
Needs are measured, not guessed: design/scripts/cssusage.py + cssneeds.py on a built site."""
import pathlib, re, sys, subprocess
REPO = pathlib.Path(__file__).resolve().parents[2]
R = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else REPO   # repo root, or a workspace with demo/ + astro/
D, A = (R / "bloodstro-demo", R / "astro-compare") if not (R / "demo").exists() else (R / "demo", R / "astro")
subprocess.run([sys.executable, str(REPO / "design/split_css.py"), str(R)], check=True)
DEMO = ["demo"]
FILES = {  # path -> buckets
 # Bloodstro
 D/"src/components/PostCard.bstro": ["cards"], D/"src/components/TagList.bstro": ["cards"], D/"src/components/Article.bstro": ["post"],
 D/"src/islands/BenchCard.bstro": ["bench"], D/"src/islands/Search.bstro": ["search"], D/"src/islands/Counter.bstro": DEMO,
 D/"src/layouts/Md.bstro": ["post"], D/"src/layouts/Docs.bstro": ["post", "docs", "search"],
 D/"src/pages/index.bstro": ["home"], D/"src/pages/showcase.bstro": ["showcase"], D/"src/pages/404.bstro": ["notfound"],
 D/"src/pages/hooks.bstro": ["post", "demo"], D/"src/pages/compare/weight.bstro": ["home", "bench", "demo"], D/"src/pages/compare/index.bstro": ["home", "demo"],
 # Astro twin
 A/"src/components/PostCard.astro": ["cards"], A/"src/components/TagList.astro": ["cards"],
 A/"src/components/BenchCard.astro": ["bench"], A/"src/components/Search.astro": ["search"], A/"src/components/Counter.astro": DEMO,
 A/"src/layouts/Md.astro": ["post"], A/"src/pages/blog/[slug].astro": ["post"],
 A/"src/pages/index.astro": ["home"], A/"src/pages/showcase.astro": ["showcase"], A/"src/pages/404.astro": ["notfound"],
 A/"src/pages/compare/weight.astro": ["home", "bench", "demo"], A/"src/pages/compare/index.astro": ["home", "demo"],
}
for base, ext in ((D, ".bstro"), (A, ".astro")):  # every feature demo page: demo.css
    for rel in ["about", "data", "directives", "fonts", "gallery/index", "hello", "fr/hello", "paginate/[...page]", "routes/index", "routes/about",
                "routes/[slug]", "routes/[...rest]", "routes/docs/intro", "routes/docs/[...rest]", "scripts", "slots", "styles/index",
                "transitions/index", "transitions/[slug]", "compare/[slug]", "compare/tree"]:
        FILES.setdefault(base / "src/pages" / (rel + ext), DEMO)
for p in (D / "ondemand/pages").glob("*.bstro"): FILES.setdefault(p, DEMO)
for p in (A / "src/ondemand").glob("*.astro"): FILES.setdefault(p, DEMO)

def styles_rel(p):
    # ondemand pages are copied into src/pages by the server build (Bloodstro) / live in src/ondemand (Astro)
    if "ondemand/pages" in str(p): depth = len(p.relative_to(D / "ondemand/pages").parts) - 1 + 1
    else:
        src = D / "src" if str(p).startswith(str(D)) else A / "src"
        depth = len(p.relative_to(src).parts) - 1
    return "../" * depth + "styles/"

n = 0
for p, buckets in FILES.items():
    if not p.exists(): print("skip (missing)", p.relative_to(R)); continue
    s = p.read_text()
    astro = p.suffix == ".astro"
    lines = [f"import '{styles_rel(p)}{b}.css';" if astro else f'import "{styles_rel(p)}{b}.css"' for b in buckets]
    lines = [l for l in lines if l not in s]
    if not lines: continue
    if s.startswith("---\n"): s = "---\n" + "\n".join(lines) + "\n" + s[4:]
    else: s = "---\n" + "\n".join(lines) + "\n---\n" + s
    p.write_text(s); n += 1
print("files changed:", n)
