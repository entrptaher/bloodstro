"""Compiler: `Astro.slots.render(name, args)` and slots written as functions, diffed against Astro 7.5.3 output.
Pure function slots compile to module-level functions so arguments also work in expressions (see compiler_r6_slots.py);
function slots capturing outer frontmatter locals use escaped marker substitution."""
from lib import *
import _cmp

BOXF_A = """---
const html = await Astro.slots.render("default", ["<i>", "x&y"]);
const miss = await Astro.slots.render("nope");
---
<div set:html={html}></div><span>[{miss}]</span>
"""
BOXF_B = """---
let html = slots.render("default", ["<i>", "x&y"])
let miss = slots.render("nope")
---
<div set:html={html}></div><span>[{miss}]</span>
"""
BOXP_A = """---
const a = await Astro.slots.render("default");
const b = await Astro.slots.render("side", ["ignored"]);
---
<main set:html={a}></main><aside set:html={b}></aside>
"""
BOXP_B = """---
let a = slots.render("default")
let b = slots.render("side", ["ignored"])
---
<main set:html={a}></main><aside set:html={b}></aside>
"""
TWICE_A = """---
const one = await Astro.slots.render("default", ["1"]);
const two = await Astro.slots.render("default", ["2"]);
---
<p set:html={one + "|" + two}></p>
"""
TWICE_B = """---
let one = slots.render("default", ["1"])
let two = slots.render("default", ["2"])
---
<p set:html={"${one}|${two}"}></p>
"""
SA = {"components/BoxF.astro": BOXF_A, "components/BoxP.astro": BOXP_A, "components/Twice.astro": TWICE_A}
SB = {"src/components/BoxF.bstro": BOXF_B, "src/components/BoxP.bstro": BOXP_B, "src/components/Twice.bstro": TWICE_B}

IA = 'import BoxF from "../components/BoxF.astro"; import BoxP from "../components/BoxP.astro"; import Twice from "../components/Twice.astro";'
IB = 'import BoxF from "../components/BoxF.bstro"\nimport BoxP from "../components/BoxP.bstro"\nimport Twice from "../components/Twice.bstro"'

ITEMS = [
    dict(id="slot_fn_args", front_astro=IA, front_blood=IB,
         astro="<BoxF>{(a, b) => <p>{a}-{b}</p>}</BoxF>", blood="<BoxF>{(a, b) => <p>{a}-{b}</p>}</BoxF>",
         cite="docs.astro.build/en/reference/api-reference#astroslots: slots.render(name, args) calls a function slot"),
    dict(id="slot_fn_attr", front_astro=IA, front_blood=IB,
         astro="<BoxF>{(a) => <em class={a} title={a}>t</em>}</BoxF>", blood="<BoxF>{(a) => <em class={a} title={a}>t</em>}</BoxF>"),
    dict(id="slot_render_plain", front_astro=IA, front_blood=IB,
         astro='<BoxP><b>hi</b><i slot="side">s</i></BoxP>', blood='<BoxP><b>hi</b><i slot="side">s</i></BoxP>',
         cite="slots.render returns the slot's HTML string; missing slots render as an empty string"),
    dict(id="slot_fn_twice", front_astro=IA, front_blood=IB,
         astro="<Twice>{(n) => <u>#{n}</u>}</Twice>", blood="<Twice>{(n) => <u>#{n}</u>}</Twice>",
         cite="the same function slot can be rendered several times with different arguments"),
]


def suites():
    return _cmp.pin_ports(twin_suites("compiler_slots", "cslots", SA, SB, ITEMS, suspect="cli/src/codegen.blood gen_slot_body, parse.blood rewrite_slots_render, gen.blood slot_render"))
