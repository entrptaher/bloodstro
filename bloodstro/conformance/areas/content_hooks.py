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

    # extendMarkdownConfig: the same mdast plugin changes .md and .mdx (Astro: @astrojs/mdx inherits markdown.processor)
    tw2 = Twin("chooksmdx")
    cfg2 = ASTRO_CONFIG.replace("export default { devToolbar: { enabled: false },", "import mdx from '@astrojs/mdx';\nexport default { devToolbar: { enabled: false }, integrations: [mdx()],")
    tw2.build({"../astro.config.mjs": cfg2}, {"m": (".md", "# Intro\n\nSHOUT here\n"), "x": (".mdx", "# Intro\n\nSHOUT here {1 + 1}\n")})
    page2 = """---
export prerender = true
pub fn loud(t: str) -> str { t.replace("SHOUT", "LOUD") }
pub fn ids(text: str, depth: u64) -> str { "s${depth}-${bloodstro.content.heading_slug(text)}" }
pub fn both() -> (str, str) {
    let hooks = bloodstro.content.MarkdownHooks { source: [loud], heading_id: .Some(ids) }
    let sl = bloodstro.content.Slugger.new()
    let md = bloodstro.content.render_markdown_hooked("# Intro\\n\\nSHOUT here\\n", bloodstro.content.MarkdownOptions.default(), hooks, mut sl).html
    let mx = try { bloodstro.content.mdx_compile_hooked("x.mdx", "# Intro\\n\\nSHOUT here\\n", bloodstro.content.MarkdownOptions.default(), hooks, true)?.bstro } catch { _ => "error" }
    (md, mx)
}
let r = both()
---
<pre id="md">{r.0}</pre><pre id="mx">{r.1}</pre>
"""
    su2 = Suite(Site("content-hooks-mdx", {"src/pages/h.bstro": page2}, output="static"), "content_hooks", SUSPECT)

    def both(s):
        import html as H
        t = s.get("/h").text
        md = H.unescape((re.search(r'<pre id="md">(.*?)</pre>', t, re.S) or [None, ""])[1] if re.search(r'<pre id="md">(.*?)</pre>', t, re.S) else "")
        mx = H.unescape(re.search(r'<pre id="mx">(.*?)</pre>', t, re.S).group(1)) if re.search(r'<pre id="mx">(.*?)</pre>', t, re.S) else ""
        a_md, a_mx = tw2.pages.get("m") or "", tw2.pages.get("x") or ""
        ok = "LOUD here" in md and "LOUD here" in mx and "LOUD here" in a_md and "LOUD here" in a_mx and 'id="s1-intro"' in md and 'id="s1-intro"' in mx and 'id="s1-intro"' in a_md and 'id="s1-intro"' in a_mx
        return ok, "ours md=%r mx=%r | astro md=%r mx=%r" % (md[:120], mx[-160:], a_md[-120:], a_mx[-120:])
    su2.t("hooks: the same source and heading-id plugins change both .md and .mdx (extendMarkdownConfig)", "docs.astro.build/en/guides/integrations-guide/mdx/#extendmarkdownconfig",
          "LOUD and s1-intro in both, like Astro", both)

    # remarkPluginFrontmatter: a plugin that adds keys to the frontmatter, read back from render(entry)
    tw3 = Twin("crpf")
    cfg3 = """import { satteri } from '@astrojs/markdown-satteri';
const fmp = { name: 'fm', text(node, ctx) { const fm = ctx.data.astro.frontmatter; fm.hasTitle = true; fm.slug2 = String(fm.title).toLowerCase(); } };
export default { devToolbar: { enabled: false }, markdown: { processor: satteri({ mdastPlugins: [fmp] }) } };
"""
    tw3.build({"../astro.config.mjs": cfg3, "content.config.ts": """import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';
export const collections = { posts: defineCollection({ loader: glob({ pattern: '*.md', base: './src/content/posts' }), schema: z.object({ title: z.string() }) }) };
""", "content/posts/a.md": "---\ntitle: Hello World\n---\n# Hi\n\nText.\n"},
        {"p": """---
import { getEntry, render } from 'astro:content';
const e = await getEntry('posts', 'a');
const { remarkPluginFrontmatter } = await render(e);
---
<pre id="f">{JSON.stringify(remarkPluginFrontmatter)}</pre>
"""})
    page3 = """---
export prerender = true
@derive(std.Json)
pub struct Post { title: str }
pub fn add(body: str, fm: str) -> str {
    let t = bloodstro.content.json_str(fm, "title")
    bloodstro.content.json_set(bloodstro.content.json_set(fm, "hasTitle", "true"), "slug2", std.json.encode(std.text.lower(t)))
}
pub fn get() -> str needs { std.sys.Fs } {
    let ld = bloodstro.content.Loader.new()
    ld.hooks = bloodstro.content.MarkdownHooks { frontmatter: [add] }
    let es: Vec<bloodstro.content.Entry<Post>> = try { bloodstro.content.collection_with<Post>("src/content/posts", mut ld)? } catch { _ => [] }
    if es.len() == 0 { return "none" }
    es[0].remark_plugin_frontmatter.clone()
}
let f = get()
---
<pre id="f">{f}</pre>
"""
    su3 = Suite(Site("content-rpf", {"src/content/posts/a.md": "---\ntitle: Hello World\n---\n# Hi\n\nText.\n", "src/pages/p.bstro": page3}, output="static"), "content_hooks", SUSPECT)

    def rpf(s):
        import html as H
        g = lambda t: H.unescape((re.search(r'<pre id="f">(.*?)</pre>', t or "", re.S) or [None, None])[1] or "") if re.search(r'<pre id="f">(.*?)</pre>', t or "", re.S) else None
        o, a = g(s.get("/p").text), g(tw3.pages.get("p"))
        return o is not None and o == a, "ours=%r astro=%r" % (o, a)
    su3.t("remarkPluginFrontmatter: plugin-added keys come after the frontmatter, like render(entry)", "docs.astro.build/en/guides/markdown-content/#modifying-frontmatter-programmatically",
          "same JSON as Astro", rpf)
    return [su, su2, su3]
