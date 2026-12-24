"""Compiler: template syntax sweep. Each snippet is built with Astro 7.5.3 and with Bloodstro (Blood spelling of the
frontmatter and expressions) and the canonical HTML must be equal."""
from lib import *
import _cmp

D = "docs.astro.build/en/basics/astro-syntax"
BOX_A = "---\nconst { title = 'T' } = Astro.props;\n---\n<section><h2>{title}</h2><slot>fallback</slot><footer><slot name=\"foot\" /></footer></section>\n"
BOX_B = "---\nstruct Props { title: str = \"T\" }\nlet { title } = props\n---\n<section><h2>{title}</h2><slot>fallback</slot><footer><slot name=\"foot\" /></footer></section>\n"
SA = {"components/Box.astro": BOX_A}
SB = {"src/components/Box.bstro": BOX_B}
IA = 'import Box from "../components/Box.astro";'
IB = 'import Box from "../components/Box.bstro"'


def it(id, astro, blood=None, fa="", fb=None, cite=D):
    return dict(id=id, astro=astro, blood=astro if blood is None else blood, front_astro=fa, front_blood=fa if fb is None else fb, cite=cite)


ITEMS = [
    it("attr_forms", '<a href={url} title="t" data-n={n} hidden={true} data-no={false}>x</a>',
       fa="const url = '/x'; const n = 3; ", fb='let url = "/x"\nlet n: u64 = 3'),
    it("attr_bool", '<input disabled checked={on} required={off} readonly>', fa="const on = true; const off = false;", fb="let on = true\nlet off = false"),
    it("attr_enumerated", '<div draggable={false} contenteditable="true" spellcheck={true}>x</div>'),
    it("attr_quotes", "<p title={t} data-q={t}>x</p>", fa="const t = 'a\"b&c<d';", fb='let t = "a\\"b&c<d"'),
    it("attr_unquoted", "<p id=x class='y z' data-a=\"1\">t</p>"),
    it("attr_template_literal", "<a href={`/a/${id}/b`}>x</a>", '<a href={"/a/${id}/b"}>x</a>', fa="const id = 7;", fb="let id: u64 = 7"),
    it("attr_concat_class", "<p class={'a-' + x}>t</p>", '<p class={"a-${x}"}>t</p>', fa="const x = 'q';", fb='let x = "q"'),
    it("style_object", "<p style={{ color: 'red', fontSize: '12px' }}>t</p>", '<p style={{ color: "red", fontSize: "12px" }}>t</p>'),
    it("style_string", '<p style="color: red; margin: 0">t</p>'),
    it("class_merge", '<p class="a b" class:list={["c", { d: on, e: off }]}>t</p>', '<p class="a b" class:list={["c", { d: on, e: off }]}>t</p>',
       fa="const on = true; const off = false;", fb="let on = true\nlet off = false"),
    it("class_list_nested", '<p class:list={["a", ["b", on && "c"], { d: off }]}>t</p>', fa="const on = true; const off = false;", fb="let on = true\nlet off = false"),
    it("fragment_short", "<><p>a</p><p>b</p></>"),
    it("fragment_named", "<Fragment><b>x</b><i>y</i></Fragment>"),
    it("set_html", "<div set:html={h}></div>", fa="const h = '<b>x</b> & y';", fb='let h = "<b>x</b> & y"'),
    it("set_text", "<div set:text={t}></div>", fa="const t = '<b>x</b> & y';", fb='let t = "<b>x</b> & y"'),
    it("html_comment", "<!-- keep --><p>x</p>"),
    it("entities", "<p>&lt; &amp; &copy; &#169; &nbsp;|</p>"),
    it("is_raw", "<div is:raw>{x} {{ y }}</div>"),
    it("and_cond", "<p>{on && <b>y</b>}{off && <b>n</b>}</p>", fa="const on = true; const off = false;", fb="let on = true\nlet off = false"),
    it("ternary_len", "<div>{xs.length > 0 ? <ul>{xs.map(x => <li>{x}</li>)}</ul> : <p>none</p>}</div>",
       "<div>{xs.len() > 0 ? <ul>{xs.map { x => <li>{x}</li> }}</ul> : <p>none</p>}</div>",
       fa="const xs = ['a', 'b'];", fb='let xs: Vec<str> = ["a", "b"]'),
    it("text_escape", "<p>{t}</p>", fa="const t = '<script>alert(1)</script> & \"q\"';", fb='let t = "<script>alert(1)</script> & \\"q\\""'),
    it("number_math", "<p>{n * 2}|{n + 1}|{1.5}</p>", "<p>{n * 2}|{n + 1}|{1.5}</p>", fa="const n = 4;", fb="let n: u64 = 4"),
    it("void_elements", "<p>a<br>b<br/><img src=\"x.png\" alt=\"\"><hr></p>"),
    it("pre_whitespace", "<pre>  a\n    b\n</pre>"),
    it("textarea", "<textarea>\n  x\n</textarea>"),
    it("svg_camel", '<svg viewBox="0 0 10 10" xmlns="http://www.w3.org/2000/svg"><path d="M0 0L10 10" strokeWidth="2" stroke-linecap="round"/></svg>'),
    it("table_plain", "<table><tr><td>a</td><td>b</td></tr></table>"),
    it("jsonld_inline", '<script type="application/ld+json" is:inline>{"a":1}</script>'),
    it("component_slots", '<Box title="X"><p>body</p><b slot="foot">f</b></Box>', fa=IA, fb=IB),
    it("component_defaults", "<Box />", fa=IA, fb=IB),
    it("component_fallback", '<Box title="Y"></Box>', fa=IA, fb=IB),
    it("data_attrs", '<div data-a="1" data-b={b} data-c={n}>x</div>', fa="const b = 'q'; const n = 0;", fb='let b = "q"\nlet n: u64 = 0'),
    it("expression_in_text", "<p>a {x} b {y}</p>", fa="const x = 1; const y = 'z';", fb='let x: u64 = 1\nlet y = "z"'),
    it("alpine_attrs", "<div x-data=\"{ open: false }\"><button @click=\"open = !open\" :class=\"open && 'on'\" x-on:keyup.enter=\"go()\">t</button><p x-show=\"open\" x-cloak>x</p></div>",
       cite="docs.astro.build/en/guides/integrations-guide/alpinejs: Alpine attributes are written in templates as is"),
    it("map_nested", "<ul>{rows.map(r => <li>{r.map(c => <b>{c}</b>)}</li>)}</ul>", "<ul>{rows.map { r => <li>{r.map { c => <b>{c}</b> }}</li> }}</ul>",
       fa="const rows = [['a','b'],['c']];", fb='let rows: Vec<Vec<str>> = [["a", "b"], ["c"]]'),
]


def suites():
    return _cmp.pin_ports(twin_suites("compiler_template", "ctpl", SA, SB, ITEMS, suspect="cli/src/parse.blood, codegen.blood"))
