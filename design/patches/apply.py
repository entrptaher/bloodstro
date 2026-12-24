#!/usr/bin/env python3
"""design-agent patch for files owned by demo-agent. Idempotent.
usage: python3 design/patches/apply.py <bloodstro-demo dir> <astro-compare dir>
then:  python3 design/site/gen-bench.py   (writes verdict/win/note into both bench.json)
Adds: bench verdict stamps + per-tab footnote + no-JS panel headings, parity status drops (pass/partial/fail),
/showcase index page (+ nav link), favicon/manifest links. Visual CSS and public/ assets already live in the repo."""
import sys, pathlib
D, A = map(pathlib.Path, sys.argv[1:3])
ONLY = sys.argv[3] if len(sys.argv) > 3 else ""   # "showcase": only the new pages and the nav link (no edits to files other agents own)
def sub(p, old, new, marker=None):
    s = p.read_text()
    if (marker or new) in s: return
    assert old in s, f"{p}: anchor not found: {old[:60]}"
    p.write_text(s.replace(old, new, 1))

if ONLY != "showcase":
    # ---- Blood data types
    sub(D/"src/lib/posts.blood", "pub struct BenchRow {\n    name: str\n", "pub struct BenchRow {\n    name: str\n    verdict: str\n    win: bool\n")
    sub(D/"src/lib/posts.blood", "pub struct BenchTab {\n    id: str\n    label: str\n", "pub struct BenchTab {\n    id: str\n    label: str\n    note: str\n")

    # ---- bench card markup: verdict stamp next to the row name, footnote per tab, heading per panel (shown only without JS)
    sub(D/"src/islands/BenchCard.bstro", '<span class="k">{r.name}</span>', '<span class="k">{r.name}<em class={if r.win { "vd" } else { "vd loss" }}>{r.verdict}</em></span>')
    sub(D/"src/islands/BenchCard.bstro", 'data-bs={"p-${t.id}"}>{t.rows.map', 'data-bs={"p-${t.id}"}><h3 class="ph">{t.label}</h3>{t.rows.map')
    sub(D/"src/islands/BenchCard.bstro", '</div> }}</div> }}\n</div>', '</div> }}<p class="fn">{t.note}</p></div> }}\n</div>')
    sub(A/"src/components/BenchCard.astro", '<span class="k">{r.name}</span>', '<span class="k">{r.name}<em class={r.win ? \'vd\' : \'vd loss\'}>{r.verdict}</em></span>')
    sub(A/"src/components/BenchCard.astro", "data-panel={t.id}>{t.rows.map", "data-panel={t.id}><h3 class=\"ph\">{t.label}</h3>{t.rows.map")
    sub(A/"src/components/BenchCard.astro", "</div>)}</div>)}\n</bench-card>", "</div>)}<p class=\"fn\">{t.note}</p></div>)}\n</bench-card>")

    # ---- parity table: status drop in the checks cell, row class ok / part / bad
    sub(D/"src/pages/index.bstro", '<tr class={if r.ok { "ok" } else { "bad" }}>', '<tr class={if r.ok { "ok" } else if r.passed > 0 { "part" } else { "bad" }}>')
    sub(D/"src/pages/index.bstro", '<td title={r.check}>{r.passed}/{r.total}</td>', '<td title={r.check}><svg class={if r.ok { "st pass" } else if r.passed > 0 { "st partial" } else { "st fail" }} aria-hidden="true" focusable="false"><use href={if r.ok { "/icons.svg#pass" } else if r.passed > 0 { "/icons.svg#partial" } else { "/icons.svg#fail" }}/></svg>{r.passed}/{r.total}</td>')
    sub(A/"src/pages/index.astro", "<tr class={r.ok ? 'ok' : 'bad'}>", "<tr class={r.ok ? 'ok' : r.passed > 0 ? 'part' : 'bad'}>")
    sub(A/"src/pages/index.astro", "<td title={r.check}>{r.passed}/{r.total}</td>", "<td title={r.check}><svg class={r.ok ? 'st pass' : r.passed > 0 ? 'st partial' : 'st fail'} aria-hidden=\"true\" focusable=\"false\"><use href={r.ok ? '/icons.svg#pass' : r.passed > 0 ? '/icons.svg#partial' : '/icons.svg#fail'} /></svg>{r.passed}/{r.total}</td>")

    # ---- favicon set in <head>
    LK = '<link rel="icon" type="image/svg+xml" href="/favicon.svg" />'
    EXTRA = LK + '\n    <link rel="icon" href="/favicon.ico" sizes="48x48" />\n    <link rel="apple-touch-icon" href="/apple-touch-icon.png" />\n    <link rel="manifest" href="/site.webmanifest" />\n    <meta name="theme-color" content="#0a0a0a" />'
    sub(D/"src/layouts/Base.bstro", LK, EXTRA, "apple-touch-icon")
    sub(A/"src/layouts/Base.astro", LK, EXTRA, "apple-touch-icon")


# ---- showcase page + nav entry
if not (D/"src/pages/showcase.bstro").exists(): (D/"src/pages/showcase.bstro").write_text('''---
import Base from "../layouts/Base.bstro"
let par = site.lib.posts.parity_of(import_raw("../data/parity.json"))
---
<Base title="Showcase" description="Every parity page of the demo with its icon, what it shows and its Astro check status.">
  <h1>Showcase</h1>
  <p class="show-sum">{par.passed} of {par.total} checks pass. Each card is a page with an Astro 7.5.3 twin (or a page that only Bloodstro serves); the drop shows the check result and the pixel diff against the twin.</p>
  <ul class="show">
    {par.pages.map { r => <li class={if r.ok { "ok" } else if r.passed > 0 { "part" } else { "bad" }}><svg class="ic" aria-hidden="true" focusable="false"><use href={"/icons.svg#c-${r.check}"}/></svg><h3><a href={r.link}>{r.title}</a></h3><p>{r.feature}</p><span class="stat"><svg class={if r.ok { "st pass" } else if r.passed > 0 { "st partial" } else { "st fail" }} aria-hidden="true" focusable="false"><use href={if r.ok { "/icons.svg#pass" } else if r.passed > 0 { "/icons.svg#partial" } else { "/icons.svg#fail" }}/></svg>{r.passed}/{r.total} checks, diff {r.diff}</span></li> }}
  </ul>
</Base>
''')
if not (A/"src/pages/showcase.astro").exists(): (A/"src/pages/showcase.astro").write_text('''---
import Base from '../layouts/Base.astro';
import par from '../data/parity.json';
---
<Base title="Showcase" description="Every parity page of the demo with its icon, what it shows and its Astro check status.">
  <h1>Showcase</h1>
  <p class="show-sum">{par.passed} of {par.total} checks pass. Each card is a page with an Astro 7.5.3 twin (or a page that only Bloodstro serves); the drop shows the check result and the pixel diff against the twin.</p>
  <ul class="show">
    {par.pages.map((r) => <li class={r.ok ? 'ok' : r.passed > 0 ? 'part' : 'bad'}><svg class="ic" aria-hidden="true" focusable="false"><use href={`/icons.svg#c-${r.check}`} /></svg><h3><a href={r.link}>{r.title}</a></h3><p>{r.feature}</p><span class="stat"><svg class={r.ok ? 'st pass' : r.passed > 0 ? 'st partial' : 'st fail'} aria-hidden="true" focusable="false"><use href={r.ok ? '/icons.svg#pass' : r.passed > 0 ? '/icons.svg#partial' : '/icons.svg#fail'} /></svg>{r.passed}/{r.total} checks, diff {r.diff}</span></li>)}
  </ul>
</Base>
''')
sub(D/"src/components/Header.bstro", '("/search", "Search", "search")', '("/showcase", "Showcase", "showcase"), ("/search", "Search", "search")')
sub(A/"src/components/Header.astro", "['/search', 'Search', 'search']", "['/showcase', 'Showcase', 'showcase'], ['/search', 'Search', 'search']")
print("applied")
