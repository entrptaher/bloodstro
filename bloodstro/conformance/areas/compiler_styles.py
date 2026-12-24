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
    return _cmp.pin_ports([su] + strategy_suites())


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
