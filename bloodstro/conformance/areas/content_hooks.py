"""Markdown plugin hooks: a rehype-style HTML hook (wrap tables), a remark-style source hook and custom heading ids.
Astro twin: a Sätteri processor with an mdast and a hast plugin (Astro 7's plugin API: markdown.processor = satteri({ mdastPlugins, hastPlugins })) doing the same edits.
Compared on the rendered HTML of the same markdown."""
from lib import *

SUSPECT = "content/src/markdown.blood (render_markdown_hooked)"

MD = "# Intro\n\nSHOUT here\n\n## Intro\n\n| a | b |\n|---|---|\n| 1 | 2 |\n"

ASTRO_CONFIG = """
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
export default { devToolbar: { enabled: false }, markdown: { processor: satteri({ mdastPlugins: [loud], hastPlugins: [custom] }) } }
"""

PAGE = """---
export prerender = true
pub fn loud(t: str) -> str { t.replace("SHOUT", "LOUD") }
pub fn wrap_tables(h: str) -> str { h.replace("<table>", "<div class=\\"tw\\"><table>").replace("</table>", "</table></div>") }
pub fn ids(text: str, depth: u64) -> str { "s${depth}-${bloodstro.content.heading_slug(text)}" }
let hooks = bloodstro.content.MarkdownHooks { source: [loud], html: [wrap_tables], heading_id: .Some(ids) }
let sl = bloodstro.content.Slugger.new()
let r = bloodstro.content.render_markdown_hooked("__MD__", bloodstro.content.MarkdownOptions.default(), hooks, mut sl)
---
<div id="out" set:html={r.html}></div>
"""


def suites():
    tw = Twin("chooks")
    tw.build({"../astro.config.mjs": ASTRO_CONFIG}, {"m": (".md", MD)})
    su = Suite(Site("content-hooks", {"src/pages/h.bstro": PAGE.replace("__MD__", MD.replace("\n", "\\n").replace("|", "|"))},
                    output="static"), "content_hooks", SUSPECT)

    def norm(t):
        t = re.sub(r"\s+", " ", t)
        return t.replace("> <", "><").strip()

    def body_of(t):
        m = re.search(r"(<h1.*?</table>(?:</div>)?)", t, re.S)
        return norm(m.group(1)) if m else None

    def same(s):
        r = s.get("/h")
        if r.status != 200:
            return False, "status %d: %s" % (r.status, r.text[:200])
        o = body_of(r.text)
        a = body_of(tw.pages.get("m") or "")
        return o is not None and o == a, "ours=%s astro=%s" % (o, a)
    su.t("hooks: remark text hook, rehype wrap, custom heading ids give Astro's HTML",
         "docs.astro.build/en/guides/markdown-content/#markdown-plugins (remarkPlugins, rehypePlugins)",
         "same HTML as Astro with equivalent plugins", same)
    return [su]
