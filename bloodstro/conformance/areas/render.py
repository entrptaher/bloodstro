"""Templating: escaping, attributes, slots, Fragment, spread, dynamic tags. Each snippet is diffed against real Astro 7.5.3 output."""
from lib import *

BOX_A = '<div class="box"><aside><slot name="side">side-fb</slot></aside><main><slot>main-fb</slot></main></div>\n'
BOX_B = BOX_A
LABEL_A = '---\nconst { text, kind = "info" } = Astro.props\n---\n<span class={kind}>{text}</span>\n'
LABEL_B = '---\nstruct Props { text: str, kind: str = "info" }\nlet { text, kind } = props\n---\n<span class={kind}>{text}</span>\n'

SHARED_A = {"components/Box.astro": BOX_A, "components/Label.astro": LABEL_A}
SHARED_B = {"src/components/Box.bstro": BOX_B, "src/components/Label.bstro": LABEL_B}

S = 'a&b<c>d"e\'f'
ITEMS = [
    dict(id="esc_text", front_astro="const s = `a&b<c>d\"e'f`", front_blood='let s = "a&b<c>d\\"e\'f"', astro="<p>{s}</p>", blood="<p>{s}</p>",
         cite="docs.astro.build/en/basics/astro-syntax: expressions are HTML-escaped"),
    dict(id="esc_attr", front_astro="const s = `a&b<c>d\"e'f`", front_blood='let s = "a&b<c>d\\"e\'f"', astro="<p title={s}>x</p>", blood="<p title={s}>x</p>"),
    dict(id="esc_html_str", front_astro='const s = "<b>x</b>"', front_blood='let s = "<b>x</b>"', astro="<p>{s}</p>", blood="<p>{s}</p>"),
    dict(id="static_entities", astro="<p>a &amp; b &lt; c &copy;</p>", blood="<p>a &amp; b &lt; c &copy;</p>"),
    dict(id="static_attr_quotes", astro="<a title='say \"hi\"' href=\"/x?a=1&amp;b=2\">x</a>", blood="<a title='say \"hi\"' href=\"/x?a=1&amp;b=2\">x</a>"),
    dict(id="textarea_escape", front_astro="const s = '</textarea><script>1</script>'", front_blood="let s = \"</textarea><script>1</script>\"",
         astro="<textarea>{s}</textarea>", blood="<textarea>{s}</textarea>"),
    dict(id="class_list", front_astro="const f = false; const t = true", front_blood="let f = false\nlet t = true",
         astro='<p class:list={["a", {b: t, c: f}, "", "d"]}>x</p>', blood='<p class:list={["a", {b: t, c: f}, "", "d"]}>x</p>',
         cite="docs.astro.build/en/reference/directives-reference#classlist: clsx semantics, falsy dropped"),
    dict(id="class_list_merge_static", front_astro="const t = true", front_blood="let t = true",
         astro='<p class="x" class:list={["a", {b: t}]}>x</p>', blood='<p class="x" class:list={["a", {b: t}]}>x</p>',
         cite="Astro: class and class:list are merged"),
    dict(id="class_list_dedupe", front_astro="", front_blood="", astro='<p class:list={["a", "a", "b"]}>x</p>', blood='<p class:list={["a", "a", "b"]}>x</p>',
         cite="Astro class:list de-duplicates tokens (Set)"),
    dict(id="class_list_nested", front_astro="const t=true", front_blood="let t = true",
         astro='<p class:list={["a", ["b", ["c", {d: t}]]]}>x</p>', blood='<p class:list={["a", ["b", ["c", {d: t}]]]}>x</p>',
         cite="clsx: nested arrays"),
    dict(id="attr_false_omitted", front_astro="const f = false", front_blood="let f = false",
         astro="<input disabled={f} data-a={f} hidden={f}>", blood="<input disabled={f} data-a={f} hidden={f}>",
         cite="docs: attribute values false/null/undefined are omitted"),
    dict(id="attr_true", front_astro="const t = true", front_blood="let t = true",
         astro="<input disabled={t} checked={t}>", blood="<input disabled={t} checked={t}>", cite="boolean attribute true renders bare"),
    dict(id="attr_data_true", front_astro="const t = true", front_blood="let t = true",
         astro="<p data-t={t}>x</p>", blood="<p data-t={t}>x</p>", cite="Astro 7.5.3 renders data-*={true} as data-t=\"true\""),
    dict(id="attr_number_zero", front_astro="const n = 0", front_blood="let n: u64 = 0",
         astro="<p data-n={n} tabindex={n}>x</p>", blood="<p data-n={n} tabindex={n}>x</p>", cite="0 is not omitted"),
    dict(id="attr_empty_string", front_astro='const e = ""', front_blood='let e = ""',
         astro="<p data-e={e}>x</p>", blood="<p data-e={e}>x</p>", cite="empty string renders data-e=\"\""),
    dict(id="void_elements", astro='<br/><img src="a.png" alt=""><hr/><input type="text">', blood='<br/><img src="a.png" alt=""><hr/><input type="text">'),
    dict(id="comment_kept", astro="<p>a</p><!-- note --><p>b</p>", blood="<p>a</p><!-- note --><p>b</p>", cite="HTML comments are preserved"),
    dict(id="set_html", front_astro='const h = "<em>t</em>&amp;"', front_blood='let h = "<em>t</em>&amp;"',
         astro="<div set:html={h}></div>", blood="<div set:html={h}></div>", cite="set:html injects unescaped"),
    dict(id="set_text", front_astro='const h = "<em>t</em> & x"', front_blood='let h = "<em>t</em> & x"',
         astro="<div set:text={h}></div>", blood="<div set:text={h}></div>", cite="set:text escapes"),
    dict(id="fragment", astro="<Fragment><b>1</b><b>2</b></Fragment>", blood="<Fragment><b>1</b><b>2</b></Fragment>", cite="Fragment renders children without wrapper"),
    dict(id="fragment_set_html", front_astro='const h = "<i>a</i><i>b</i>"', front_blood='let h = "<i>a</i><i>b</i>"',
         astro="<Fragment set:html={h} />", blood="<Fragment set:html={h} />"),
    dict(id="map_list", front_astro='const xs = ["a<", "b&"]', front_blood='let xs: Vec<str> = ["a<", "b&"]',
         astro="<ul>{xs.map(x => <li>{x}</li>)}</ul>", blood="<ul>{xs.map { x => <li>{x}</li> }}</ul>", cite="arrays of nodes render, each escaped"),
    dict(id="map_empty", front_astro='const xs = []', front_blood='let xs: Vec<str> = []',
         astro="<ul>{xs.map(x => <li>{x}</li>)}</ul>", blood="<ul>{xs.map { x => <li>{x}</li> }}</ul>"),
    dict(id="cond_and", front_astro="const c = true; const d = false", front_blood="let c = true\nlet d = false",
         astro="{c && <p>yes</p>}{d && <p>no</p>}", blood="{c && <p>yes</p>}{d && <p>no</p>}", cite="{cond && <x/>}; false renders nothing"),
    dict(id="slot_default_named", astro='<Box><span>def</span><b slot="side">S</b></Box>', blood='<Box><span>def</span><b slot="side">S</b></Box>',
         front_astro='import Box from "../components/Box.astro"', front_blood='import Box from "../components/Box.bstro"',
         cite="docs.astro.build/en/basics/astro-components#slots: default and named; slot attr is consumed"),
    dict(id="slot_fallback", astro='<Box />', blood='<Box />',
         front_astro='import Box from "../components/Box.astro"', front_blood='import Box from "../components/Box.bstro"',
         cite="slot fallback content renders when nothing is passed"),
    dict(id="slot_fallback_partial", astro='<Box><i>only main</i></Box>', blood='<Box><i>only main</i></Box>',
         front_astro='import Box from "../components/Box.astro"', front_blood='import Box from "../components/Box.bstro"'),
    dict(id="slot_fragment_named", astro='<Box><Fragment slot="side"><i>1</i><i>2</i></Fragment>m</Box>', blood='<Box><Fragment slot="side"><i>1</i><i>2</i></Fragment>m</Box>',
         front_astro='import Box from "../components/Box.astro"', front_blood='import Box from "../components/Box.bstro"',
         cite="<Fragment slot=x> contributes only its children"),
    dict(id="slot_escaped_child", front_astro='import Box from "../components/Box.astro"\nconst s="<x>"', front_blood='import Box from "../components/Box.bstro"\nlet s = "<x>"',
         astro="<Box>{s}</Box>", blood="<Box>{s}</Box>"),
    dict(id="component_props_default", front_astro='import Label from "../components/Label.astro"', front_blood='import Label from "../components/Label.bstro"',
         astro='<Label text="a" /><Label text="b&c" kind="warn" />', blood='<Label text="a" /><Label text="b&c" kind="warn" />', cite="props with defaults via destructuring"),
    dict(id="component_prop_expr_escape", front_astro='import Label from "../components/Label.astro"\nconst t = "<i>"', front_blood='import Label from "../components/Label.bstro"\nlet t = "<i>"',
         astro='<Label text={t} />', blood='<Label text={t} />'),
    dict(id="style_attr_string", astro='<p style="color:red;background:url(a.png)">x</p>', blood='<p style="color:red;background:url(a.png)">x</p>'),
    dict(id="script_inline_passthrough", astro='<script is:inline>if (1 < 2 && "a") window.x = "<b>"</script>', blood='<script is:inline>if (1 < 2 && "a") window.x = "<b>"</script>',
         cite="is:inline scripts are emitted unchanged"),
    dict(id="body_text_braces", front_astro='const a = 1', front_blood='let a: u64 = 1', astro="<p>a={a} b={a + 1}</p>", blood="<p>a={a} b={a + 1}</p>"),
]
# features that Blood does not (yet) take in the same shape: each is built alone so a compile error only fails itself
RISKY = [
    dict(id="spread_props", front_astro="const p = {id: 'x', 'data-a': 1}", front_blood='let p = [("id", "x"), ("data-a", "1")]',
         astro="<p {...p}>x</p>", blood="<p {...p}>x</p>", cite="docs.astro.build/en/basics/astro-syntax#spread-attributes (P0 'spread props')",
         expect='<p id="x" data-a="1">x</p>'),
    dict(id="dynamic_tag", front_astro="const Tag = 'h2'", front_blood='let Tag = "h2"',
         astro='<Tag class="a">x</Tag>', blood='<Tag class="a">x</Tag>', cite="docs.astro.build/en/basics/astro-syntax#dynamic-tags (P0 'dynamic tag')",
         expect='<h2 class="a">x</h2>'),
    dict(id="fragment_shorthand", astro="<><b>1</b><b>2</b></>", blood="<><b>1</b><b>2</b></>", cite="Astro: <>...</> fragment shorthand",
         expect="<b>1</b><b>2</b>"),
    dict(id="attr_shorthand", front_astro="const id = 'z'", front_blood='let id = "z"', astro="<p {id}>x</p>", blood="<p {id}>x</p>",
         cite="Astro: {name} shorthand attribute", expect='<p id="z">x</p>'),
    dict(id="style_object", front_astro="const c = 'red'", front_blood='let c = "red"', astro="<p style={{color: c}}>x</p>", blood="<p style={{color: c}}>x</p>",
         cite="Astro: style={{obj}} object form", expect='<p style="color:red">x</p>'),
    dict(id="is_raw", astro="<div is:raw>{not an expr}</div>", blood="<div is:raw>{not an expr}</div>", cite="is:raw (P0 attributes row)",
         expect="<div>{not an expr}</div>"),
]


def suites():
    out = twin_suites("render", "render", SHARED_A, SHARED_B, ITEMS, suspect="cli/src/codegen.blood (template codegen), rt/src/render.blood")
    for it in RISKY:
        out += twin_suites("render", "render-" + it["id"], SHARED_A, SHARED_B, [it], suspect="cli/src/parse.blood / codegen.blood (feature not implemented)")
    return out
