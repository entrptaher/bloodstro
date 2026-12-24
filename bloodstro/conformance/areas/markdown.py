"""Markdown edge cases (diffed against real Astro 7.5.3 output of the same .md) and MDX."""
from lib import *

SUSPECT = "content/src (markdown renderer), cli/src (md page wiring)"

MD = {
    "headings_dup": "# Hello World\n\n# Hello World\n\n## Sub *em* `code`\n",
    "heading_punct": "## What's new? (v2.0)\n\n### a & b\n",
    "inline": "*e* **s** ~~d~~ `c` ***both***\n",
    "smartypants": "\"quoted\" 'single' -- dash --- em... done\n",
    "entities": "&copy; & &lt; < > \" '\n\n&amp;amp;\n",
    "raw_html_inline": "text <b>raw</b> and <span class=\"x\">y</span>\n",
    "raw_html_block": "<div class=\"x\">\n  <p>hi</p>\n</div>\n\nafter\n",
    "script_passthrough": "<script>var a = 1 < 2;</script>\n",
    "braces_literal": "a {x} b {{y}} { z }\n",
    "autolink": "https://example.com and <https://a.b/c?d=1&e=2>\n",
    "link_title_image": "[a](/u \"T\") ![alt](/i.png \"IT\") [r][ref]\n\n[ref]: /ref\n",
    "link_special": "[sp](<a b>) [amp](/x?a=1&b=2)\n",
    "table": "| a | b | c |\n|:--|:-:|--:|\n| 1 | 2 | 3 |\n| x \\| y | `z` | **w** |\n",
    "ol_start": "3. three\n4. four\n",
    "nested_lists": "- a\n  - b\n    - c\n- d\n\n1. x\n   1. y\n",
    "loose_list": "- a\n\n- b\n",
    "task_list": "- [x] done\n- [ ] todo\n",
    "blockquote": "> q1\n> > q2\n>\n> - li\n",
    "hr_break": "a  \nb\\\nc\n\n---\n\n***\n",
    "setext": "Title\n=====\n\nSub\n---\n",
    "indented_code": "    code <b>\n    more\n",
    "empty": "\n",
    "unicode": "# Caf\u00e9 \u4f60\u597d\n\n\u00e9\u00e8 \U0001f600\n",
    "footnote": "text[^1]\n\n[^1]: the note\n",
    "escapes": "\\*not em\\* \\# not heading \\[x\\]\n",
    "html_comment": "<!-- c -->\n\npara\n",
    "heading_id_inline_html": "# A <b>B</b>\n",
}

TEXT_ONLY = ("indented_code",)
CODE = "```js\nlet a = \"<div>&\";\n```\n\n```\nplain <b>\n```\n\n~~~py\nx = '<'\n~~~\n"

MDX = {
    "src/components/Badge.bstro": '---\nstruct Props { label: str = "" }\nlet { label } = props\n---\n<span class="badge">{label}</span>\n',
    "src/components/Box.bstro": '---\nstruct Props { kind: str = "note" }\nlet { kind } = props\n---\n<aside class={kind}><slot /></aside>\n',
    "src/pages/mdx_import.mdx": 'import Badge from "../components/Badge.bstro"\n\n# T\n\nHello <Badge label="new" /> end.\n',
    "src/pages/mdx_expr.mdx": 'export const n: u64 = 41\nexport const name = "a<b"\n\nValue {n + 1} and {name}.\n',
    "src/pages/mdx_children.mdx": 'import Box from "../components/Box.bstro"\n\n<Box kind="warn">\n\nInner **bold** text.\n\n</Box>\n',
    "src/pages/mdx_front.mdx": '---\ntitle: "T & U"\n---\n\n# {fm_title}\n',
    "src/pages/mdx_html.mdx": '<div class="a">\n  <p>raw</p>\n</div>\n\n<img src="/x.png" alt="x" />\n',
    "src/pages/mdx_escape_expr.mdx": 'export const s = "<script>x</script>"\n\n{s}\n',
    "src/pages/mdx_comment.mdx": 'a\n\n{/* c */}\n\nb\n',
    "src/pages/mdx_list_import_twice.mdx": 'import Badge from "../components/Badge.bstro"\n\n<Badge label="1" /> <Badge label="2" />\n',
}


def md_suite():
    out = []
    tw = Twin("md")
    pages = {k: (".md", v) for k, v in MD.items()}
    pages["code"] = (".md", CODE)
    tw.build({}, pages)
    SOLO = ("braces_literal",)   # known to break the whole project build; isolated
    files = {"src/pages/%s.md" % k: v for k, v in MD.items() if k not in SOLO}
    files["src/pages/code.md"] = CODE
    s = Site("markdown", files, output="static")
    su = Suite(s, "markdown", SUSPECT)

    def mk(k):
        def fn(s):
            r = s.get("/" + k)
            if r.status != 200:
                return False, "status %d" % r.status
            want = tw.pages.get(k)
            if want is None:
                return False, "Astro twin did not build: " + tail(tw.log)
            ours, theirs = canon(r.text), canon(want)
            ours = re.sub(r"<!doctype[^>]*>|<meta charset=\"utf-8\">", "", ours, flags=re.I)
            theirs = re.sub(r"<!doctype[^>]*>|<meta charset=\"utf-8\">", "", theirs, flags=re.I)
            if k in TEXT_ONLY:   # syntax highlighting markup differs by design; compare the text
                ours, theirs = re.sub(r"<[^>]+>", "", ours), re.sub(r"<[^>]+>", "", theirs)
            return ours == theirs, "ours=%s | astro=%s" % (ours[:500], theirs[:500])
        return fn
    solo = []
    for k in SOLO:
        ss = Suite(Site("markdown-" + k, {"src/pages/%s.md" % k: MD[k]}, output="static"), "markdown", SUSPECT)
        ss.t("md: " + k, "Astro .md does not evaluate {braces} (only MDX does)", "same canonical HTML as Astro", mk(k))
        solo.append(ss)
    for k in MD:
        if k in SOLO:
            continue
        su.t("md: " + k, "Astro 7.5.3 markdown output for the same .md (remark+GFM+smartypants defaults, docs.astro.build/en/guides/markdown-content/)",
             "same canonical HTML as Astro", mk(k))

    def code(s):
        t = s.get("/code").text
        ok = "&lt;div&gt;" in t and "<div>&" not in t and "&lt;b&gt;" in t and "<pre" in t and t.count("<pre") == 3
        return ok, t[:600]
    su.t("md: fenced code is escaped (3 blocks: js, none, ~~~py)", "Astro/Shiki: code text HTML-escaped inside <pre><code>", "3 <pre>, &lt; escapes, no raw <div>", code)
    su.t("md: fenced code language recorded", "Astro shiki emits data-language=\"js\"; remark emits class=\"language-js\"", "js language marker on the first block",
         lambda s: ('data-language="js"' in s.get("/code").text or "language-js" in s.get("/code").text, s.get("/code").text[:300]))
    out.append(su)
    return out + solo


def mdx_suite():
    A = "docs.astro.build/en/guides/integrations-guide/mdx/"
    comps = {k: v for k, v in MDX.items() if "components" in k}
    pages = {k.split("/")[-1][:-4]: v for k, v in MDX.items() if k.startswith("src/pages/")}
    sites = {}
    for pid, text in pages.items():
        f = dict(comps)
        f["src/pages/%s.mdx" % pid] = text
        sites[pid] = Suite(Site("mdx-" + pid, f, output="static"), "mdx", "content/src (mdx_to_bstro), cli/src")

    def add(pid, name, astro, expected, *needles, absent=()):
        def fn(s):
            t = s.get("/" + pid).text
            return all(n in t for n in needles) and all(n not in t for n in absent), t[:500]
        sites[pid].t(name, astro, expected, fn)
    add("mdx_import", "mdx: imported component renders inline", A + "#using-components-in-mdx", '<span class="badge">new</span>', '<span class="badge">new</span>', "Hello")
    add("mdx_import", "mdx: surrounding markdown still rendered", A, "T</h1> and trailing text", "T</h1>", "end.")
    add("mdx_expr", "mdx: exported const used in {expr}", A + "#exports", "Value 42", "Value 42")
    add("mdx_expr", "mdx: expression result is HTML-escaped", A, "a&lt;b", "a&lt;b")
    add("mdx_children", "mdx: markdown children inside component", A, '<aside class="warn"> with <strong>bold</strong>', '<aside class="warn">', "<strong>bold</strong>")
    add("mdx_front", "mdx: frontmatter available and escaped", A + "#frontmatter", "T &amp; U", "T &amp; U")
    add("mdx_html", "mdx: raw HTML block passes through", A, "div.a, p, img", '<div class="a">', "<p>raw</p>", '<img src="/x.png" alt="x"', absent=("&lt;div",))
    add("mdx_escape_expr", "mdx: string expression with markup is escaped", A, "&lt;script&gt;x", "&lt;script&gt;x", absent=("<script>x",))
    add("mdx_comment", "mdx: {/* comment */} renders nothing", A, "paragraphs a and b, no comment", "<p>a</p>", "<p>b</p>", absent=("/*",))
    s = sites["mdx_list_import_twice"]
    s.t("mdx: same component twice", A, "two badges", lambda st: (st.get("/mdx_list_import_twice").text.count('class="badge"') == 2, st.get("/mdx_list_import_twice").text[:300]))
    return list(sites.values())


def suites():
    return md_suite() + mdx_suite()
