"""Compiler: expression forms in templates (ternary `a ? b : c`). Each snippet is diffed against real Astro 7.5.3 output."""
import re
from lib import *
import _cmp

ITEMS = [
    dict(id="ternary_text", front_astro="const on = true; const off = false", front_blood="let on = true\nlet off = false",
         astro="<p>{on ? 'yes' : 'no'}|{off ? 'yes' : 'no'}</p>", blood="<p>{on ? \"yes\" : \"no\"}|{off ? \"yes\" : \"no\"}</p>",
         cite="docs.astro.build/en/reference/astro-syntax: JS expressions incl. conditional operator"),
    dict(id="ternary_markup", front_astro="const n = 3", front_blood="let n: u64 = 3",
         astro="<p>{n > 2 ? <b>many</b> : <i>few</i>}</p>", blood="<p>{n > 2 ? <b>many</b> : <i>few</i>}</p>",
         cite="docs.astro.build/en/basics/astro-syntax#dynamic-html: conditional markup"),
    dict(id="ternary_markup_else_empty", front_astro="const n = 0", front_blood="let n: u64 = 0",
         astro="<p>{n > 2 ? <b>many</b> : ''}</p>", blood="<p>{n > 2 ? <b>many</b> : \"\"}</p>"),
    dict(id="ternary_attr", front_astro="const on = true", front_blood="let on = true",
         astro="<p class={on ? 'a' : 'b'} data-x={on ? 'p' : 'q'}>x</p>", blood="<p class={on ? \"a\" : \"b\"} data-x={on ? \"p\" : \"q\"}>x</p>"),
    dict(id="ternary_nested", front_astro="const n = 5", front_blood="let n: u64 = 5",
         astro="<p>{n < 3 ? 'low' : n < 8 ? 'mid' : 'high'}</p>", blood="<p>{n < 3 ? \"low\" : n < 8 ? \"mid\" : \"high\"}</p>",
         cite="the conditional operator is right associative"),
    dict(id="ternary_multiline", front_astro="const on = false", front_blood="let on = false",
         astro="<p>{on\n  ? <b>A</b>\n  : <i>B</i>}</p>", blood="<p>{on\n  ? <b>A</b>\n  : <i>B</i>}</p>"),
    dict(id="ternary_number", front_astro="const on = true", front_blood="let on = true",
         astro="<p>{on ? 1 : 2}</p>", blood="<p>{on ? 1 : 2}</p>"),
    dict(id="ternary_in_map", front_astro="const xs = [1, 2, 3]", front_blood="let xs: Vec<u64> = [1, 2, 3]",
         astro="<ul>{xs.map(x => <li>{x > 1 ? 'big' : 'small'}</li>)}</ul>", blood="<ul>{xs.map { x => <li>{x > 1 ? \"big\" : \"small\"}</li> }}</ul>"),
    dict(id="ternary_and_cond", front_astro="const a = true; const b = false", front_blood="let a = true\nlet b = false",
         astro="<p>{a && b ? <i>1</i> : <u>2</u>}</p>", blood="<p>{a && b ? <i>1</i> : <u>2</u>}</p>"),
    dict(id="ternary_class_list", front_astro="const on = true", front_blood="let on = true",
         astro="<p class:list={['x', on ? 'y' : 'z']}>t</p>", blood="<p class:list={[\"x\", on ? \"y\" : \"z\"]}>t</p>"),
]


ORDER_ASTRO = '---\nconst id = "top";\n---\n<h1 class="big" id={id} title="t">x</h1><p data-a="1" class:list={["c", { d: true }]} id="p">y</p><b title="b" class="z">z</b>\n'
ORDER_BLOOD = '---\nlet id = "top"\n---\n<h1 class="big" id={id} title="t">x</h1><p data-a="1" class:list={["c", { d: true }]} id="p">y</p><b title="b" class="z">z</b>\n'


def attr_names(html):
    out = []
    for tag in ("h1", "p", "b"):
        m = re.search(r"<%s(\s[^>]*)>" % tag, html)
        out.append(re.findall(r'\s([a-zA-Z:-]+)=', m.group(1)) if m else None)
    return out


class OrderSuite:
    """Attribute order: `canon` sorts attributes, so this compares the raw start tags."""
    def __init__(self):
        self.site = Site("cexpr-order", {"src/pages/order.bstro": ORDER_BLOOD}, output="server")

    def run(self):
        tw = Twin("cexpr-order")
        tw.build({}, {"order": ORDER_ASTRO})
        theirs = tw.pages.get("order")
        built = self.site.build() and self.site.start()
        ours = ""
        try:
            ours = self.site.get("/order").text if built else ""
        finally:
            self.site.stop()
        a, b = attr_names(ours), attr_names(theirs or "")
        ok = theirs is not None and a == b
        record("compiler_expr", "attributes keep source order (class where it is written)", "Astro writes attributes in source order",
               "same attribute order as Astro for h1, p and b", ok, "ours=%s | astro=%s" % (a, b), "", "cli/src/codegen.blood gen_attrs")


def suites():
    return _cmp.pin_ports([OrderSuite()] + twin_suites("compiler_expr", "cexpr", {}, {}, ITEMS, suspect="cli/src/parse.blood rewrite_ternary, codegen.blood gen_markup_code"))
