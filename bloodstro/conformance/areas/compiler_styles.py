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
    os.symlink(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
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


# ---- CSS output form (REQUESTS 4f36e14): shared module files, inline under 4 KB, union prune ----
BIG = "".join(".rule-%d{margin:%dpx}" % (i, i) for i in range(400)) + ".used-big{color:red}" + "".join(".unused-%d{padding:%dpx}" % (i, i) for i in range(200))
A_CLASSES = " ".join("rule-%d" % i for i in range(0, 300))
B_CLASSES = " ".join("rule-%d" % i for i in range(300, 400))
SMALL = ".card{padding:1px}.card:hover{opacity:.5}.never{x:y}"
LAYOUT_B = '---\nimport "../styles/big.css"\nimport "../styles/small.css"\n---\n<html><head><title>t</title></head><body><slot /></body></html>\n'
LAYOUT_A = '---\nimport "../styles/big.css";\nimport "../styles/small.css";\n---\n<html><head><title>t</title></head><body><slot /></body></html>\n'


class CssForm:
    def __init__(self):
        self.files = {"src/styles/big.css": BIG, "src/styles/small.css": SMALL, "src/layouts/L.bstro": LAYOUT_B,
                      "src/pages/a.bstro": '---\nimport L from "../layouts/L.bstro"\n---\n<L><p class="used-big card %s">a</p></L>\n' % A_CLASSES,
                      "src/pages/b.bstro": '---\nimport L from "../layouts/L.bstro"\n---\n<L><p class="%s">b</p></L>\n' % B_CLASSES}
        self.site = Site("ccssform", self.files, output="static")

    def astro(self):
        d = os.path.join(TMP, "astro-ccssform")
        shutil.rmtree(d, ignore_errors=True)
        for sub in ("src/pages", "src/layouts", "src/styles"):
            os.makedirs(os.path.join(d, sub))
        os.symlink(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
        open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(d, "astro.config.mjs"), "w").write("export default { devToolbar: { enabled: false } }\n")
        open(os.path.join(d, "src/styles/big.css"), "w").write(BIG)
        open(os.path.join(d, "src/styles/small.css"), "w").write(SMALL)
        open(os.path.join(d, "src/layouts/L.astro"), "w").write(LAYOUT_A)
        open(os.path.join(d, "src/pages/a.astro"), "w").write('---\nimport L from "../layouts/L.astro";\n---\n<L><p class="used-big card %s">a</p></L>\n' % A_CLASSES)
        open(os.path.join(d, "src/pages/b.astro"), "w").write('---\nimport L from "../layouts/L.astro";\n---\n<L><p class="%s">b</p></L>\n' % B_CLASSES)
        subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
        return {p: open(os.path.join(d, "dist", p, "index.html")).read() for p in ("a", "b")}

    def run(self):
        built = self.site.build()
        d = os.path.join(self.site.dir, "dist")
        ours = {p: open(os.path.join(d, p, "index.html")).read() for p in ("a", "b")} if built else {}
        theirs = self.astro()

        def shape(h):
            return (len(re.findall(r'<link[^>]*rel="stylesheet"', h)), len(re.findall(r"<style", h)))
        ok1 = built and all(shape(ours[p])[0] == shape(theirs[p])[0] == 1 for p in ("a", "b")) and shape(ours["a"])[1] == 1 and shape(ours["b"])[1] == 0
        record("compiler_styles", "CSS output form: the big shared module stays a file (one link like Astro's), the small module is inlined where it matches",
               "docs.astro.build/en/reference/configuration-reference/#buildinlinestylesheets ('auto': under 4 KB inline); lead decision REQUESTS 4f36e14 (per module, after the union prune)",
               "one stylesheet link per page (Astro: one); page a has one inline block (small.css), page b none (nothing in it matches b)",
               ok1, "ours=%s astro=%s" % ({p: shape(ours.get(p, "")) for p in ("a", "b")}, {p: shape(theirs[p]) for p in ("a", "b")}), "", "cli/src/gen.blood, cssout.blood")
        hrefs = {p: re.findall(r'<link[^>]*href="([^"]+\.css)"', ours.get(p, "")) for p in ("a", "b")}
        same_file = built and hrefs["a"] == hrefs["b"] and len(hrefs["a"]) == 1
        big = open(os.path.join(d, hrefs["a"][0].lstrip("/"))).read() if same_file else ""
        ok2 = same_file and ".used-big" in big and ".rule-1{" in big and ".rule-350{" in big and ".unused-3{" not in big
        record("compiler_styles", "a shared module is one file for both pages, pruned against the union of their tokens",
               "REQUESTS 4f36e14 (lead): union prune, one shared file per module", "same href on both pages; rules of either page kept, others gone",
               ok2, "hrefs=%s big has rule-1=%s rule-350=%s unused-3=%s" % (hrefs, ".rule-1{" in big, ".rule-350{" in big, ".unused-3{" in big), "", "cli/src/cssout.blood")
        a_inline = "".join(re.findall(r"<style>(.*?)</style>", ours.get("a", ""), re.S))
        b_inline = "".join(re.findall(r"<style>(.*?)</style>", ours.get("b", ""), re.S))
        ok3 = built and ".card{" in a_inline and ".card:hover" in a_inline and ".never" not in a_inline and ".card" not in b_inline
        record("compiler_styles", "an inlined module keeps only what its page can match", "design/tools/CSS_PRUNE.md (token presence; hover rules survive)",
               "page a keeps .card and .card:hover, drops .never; page b keeps neither", ok3, "a=%r b=%r" % (a_inline[:120], b_inline[:120]), "", "cli/src/cssout.blood")
