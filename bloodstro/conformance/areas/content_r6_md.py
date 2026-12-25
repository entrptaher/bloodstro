"""U5 markdown options (shikiConfig themes/defaultColor/langs/langAlias, gfm, remarkRehype, syntaxHighlight
prism/shiki/false) and config-driven page .md hooks vs Astro 7.5.3."""
from lib import *

AREA = "content_r6_md"
SUSPECT = "content/src/satteri.blood, cli/src/gen.blood (md_hooked_page_bstro)"

CITE_CFG = "https://docs.astro.build/en/reference/configuration-reference/#markdown (Astro 7.5.3 Sätteri processor)"
CITE_HOOKS = "https://docs.astro.build/en/guides/markdown-content/#markdown-plugins"

CODE_MD = """# Syntax *demo*

```js
const x = { a: 1 };
```

```customrust
fn main() { let y = 2; }
```

| a | b |
|---|---|
| 1 | 2 |

~~gone~~
"""

RUST_MD = """## Rust block

```rust
fn add(a: u32, b: u32) -> u32 { a + b }
```
"""

PLAIN_MD = """### Plain code

```js
const x = { a: 1 };
```
"""

GFM_MD = """## GFM switch

| a | b |
|---|---|
| 1 | 2 |

~~gone~~
"""

HOOK_MD = """# Intro SHOUT

SHOUT here

## Intro

| a | b |
|---|---|
| 1 | 2 |
"""

ASTRO_HOOK_PLUGINS = """
import { satteri } from '@astrojs/markdown-satteri';
const loud = { name: 'loud', text(node, ctx) { if (node.value.includes('SHOUT')) ctx.replaceNode(node, { type: 'text', value: node.value.replace('SHOUT', 'LOUD') }); } };
const custom = () => {
  const seen = {};
  const textOf = (n) => n.type === 'text' ? n.value : (n.children || []).map(textOf).join('');
  return {
    name: 'custom',
    element: { filter: [], visit(node, ctx) {
      if (/^h[1-6]$/.test(node.tagName)) {
        const base = 's' + node.tagName[1] + '-' + textOf(node).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
        const k = seen[base] = (seen[base] ?? -1) + 1;
        ctx.setProperty(node, 'id', k ? base + '-' + k : base);
      } else if (node.tagName === 'table') {
        ctx.wrapNode(node, { type: 'element', tagName: 'div', properties: { className: ['tw'] }, children: [] });
      }
    } },
  };
};
"""

BLOOD_HOOK_FNS = r'''
pub fn loud(t: str) -> str { t.replace("SHOUT", "LOUD") }
pub fn wrap_tables(h: str) -> str { h.replace("<table>", "<div class=\"tw\"><table>").replace("</table>", "</table></div>") }
pub fn ids(text: str, depth: u64) -> str { "s${depth}-${bloodstro.content.heading_slug(text)}" }

pub fn markdown_hooks() -> bloodstro.content.MarkdownHooks {
    bloodstro.content.MarkdownHooks { source: [loud], html: [wrap_tables], heading_id: .Some(ids) }
}
'''


def blood_cfg(extra_fns, md_expr=None):
    parts = ["namespace site.config", "", "pub fn config() -> bloodstro.rt.Config {",
             "    bloodstro.rt.Config {", '        site: "https://fixture.test"', "        output: .Static", "    }", "}", ""]
    if extra_fns:
        parts.append(extra_fns)
    if md_expr is not None:
        parts.append("pub fn markdown() -> bloodstro.content.MarkdownConfig {\n    " + md_expr + "\n}\n")
    return "\n".join(parts)


def main_of(html):
    if html is None:
        return None
    t = html.replace("<!DOCTYPE html><meta charset=\"utf-8\">", "").replace("<!DOCTYPE html>", "")
    return t.strip()


def strip_ansi(t):
    return re.sub(r"\x1b\[[0-9;]*m", "", t or "")


class _BuildFailSuite:
    def __init__(self, site, astro_check, astro_run):
        self.site = site
        self.astro_check = astro_check
        self.astro_run = astro_run

    def run(self):
        name = "markdown.remarkRehype non-empty fails the build with Astro's @astrojs/markdown-remark message"
        b_ok = self.site.build()
        b_log = strip_ansi(self.site.build_log)
        a_rc, a_log = self.astro_run
        start = "`markdown.remarkPlugins`"
        end = "npm install @astrojs/markdown-remark"
        a_ok = a_rc != 0 and start in a_log and end in a_log
        ours_part = b_log[b_log.index(start):b_log.index(end) + len(end)] if (start in b_log and end in b_log) else b_log[-400:]
        theirs_part = a_log[a_log.index(start):a_log.index(end) + len(end)] if (start in a_log and end in a_log) else a_log[-400:]
        ok = (not b_ok) and a_ok and ours_part == theirs_part
        record(AREA, name, self.astro_check, "both builds fail and both print the identical @astrojs/markdown-remark error text",
               ok, "ok" if ok else "blood_ok=%s astro_rc=%d ours=%r astro=%r" % (b_ok, a_rc, ours_part[:200], theirs_part[:200]),
               "cd %s && %s build" % (self.site.dir, BIN), SUSPECT)


def _twin_md(name, cfg_js, pages):
    tw = Twin(name)
    tw.build({"../astro.config.mjs": cfg_js}, {pid: (".md", body) for pid, body in pages.items()})
    return tw


def suites():
    out = []

    # 1. shikiConfig themes + defaultColor: false + wrap + langAlias + langs (shiki syntaxHighlight explicit)
    shiki_json = '{"themes":{"light":"github-light","dark":"github-dark"},"defaultColor":false,"langAlias":{"customrust":"rust"},"wrap":true,"langs":["rust"]}'
    shiki_md = 'bloodstro.content.MarkdownConfig { syntax_highlight: "shiki", shiki_config: %s }' % json_str(shiki_json)
    tw_s = _twin_md("r6-md-shiki", """
import { satteri } from '@astrojs/markdown-satteri';
export default { devToolbar: { enabled: false }, markdown: {
  syntaxHighlight: 'shiki',
  shikiConfig: { themes: { light: 'github-light', dark: 'github-dark' }, defaultColor: false, langAlias: { customrust: 'rust' }, wrap: true, langs: ['rust'] },
  gfm: true,
} }
""", {"m1": CODE_MD, "m2": RUST_MD})
    su_s = Suite(Site("r6-md-shiki", {
        "bloodstro.config.blood": blood_cfg("", shiki_md),
        "src/pages/m1.md": CODE_MD,
        "src/pages/m2.md": RUST_MD,
    }, output="static"), AREA, SUSPECT)

    def cmp_tw(tw, pid):
        def f(s):
            r = s.get("/" + pid)
            ours = main_of(r.text) if r.status == 200 else "status %d: %s" % (r.status, r.text[:200])
            theirs = main_of(tw.pages.get(pid))
            return ours is not None and theirs is not None and ours == theirs, "match=%s ours=%s theirs=%s" % (ours == theirs, (ours or "")[:400], (theirs or "")[:400])
        return f

    su_s.t("shikiConfig.themes + defaultColor: false + wrap give Astro's dual-theme shiki HTML on page .md",
           CITE_CFG, "identical rendered markdown HTML to Astro 7.5.3", cmp_tw(tw_s, "m1"))
    su_s.t("shikiConfig.langAlias and langs highlight an aliased custom lang and rust like Astro",
           CITE_CFG, "identical rendered markdown HTML to Astro 7.5.3", cmp_tw(tw_s, "m2"))
    out.append(su_s)

    # 2. syntaxHighlight: 'prism' + gfm: false on one site (two pages)
    tw_p = _twin_md("r6-md-prism", """
export default { devToolbar: { enabled: false }, markdown: { syntaxHighlight: 'prism', gfm: false } }
""", {"p1": CODE_MD, "p2": GFM_MD})
    prism_md = 'bloodstro.content.MarkdownConfig { syntax_highlight: "prism", gfm: false }'
    su_p = Suite(Site("r6-md-prism", {
        "bloodstro.config.blood": blood_cfg("", prism_md),
        "src/pages/p1.md": CODE_MD,
        "src/pages/p2.md": GFM_MD,
    }, output="static"), AREA, SUSPECT)
    su_p.t("syntaxHighlight: 'prism' produces Astro's language-* <pre>/<code> markup",
           CITE_CFG, "identical rendered markdown HTML to Astro 7.5.3", cmp_tw(tw_p, "p1"))
    su_p.t("markdown.gfm: false disables tables and strikethrough like Astro",
           CITE_CFG, "identical rendered markdown HTML to Astro 7.5.3", cmp_tw(tw_p, "p2"))
    out.append(su_p)

    # 3. syntaxHighlight: false
    tw_n = _twin_md("r6-md-nohl", """
export default { devToolbar: { enabled: false }, markdown: { syntaxHighlight: false } }
""", {"n1": PLAIN_MD})
    nohl_md = 'bloodstro.content.MarkdownConfig { syntax_highlight: "false" }'
    su_n = Suite(Site("r6-md-nohl", {
        "bloodstro.config.blood": blood_cfg("", nohl_md),
        "src/pages/n1.md": PLAIN_MD,
    }, output="static"), AREA, SUSPECT)
    su_n.t("syntaxHighlight: false leaves plain <pre><code class=\"language-*\"> blocks like Astro",
           CITE_CFG, "identical rendered markdown HTML to Astro 7.5.3", cmp_tw(tw_n, "n1"))
    out.append(su_n)

    # 4. config markdown_hooks() on page .md vs Astro satteri plugins
    tw_h = _twin_md("r6-md-hooks", ASTRO_HOOK_PLUGINS + "\nexport default { devToolbar: { enabled: false }, markdown: { processor: satteri({ mdastPlugins: [loud], hastPlugins: [custom] }) } }\n",
                    {"h1": HOOK_MD})
    su_h = Suite(Site("r6-md-hooks", {
        "bloodstro.config.blood": blood_cfg(BLOOD_HOOK_FNS, None),
        "src/pages/h1.md": HOOK_MD,
    }, output="static"), AREA, SUSPECT)
    su_h.t("page .md runs config markdown_hooks() source, heading-id and html hooks with Astro's plugin output",
           CITE_HOOKS, "identical rendered markdown HTML to Astro 7.5.3 satteri plugins", cmp_tw(tw_h, "h1"))
    out.append(su_h)

    # 5. config markdown_hooks() + markdown() Sätteri config together
    tw_hs = _twin_md("r6-md-hooks-sat", ASTRO_HOOK_PLUGINS + """
export default { devToolbar: { enabled: false }, markdown: {
  syntaxHighlight: 'prism',
  processor: satteri({ mdastPlugins: [loud], hastPlugins: [custom] }),
} }
""", {"hs1": HOOK_MD})
    hs_md = 'bloodstro.content.MarkdownConfig { syntax_highlight: "prism" }'
    su_hs = Suite(Site("r6-md-hooks-sat", {
        "bloodstro.config.blood": blood_cfg(BLOOD_HOOK_FNS, hs_md),
        "src/pages/hs1.md": HOOK_MD,
    }, output="static"), AREA, SUSPECT)
    su_hs.t("page .md combines markdown_hooks() with markdown() syntaxHighlight prism like Astro",
            CITE_HOOKS, "identical rendered markdown HTML to Astro 7.5.3 satteri plugins + prism", cmp_tw(tw_hs, "hs1"))
    out.append(su_hs)

    # 6. markdown.remarkRehype non-empty: exact error message and build failure vs Astro
    tw_dir = os.path.join(TMP, "r6-md-remark-astro")
    shutil.rmtree(tw_dir, ignore_errors=True)
    os.makedirs(os.path.join(tw_dir, "src", "pages"), exist_ok=True)
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(tw_dir, "node_modules"))
    open(os.path.join(tw_dir, "package.json"), "w").write('{"name":"twin-remark","type":"module"}')
    open(os.path.join(tw_dir, "astro.config.mjs"), "w").write(
        "export default { devToolbar: { enabled: false }, markdown: { remarkRehype: { footnoteLabel: 'Notes' } } }\n")
    open(os.path.join(tw_dir, "src", "pages", "r.md"), "w").write("# hi\n")
    rr = subprocess.run(["node_modules/.bin/astro", "build"], cwd=tw_dir, env=ENV, capture_output=True, text=True, timeout=300)
    astro_run = (rr.returncode, strip_ansi((rr.stdout or "") + (rr.stderr or "")))

    rr_md = 'bloodstro.content.MarkdownConfig { remark_rehype: "{\\"footnoteLabel\\":\\"Notes\\"}" }'
    rr_site = Site("r6-md-remark-blood", {
        "bloodstro.config.blood": blood_cfg("", rr_md),
        "src/pages/r.md": "# hi\n",
    }, output="static")
    out.append(_BuildFailSuite(rr_site, CITE_CFG + " (markdown.remarkRehype)", astro_run))
    return out


def json_str(s):
    return json.dumps(s)
