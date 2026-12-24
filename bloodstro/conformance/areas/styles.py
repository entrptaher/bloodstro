"""Styles and scripts: scoped CSS, :global, is:global, define:vars, hoisted script dedupe, set:html / set:text."""
from lib import *

SUSPECT = "cli/src/css.blood, cli/src/gen.blood, cli/src/codegen.blood"


def page(body, front="", prerender="false"):
    return ("---\nexport prerender = %s\n%s\n---\n<html><head><title>t</title></head><body>%s</body></html>\n" % (prerender, front, body))


FILES = {
    "src/components/A.bstro": '<p class="in">A-text</p><span>A-span</span><style>p{color:red}.in{margin:0}span{color:green}</style>\n',
    "src/components/B.bstro": '<p>B-text</p><style>p{color:blue}</style>\n',
    "src/components/G.bstro": '<div class="w"><em class="inner">G</em></div><style>.w :global(.inner){color:gold}:global(body){margin:3px}.w > :global(em){x:1}</style>\n',
    "src/components/IG.bstro": '<h2>IG</h2><style is:global>h2{color:purple}</style>\n',
    "src/components/H.bstro": '<b>H</b><script>console.log("hoisted-H")</script>\n',
    "src/pages/scoped.bstro": page('<p id="outside">out</p><A /><B />', 'import A from "../components/A.bstro"\nimport B from "../components/B.bstro"'),
    "src/pages/global.bstro": page('<G />', 'import G from "../components/G.bstro"'),
    "src/pages/isglobal.bstro": page('<h2 id="x">page-h2</h2><IG />', 'import IG from "../components/IG.bstro"'),
    "src/pages/hoist.bstro": page('<H /><H /><H />', 'import H from "../components/H.bstro"'),
    "src/pages/hoist2.bstro": page('<H />', 'import H from "../components/H.bstro"'),
    "src/pages/vars.bstro": page('<p class="v">V</p><style define:vars={{ color: color, n: n }}>.v{color:var(--color);order:var(--n)}</style>', 'let color = "tomato"\nlet n: u64 = 5'),
    "src/pages/vars_script.bstro": page('<script define:vars={{ n: n, s: s }}>console.log(n, s)</script>', 'let n: u64 = 5\nlet s = "a"'),
    "src/pages/setmix.bstro": page('<div id="h" set:html={raw}></div><div id="t" set:text={raw}></div><div id="e">{raw}</div>',
                                   'let raw = "<b>x</b> &amp; \\"q\\""'),
    "src/pages/inlinestyle.bstro": page('<p>x</p><style is:inline>p{color:red}</style>'),
    "src/pages/bigstyle.bstro": page('<p class="b0">x</p><style>' + "".join(".b%d{margin:%dpx}" % (i, i) for i in range(400)) + '</style>'),
    "src/pages/two_styles.bstro": page('<p>x</p><style>p{color:red}</style><style>p{margin:1px}</style>'),
}


def css_of(s, path):
    html = s.get(path).text
    out = ""
    for m in re.finditer(r'href="(/_bs/[^"]+\.css)"', html):
        out += s.get(m.group(1)).text + "\n"
    # CSS modules under 4 KB are inlined (Astro inlineStylesheets 'auto', compiler 3293d3e)
    for m in re.finditer(r"<style[^>]*>(.*?)</style>", html, re.S):
        out += m.group(1) + "\n"
    return html, out


def scope_classes(html, tag):
    res = []
    for m in re.finditer(r"<%s\b([^>]*)>" % tag, html):
        c = re.search(r'class="([^"]*)"', m.group(1))
        res.append([x for x in (c.group(1).split() if c else []) if x.startswith("bs-")])
    return res


def suites():
    s = Site("styles", FILES)
    su = Suite(s, "styles", SUSPECT)
    SC = "docs.astro.build/en/guides/styles/#scoped-styles"

    def scoped_a(s):
        html, css = css_of(s, "/scoped")
        ps = scope_classes(html, "p")
        # order: outside, A-p, B-p
        ok = len(ps) == 3 and ps[0] == [] and len(ps[1]) == 1 and len(ps[2]) == 1 and ps[1] != ps[2]
        return ok, "p scope classes %r; css=%s" % (ps, css[:300])
    su.t("scoped: outside element unscoped, A and B get different scope classes", SC, "outside p has no bs- class; A,B distinct", scoped_a)

    def scoped_css(s):
        html, css = css_of(s, "/scoped")
        ps = scope_classes(html, "p")
        if len(ps) != 3 or not ps[1] or not ps[2]:
            return False, "no scope classes: %r" % ps
        a, b = ps[1][0], ps[2][0]
        ok = re.search(r"p:where\(\.%s\)\{color:red" % re.escape(a), css) and re.search(r"p:where\(\.%s\)\{color:blue" % re.escape(b), css)
        bare = re.search(r"(^|\})p\{", css)
        return bool(ok) and not bare, "css=%s" % css[:400]
    su.t("scoped: each component's `p` rule only targets its own scope class", SC + " (selectors are rewritten to p:where(.astro-xxx))", "p:where(.A){color:red} p:where(.B){color:blue}, no bare p{}", scoped_css)

    def scoped_cls(s):
        html, css = css_of(s, "/scoped")
        m = re.search(r'<p class="([^"]*)">A-text', html)
        return bool(m) and "in" in m.group(1).split() and any(x.startswith("bs-") for x in m.group(1).split()), html[-300:]
    su.t("scoped: authored class kept alongside scope class", SC, 'class contains "in" and bs-*', scoped_cls)

    def scoped_span(s):
        html, css = css_of(s, "/scoped")
        sp = scope_classes(html, "span")
        return len(sp) == 1 and len(sp[0]) == 1 and "span:where(." in css, "span %r css %s" % (sp, css[:300])
    su.t("scoped: element without class gets scope class", SC, "span has bs- class", scoped_span)
    # Astro build.inlineStylesheets 'auto' (the default): CSS under 4 KB is inlined in <head>, larger CSS is a bundled file
    su.t("scoped: small CSS is hoisted into <head> (inlined under 4 KB like Astro's 'auto'), not left in the body", SC, "every <style> before </head>",
         lambda s: (lambda h: ("<style" in h and "<style" not in h[h.find("</head>"):], h[:300]))(s.get("/scoped").text))
    su.t("scoped: stylesheet is external, fingerprinted and immutable when it is 4 KB or more", "docs.astro.build/en/guides/styles (bundled CSS assets), inlineStylesheets 'auto'", "/_bs/<name>.<hash>.css with immutable",
         lambda s: ((lambda r: (r[0] and "immutable" in r[1], r))(_css_hdr(s, "/bigstyle"))))

    G = "docs.astro.build/en/guides/styles/#global-styles (:global())"

    def glob_css(s):
        html, css = css_of(s, "/global")
        w = scope_classes(html, "div")
        sc = w[0][0] if w and w[0] else None
        ok = sc is not None and (".w:where(.%s) .inner" % sc) in css.replace(" ", " ") or (sc and re.search(r"\.w:where\(\.%s\)\s*\.inner\{color:gold" % re.escape(sc), css))
        return bool(ok), "scope %r css=%s" % (sc, css[:400])
    su.t(":global(.inner) inside a scoped selector", G, ".w:where(.bs-x) .inner{color:gold}", glob_css)
    su.t(":global(body) is emitted unscoped", G, "body{margin:3px} without :where",
         lambda s: ((lambda c: (re.search(r"(^|\})body\{margin:3px", c) is not None, c[:300]))(css_of(s, "/global")[1])))
    su.t(":global(em) after a combinator", G, "...>em{x:1} (em unscoped)",
         lambda s: ((lambda c: (re.search(r"\.w:where\(\.bs-[0-9a-z]+\)>em\{x:1", c.replace(" ", "")) is not None, c[:300]))(css_of(s, "/global")[1])))

    IG = "docs.astro.build/en/reference/directives-reference/#isglobal"

    def isg(s):
        html, css = css_of(s, "/isglobal")
        h = scope_classes(html, "h2")
        return re.search(r"(^|\})h2\{color:purple", css) is not None and all(not x for x in h), "h2 classes %r css=%s" % (h, css[:300])
    su.t("is:global style: rule unscoped and elements unclassed", IG, "h2{color:purple} no bs- classes on any h2", isg)

    V = "docs.astro.build/en/reference/directives-reference/#definevars"

    def dv_style(s):
        html, css = css_of(s, "/vars")
        both = html + css
        return "--color" in both and "tomato" in both and "--n" in both and "5" in both, "html=%s css=%s" % (html[:400], css[:200])
    su.t("define:vars on <style>: custom properties emitted", V, "--color:tomato and --n:5 present", dv_style)

    def dv_style_use(s):
        html, css = css_of(s, "/vars")
        return "var(--color)" in css, css[:200]
    su.t("define:vars on <style>: rule using var(--color) kept", V, "var(--color) in css", dv_style_use)

    def dv_script(s):
        html = s.get("/vars_script").text
        m = re.search(r"<script[^>]*>(.*?)</script>", html, re.S)
        if not m:
            return False, html[:300]
        t = m.group(1)
        return "src=" not in m.group(0) and re.search(r"(const|let|var)\s+n\s*=\s*5", t) and re.search(r'(const|let|var)\s+s\s*=\s*"a"', t) is not None and "console.log(n, s)" in t, m.group(0)[:300]
    su.t("define:vars on <script>: inline script with const n = 5, s = \"a\"", V + " (implies is:inline)", "inline <script> with n and s bound, user code kept", dv_script)

    HS = "docs.astro.build/en/guides/client-side-scripts/#script-processing (bundled, deduplicated)"

    def hoist(s):
        h = s.get("/hoist").text
        srcs = re.findall(r'<script[^>]*src="(/_bs/[^"]+\.js)"', h)
        return len(srcs) == 1, "script srcs %r; html tail %s" % (srcs, h[-300:])
    su.t("hoisted script: component used 3x gives one <script src>", HS, "exactly 1 script src", hoist)

    def hoist_same(s):
        a = re.findall(r'<script[^>]*src="(/_bs/[^"]+\.js)"', s.get("/hoist").text)
        b = re.findall(r'<script[^>]*src="(/_bs/[^"]+\.js)"', s.get("/hoist2").text)
        return a == b and len(a) == 1, "%r vs %r" % (a, b)
    su.t("hoisted script: same asset URL across pages", HS, "same /_bs/<hash>.js", hoist_same)

    def hoist_body(s):
        a = re.findall(r'<script[^>]*src="(/_bs/[^"]+\.js)"', s.get("/hoist").text)
        if not a:
            return False, "no script"
        r = s.get(a[0])
        return r.status == 200 and r.text.count("hoisted-H") == 1 and "javascript" in r.h("content-type") and "immutable" in r.h("cache-control"), "status %d ct %r body %r" % (r.status, r.h("content-type"), r.text[:200])
    su.t("hoisted script: asset body once, JS content-type, immutable", HS, "console.log once", hoist_body)
    su.t("hoisted script: not inlined in the page", HS, "no raw hoisted-H in html", lambda s: ("hoisted-H" not in s.get("/hoist").text, s.get("/hoist").text[-200:]))

    SH = "docs.astro.build/en/reference/directives-reference/#sethtml, #settext"
    su.t("set:html inserts raw HTML", SH, '<div id="h"><b>x</b> &amp; "q"</div>', lambda s: ('<div id="h"><b>x</b> &amp; "q"</div>' in s.get("/setmix").text, s.get("/setmix").text))
    su.t("set:text escapes", SH, '<div id="t">&lt;b&gt;x&lt;/b&gt; &amp;amp; ...', lambda s: ('<div id="t">&lt;b&gt;x&lt;/b&gt; &amp;amp; ' in s.get("/setmix").text, s.get("/setmix").text))
    su.t("{expr} escapes like set:text", SH, "same as set:text", lambda s: ('<div id="e">&lt;b&gt;x&lt;/b&gt; &amp;amp; ' in s.get("/setmix").text, s.get("/setmix").text))
    su.t("is:inline style stays inline and unscoped", "docs.astro.build/en/reference/directives-reference/#isinline",
         "<style>p{color:red}</style> in html", lambda s: ("<style>p{color:red}</style>" in s.get("/inlinestyle").text.replace(" ", ""), s.get("/inlinestyle").text))

    def two(s):
        html, css = css_of(s, "/two_styles")
        return "color:red" in css and "margin:1px" in css, css[:300]
    su.t("two <style> blocks in one page both applied", SC, "both rules in css", two)
    # Astro writes literals directly: define:vars={{ n: 5 }} and {1 + 1}. Blood needs a type for them.
    out = [su]
    for nm, body, tname, exp, pred in (
            ("lit_vars", '<script define:vars={{ n: 5 }}>console.log(n)</script>', "define:vars with an inline numeric literal", "const n = 5", lambda t: "n = 5" in t),
            ("lit_expr", '<p>{1 + 1}</p>', "{1 + 1} literal expression", "<p>2</p>", lambda t: "<p>2</p>" in t)):
        s2 = Site("styles-" + nm, {"src/pages/%s.bstro" % nm: page(body)})
        s2u = Suite(s2, "styles", "cli/src/codegen.blood (untyped integer literal in emitted code)")
        s2u.t(tname, V, exp, lambda s, nm=nm, pred=pred: (pred(s.get("/" + nm).text), s.get("/" + nm).text[:300]))
        out.append(s2u)
    return out


def _css_hdr(s, path):
    m = re.search(r'href="(/_bs/[^"]+\.css)"', s.get(path).text)
    if not m:
        return (False, "no css link")
    r = s.get(m.group(1))
    return (r.status == 200 and "text/css" in r.h("content-type"), r.h("cache-control"))
