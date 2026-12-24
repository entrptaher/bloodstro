"""Compiler: styles. `<style define:vars={{...}}>` writes `style="--c: red;"` on every element of the template (Astro 7.5.3),
diffed against a real Astro build of the same template."""
import os, re, shutil, subprocess
from lib import *
import _cmp

ITEMS = [
    dict(id="dv_basic", front_astro="const c = 'red'", front_blood='let c = "red"',
         astro="<div class=\"x\"><p>hi</p></div><span>s</span><style define:vars={{ c }}>.x { color: var(--c) }</style>",
         blood="<div class=\"x\"><p>hi</p></div><span>s</span><style define:vars={{ c: c }}>.x { color: var(--c) }</style>",
         cite="docs.astro.build/en/reference/directives-reference#definevars: variables are available to the style"),
    dict(id="dv_two_vars", front_astro="const c = 'red'", front_blood='let c = "red"',
         astro="<p>a</p><style define:vars={{ c, w: 3 }}>p { color: var(--c); width: var(--w) }</style>",
         blood="<p>a</p><style define:vars={{ c: c, w: 3 }}>p { color: var(--c); width: var(--w) }</style>"),
    dict(id="dv_existing_style", front_astro="const c = 'red'", front_blood='let c = "red"',
         astro="<p style=\"margin:0\">a</p><p style=\"top:1px;\">b</p><style define:vars={{ c }}>p { color: var(--c) }</style>",
         blood="<p style=\"margin:0\">a</p><p style=\"top:1px;\">b</p><style define:vars={{ c: c }}>p { color: var(--c) }</style>"),
    dict(id="dv_object_style", front_astro="const c = 'red'", front_blood='let c = "red"',
         astro="<p style={{ color: 'blue' }}>a</p><style define:vars={{ c }}>p { margin: var(--c) }</style>",
         blood="<p style={{ color: \"blue\" }}>a</p><style define:vars={{ c: c }}>p { margin: var(--c) }</style>"),
    dict(id="dv_document", front_astro="const c = 'red'", front_blood='let c = "red"',
         astro="<html><head><title>t</title></head><body><main><p>x</p></main><img src=\"a.png\"><br></body></html><style define:vars={{ c }}>p { color: var(--c) }</style>",
         blood="<html><head><title>t</title></head><body><main><p>x</p></main><img src=\"a.png\"><br></body></html><style define:vars={{ c: c }}>p { color: var(--c) }</style>",
         cite="every element of the template gets the variables, html and body included, head content does not"),
    dict(id="dv_escaped_value", front_astro="const c = 'a\"b'", front_blood='let c = "a\\"b"',
         astro="<p>x</p><style define:vars={{ c }}>p { content: var(--c) }</style>",
         blood="<p>x</p><style define:vars={{ c: c }}>p { content: var(--c) }</style>"),
]


def strip_css(h):
    """Drop stylesheet delivery (Astro inlines small CSS and scopes with data-astro-cid, Bloodstro links a file and scopes with :where):
    what is compared is the markup, including every `style` attribute."""
    h = re.sub(r"<style>.*?</style>", "", h, flags=re.S)
    h = re.sub(r"<link[^>]*rel=\"stylesheet\"[^>]*>", "", h)
    h = re.sub(r' data-astro-cid-[a-z0-9]+(="")?', "", h)
    return canon(h)


def suites():
    tw = Twin("cstyles")
    tw.build({}, {it["id"]: "---\n%s\n---\n%s\n" % (it["front_astro"], it["astro"]) for it in ITEMS})
    files = {"src/pages/%s.bstro" % it["id"]: "---\n%s\n---\n%s\n" % (it["front_blood"], it["blood"]) for it in ITEMS}
    site = Site("cstyles", files, output="server")
    su = Suite(site, "compiler_styles", "cli/src/codegen.blood gen_style_with_vars, collect_define_vars")
    for it in ITEMS:
        def fn(s, it=it):
            r = s.get("/" + it["id"])
            theirs = tw.pages.get(it["id"])
            if theirs is None:
                return False, "Astro twin did not build: " + tail(tw.log)
            a, b = strip_css(r.text), strip_css(theirs)
            return r.status == 200 and a == b, "ours=%s | astro=%s" % (a, b)
        su.t(it["id"], it.get("cite", "Astro 7.5.3 output of the same template (stylesheet delivery and scope marker removed)"),
             "same markup and style attributes as Astro", fn)
    return _cmp.pin_ports([su] + strategy_suites()) + [CssForm()]


# ---- scopedStyleStrategy ----
STRATEGIES = [("attribute", ".Attribute"), ("class", ".Class"), ("where", ".Where")]
SCOPED_ASTRO = '<div class="a"><p class="b b2">hi</p><span>x</span></div><style>p { color: red } .a > .b, span + span { margin: 0 } p::before { content: "x" } :global(.g) p { top: 1px }</style>'
SCOPED_BLOOD = SCOPED_ASTRO


def astro_with_strategy(name, strategy):
    d = os.path.join(TMP, "astro-" + name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "src", "pages"))
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
    open(os.path.join(d, "astro.config.mjs"), "w").write("export default { devToolbar: { enabled: false }, scopedStyleStrategy: %r }\n" % strategy)
    open(os.path.join(d, "src", "pages", "index.astro"), "w").write("---\n---\n%s\n" % SCOPED_ASTRO)
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
    p = os.path.join(d, "dist", "index.html")
    return open(p).read() if os.path.exists(p) else None, r.stdout + r.stderr


def norm_scope(html):
    """Scope tokens (hash dependent) replaced by fixed names; stylesheet delivery made equal."""
    h = html
    h = re.sub(r"astro-[a-z0-9]{8}", "SC", h)
    h = re.sub(r"data-astro-cid-[a-z0-9]{8}", "data-cid-SC", h)
    h = re.sub(r"bs-[0-9a-f]{8,10}", "SC", h)
    h = re.sub(r"data-bs-cid-[0-9a-f]{8,10}", "data-cid-SC", h)
    return h


def style_facts(site, html):
    css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
    for href in re.findall(r'<link[^>]*rel="stylesheet"[^>]*href="([^"]+)"', html) + re.findall(r'<link[^>]*href="([^"]+)"[^>]*rel="stylesheet"', html):
        css += site.get(href).text
    body = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.S)
    body = re.sub(r"<link[^>]*rel=\"stylesheet\"[^>]*>", "", body)
    body = re.sub(r"<link[^>]*href=\"[^\"]+\"[^>]*rel=\"stylesheet\"[^>]*>", "", body)
    return re.sub(r"\s+", "", norm_scope(css)).replace("::before", ":before"), canon(norm_scope(body))


def strategy_suites():
    out = []
    for strategy, variant in STRATEGIES:
        theirs, log = astro_with_strategy("cscope-" + strategy, strategy)
        site = Site("cscope-" + strategy, {"src/pages/index.bstro": "---\n---\n" + SCOPED_BLOOD + "\n"}, output="server",
                    config_extra="        scoped_style_strategy: %s" % variant)
        su = Suite(site, "compiler_styles", "cli/src/css.blood scope_mark, codegen.blood scope_attr, rt Config.scoped_style_strategy")

        def fn(s, theirs=theirs, log=log):
            if theirs is None:
                return False, "Astro twin did not build: " + tail(log)
            r = s.get("/")
            a, b = style_facts(s, r.text), style_facts(s, theirs)
            return r.status == 200 and a == b, "ours=%s | astro=%s" % (a, b)
        su.t("scopedStyleStrategy %s" % strategy, "docs.astro.build/en/reference/configuration-reference#scopedstylestrategy",
             "same scoped selectors and element markers as Astro", fn)
        out.append(su)
    return out


# ---- CSS output form (compare referee, SCORE #9/#10): every page links ONE stylesheet holding only the rules that page can match ----
BIG = "".join(".rule-%d{margin:%dpx}" % (i, i) for i in range(400)) + ".used-big{color:red}" + "".join(".unused-%d{padding:%dpx}" % (i, i) for i in range(200))
A_CLASSES = " ".join("rule-%d" % i for i in range(0, 300))
B_CLASSES = " ".join("rule-%d" % i for i in range(300, 400))
SMALL = ".card{padding:1px}.card:hover{opacity:.5}.never{x:y}"
ONLY_A = ".only-a{color:blue}.gone-a{color:green}"
LAYOUT_B = '---\nimport "../styles/big.css"\nimport "../styles/small.css"\n---\n<html><head><title>t</title></head><body><slot /></body></html>\n'
LAYOUT_A = '---\nimport "../styles/big.css";\nimport "../styles/small.css";\n---\n<html><head><title>t</title></head><body><slot /></body></html>\n'


class CssForm:
    def __init__(self):
        self.files = {"src/styles/big.css": BIG, "src/styles/small.css": SMALL, "src/styles/only-a.css": ONLY_A, "src/layouts/L.bstro": LAYOUT_B,
                      "src/pages/a.bstro": '---\nimport L from "../layouts/L.bstro"\nimport "../styles/only-a.css"\n---\n<L><p class="used-big card only-a %s">a</p></L>\n' % A_CLASSES,
                      "src/pages/c.bstro": '<html><head><title>c</title></head><body><p>c</p></body></html>\n',
                      "src/pages/b.bstro": '---\nimport L from "../layouts/L.bstro"\n---\n<L><p class="card %s">b</p></L>\n' % B_CLASSES}
        self.site = Site("ccssform", self.files, output="static", config_extra='        inline_stylesheets: "never"')

    def run(self):
        built = self.site.build()
        d = os.path.join(self.site.dir, "dist")
        ours = {p: open(os.path.join(d, p, "index.html")).read() for p in ("a", "b")} if built else {}

        def links(h):
            return re.findall(r'<link[^>]*rel="stylesheet"[^>]*href="([^"]+\.css)"', h)
        la, lb = links(ours.get("a", "")), links(ours.get("b", ""))
        ok1 = built and len(la) == 2 and len(lb) == 2 and la[0] == lb[0] and la[1] != lb[1] and "<style" not in ours["a"] and "<style" not in ours["b"]
        record("compiler_styles", "CSS output form: a page links the shared rules file, then its own; no inline block",
               "compare referee (SCORE #9/#10/#11): a page ships little it cannot match, shared rules are on disk once; docs.astro.build/en/reference/configuration-reference/#buildinlinestylesheets ('never')",
               "a and b link the same first file and a different second file, no <style>",
               ok1, "links a=%s b=%s style a=%d b=%d" % (la, lb, len(re.findall(r"<style", ours.get("a", ""))), len(re.findall(r"<style", ours.get("b", "")))), "", "cli/src/cssout.blood, csssplit.blood")
        rd = lambda h: open(os.path.join(d, h.lstrip("/"))).read()
        fs, fa, fb = (rd(la[0]), rd(la[1]), rd(lb[1])) if ok1 else ("", "", "")
        ok2 = ok1 and ".card{" in fs and ".card:hover" in fs and ".card{" not in fa + fb and ".rule-1{" not in fs + fb
        ok2 = ok2 and ".used-big" in fa and ".rule-1{" in fa and ".rule-299{" in fa and ".rule-350{" not in fa and ".only-a{" in fa and ".gone-a" not in fa
        ok2 = ok2 and ".rule-350{" in fb and ".used-big" not in fb and ".only-a" not in fb and ".unused-3{" not in fs + fa + fb and ".never" not in fs + fa + fb
        record("compiler_styles", "the shared file holds the rules both pages use; each own file only what its page can match",
               "design/tools/CSS_PRUNE.md (token presence); hover rules survive", "shared: .card .card:hover; a: .rule-1 .rule-299 .only-a; b: .rule-350; .unused-3 .never .gone-a nowhere",
               ok2, "shared=%r a: rule-1=%s rule-350=%s; b: rule-350=%s rule-1=%s" % (fs[:80], ".rule-1{" in fa, ".rule-350{" in fa, ".rule-350{" in fb, ".rule-1{" in fb), "", "cli/src/cssout.blood, csssplit.blood")
        # pages with the same pruned text share one file; the inline limit still applies when the config asks for it
        site2 = Site("ccssform2", self.files, output="static", config_extra='        inline_stylesheets: "always"')
        built2 = site2.build()
        h2 = open(os.path.join(site2.dir, "dist", "b", "index.html")).read() if built2 else ""
        ok3 = built2 and len(re.findall(r"<style>", h2)) == 1 and "<link" not in h2.replace('<link rel="icon"', "") and ".rule-350{" in h2
        record("compiler_styles", "inline_stylesheets always puts the page's pruned CSS in one <style>", "docs.astro.build/en/reference/configuration-reference/#buildinlinestylesheets ('always')",
               "b has exactly one <style> with .rule-350 and no stylesheet link", ok3, "style=%d" % len(re.findall(r"<style>", h2)), "", "cli/src/cssout.blood")
