"""Compiler: styles. `<style define:vars={{...}}>` writes `style="--c: red;"` on every element of the template (Astro 7.5.3),
diffed against a real Astro build of the same template."""
import re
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
    return _cmp.pin_ports([su])
