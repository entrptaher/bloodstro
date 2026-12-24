"""Syntax highlighting of fenced code in .md pages: language coverage, token classes, and the code text
compared with Astro 7.5.3 (Shiki) on the same input. Theme output (css-variables / named) is covered by
native tests in content/src/highlight_tests.blood against recorded Astro output."""
from lib import *
import html as htmllib

SUSPECT = "content/src/{highlight,lex}.blood, content/src/markdown.blood"

SAMPLES = {
    "js": "const a = 1; // c\nfunction f(b) { return `x${b}` }",
    "ts": "interface A { x: number }\nconst f = (a: string): number => a.length",
    "jsx": "const a = <div className=\"x\">{y}</div>",
    "tsx": "const a: JSX.Element = <div className=\"x\">{y}</div>",
    "json": "{\"a\": 1, \"b\": [true, null], \"c\": \"s\"}",
    "bash": "echo \"hi\" | grep x # c\nfor i in 1 2; do echo $i; done",
    "sh": "ls -la && cd /tmp",
    "rust": "fn main() {\n    let x: u32 = 1;\n    println!(\"{}\", x);\n}",
    "go": "package main\n\nfunc main() {\n\tfmt.Println(\"hi\", 1)\n}",
    "python": "def f(a):\n    return a + 1  # c",
    "css": "/* c */\n.a > b:hover { color: #fff; margin: 0 auto }",
    "html": "<div class=\"a\">x &amp; y</div>\n<script>const a = 1</script>",
    "yaml": "# c\nname: x\nlist:\n  - a\n  - b: 1",
    "toml": "# c\n[pkg]\nname = \"x\"\nn = 1",
    "md": "# Title\n- item **bold** `code`",
    "diff": "+added\n-removed\n context",
    "sql": "select a, count(*) from t where b = 1 group by a",
    "blood": "fn main() {\n    let a = 1\n}",
}
# languages where Shiki and our lexer must agree on the text, and where classes must appear
NOCLASS = ()


def suites():
    pages = {k: (".md", "```%s\n%s\n```\n" % (k, v)) for k, v in SAMPLES.items()}
    tw = Twin("hl")
    # Astro has no blood grammar; it renders plain text with the same wrapper
    tw.build({}, pages)
    files = {"src/pages/%s.md" % k: v[1] for k, v in pages.items()}
    su = Suite(Site("content-highlight", files, output="static"), "content_highlight", SUSPECT)

    def text_of(html):
        m = re.search(r"<pre[^>]*>(.*?)</pre>", html, re.S)
        return htmllib.unescape(re.sub(r"<[^>]+>", "", m.group(1))) if m else None

    def mk(k):
        def fn(s):
            r = s.get("/" + k)
            if r.status != 200:
                return False, "status %d" % r.status
            ours = text_of(r.text)
            theirs = text_of(tw.pages.get(k) or "")
            if ours is None:
                return False, "no <pre> in " + r.text[:300]
            if theirs is None:
                return False, "Astro twin did not build: " + tail(tw.log)
            ok = ours.strip() == theirs.strip()
            return ok, "ours=%r astro=%r" % (ours[:200], theirs[:200])
        return fn

    def mkcls(k):
        def fn(s):
            t = s.get("/" + k).text
            n = len(re.findall(r'<span style="color:#[0-9A-Fa-f]{6}"', t))
            return n >= 2 and 'class="astro-code github-dark"' in t and 'data-language="%s"' % k in t, "%d colored token spans; %s" % (n, t[:300])
        return fn

    def pre_tag(html):
        m = re.search(r"<pre[^>]*>", html)
        if not m:
            return None
        # attribute order of compiled .md output is a compiler matter (REQUESTS: attribute order); compare as a set
        return "<pre " + " ".join(sorted(re.findall(r'[\w-]+="[^"]*"', m.group(0)))) + ">"

    def mkshape(k):
        def fn(s):
            ours = s.get("/" + k).text
            theirs = tw.pages.get(k) or ""
            a, b = pre_tag(ours), pre_tag(theirs)
            if a is None or b is None:
                return False, "no <pre>: ours=%r astro=%r" % (ours[:200], theirs[:200])
            # same <pre>, same number of line spans, same code text
            la, lb = len(re.findall(r'<span class="line">', ours)), len(re.findall(r'<span class="line">', theirs))
            if k == "blood":
                b = b.replace('data-language="plaintext"', 'data-language="blood"')
            return a == b and la == lb, "ours=%s (%d lines) astro=%s (%d lines)" % (a, la, b, lb)
        return fn

    for k in SAMPLES:
        su.t("highlight: %s default output has Astro's <pre> and line structure" % k, "Shiki default theme github-dark: <pre class=\"astro-code github-dark\" style=...>",
             "same <pre> tag and line count as Astro", mkshape(k))
        su.t("highlight: %s code text equals Astro's" % k, "Shiki wraps lines in span.line; text content is the source",
             "same text content as Astro", mk(k))
        su.t("highlight: %s is tokenized" % k, "Shiki colors tokens of the %s grammar" % k, "at least 2 colored spans (github-dark default), data-language=%s" % k, mkcls(k))

    # shikiConfig.wrap: the <pre> style of themed blocks (rendered from a page with explicit options)
    tw2 = Twin("hlwrap")
    tw2.build({"../astro.config.mjs": "export default { devToolbar: { enabled: false }, markdown: { shikiConfig: { wrap: true, theme: 'github-dark' } } }\n"},
              {"w": (".md", "```js\nconst a = 1\n```\n")})
    page = """---
export prerender = true
let sl = bloodstro.content.Slugger.new()
let r = bloodstro.content.render_markdown_shared("```js\\nconst a = 1\\n```\\n", bloodstro.content.MarkdownOptions { theme: bloodstro.content.theme_id("github-dark") ?? 0, wrap: true }, mut sl)
---
<div id="o" set:html={r.html}></div>
"""
    su2 = Suite(Site("content-hlwrap", {"src/pages/w.bstro": page}, output="static"), "content_highlight", SUSPECT)

    def wrap(s):
        t = s.get("/w").text
        a = re.search(r"<pre[^>]*>", t)
        b = re.search(r"<pre[^>]*>", tw2.pages.get("w") or "")
        return bool(a and b and a.group(0) == b.group(0)), "ours=%s astro=%s" % (a and a.group(0), b and b.group(0))
    su2.t("highlight: shikiConfig.wrap adds Astro's pre-wrap style to the <pre>", "docs.astro.build/en/reference/configuration-reference/#markdownshikiconfig (wrap)",
          "same <pre> tag as Astro", wrap)

    # @shikijs/transformers: notation diff / highlight and meta highlight, against a recorded Astro build
    gold = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "goldens", "shiki-transformers.html")).read()
    src = "```js {1,3}\\nconst a = 1 // [!code ++]\\nconst b = 2 // [!code --]\\nconst c = 3\\nconst d = 4 // [!code highlight]\\n```\\n"
    page3 = """---
export prerender = true
let sl = bloodstro.content.Slugger.new()
let r = bloodstro.content.render_markdown_shared("@SRC@", bloodstro.content.MarkdownOptions { notation_diff: true, notation_highlight: true, meta_highlight: true }, mut sl)
---
<div id="o" set:html={r.html}></div>
""".replace("@SRC@", src)
    su3 = Suite(Site("content-hltr", {"src/pages/t.bstro": page3}, output="static"), "content_highlight", SUSPECT)

    def tr(s):
        t = s.get("/t").text
        m = re.search(r"(<pre.*?</pre>)", t, re.S)
        g = re.search(r"(<pre.*?</pre>)", gold, re.S)
        def shape(h):
            import html as H
            return (re.search(r"<pre[^>]*>", h).group(0), re.findall(r'<span class="(line[^"]*)">', h), H.unescape(re.sub(r"<[^>]+>", "", h)))
        o = shape(m.group(1)) if m else None
        # token colors come from our lexer, not TextMate grammars (GAPS); pre tag, line classes and text must match
        return o is not None and o == shape(g.group(1)), "ours=%s\ngold=%s" % (o, shape(g.group(1)))
    su3.t("highlight: transformerNotationDiff/NotationHighlight/MetaHighlight give Shiki's line and pre classes", "@shikijs/transformers", "identical <pre> to Astro's", tr)

    # syntaxHighlight.excludeLangs (default ['math'])
    tw4 = Twin("hlex")
    tw4.build({"../astro.config.mjs": "export default { devToolbar: { enabled: false }, markdown: { syntaxHighlight: { type: 'shiki', excludeLangs: ['mermaid', 'math'] } } }\n"},
              {"x": (".md", "```mermaid\ngraph TD\n```\n\n```math\nx^2\n```\n")})
    page4 = """---
export prerender = true
let sl = bloodstro.content.Slugger.new()
let r = bloodstro.content.render_markdown_shared("```mermaid\\ngraph TD\\n```\\n\\n```math\\nx^2\\n```\\n", bloodstro.content.MarkdownOptions { exclude_langs: "mermaid,math" }, mut sl)
---
<div id="o" set:html={r.html}></div>
"""
    su4 = Suite(Site("content-hlex", {"src/pages/x.bstro": page4}, output="static"), "content_highlight", SUSPECT)

    def ex(s):
        t = s.get("/x").text
        o = re.findall(r"<pre>.*?</pre>", t, re.S)
        a = re.findall(r"<pre>.*?</pre>", tw4.pages.get("x") or "", re.S)
        return o == a and len(a) == 2, "ours=%s astro=%s" % (o, a)
    su4.t("highlight: excludeLangs blocks stay plain <pre><code class=language-x>", "docs.astro.build/en/reference/configuration-reference/#markdownsyntaxhighlight", "same blocks as Astro", ex)
    return [su, su2, su3, su4]
