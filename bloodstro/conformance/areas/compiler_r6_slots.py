"""Compiler round 6: function slots whose arguments drive expressions (`a.upper()`, `a.len()`, ternary/conditional markup)
rendered through `slots.render(name, args)`, diffed against Astro 7.5.3. Pure slot bodies compile to module-level Blood
functions so each call evaluates its own arguments; bodies that reference outer frontmatter locals keep the escaped
marker-substitution path and are checked here for parity too."""
from lib import *
import _cmp

EXPR_A = """---
const a = await Astro.slots.render("default", ["hello", "abcd"]);
const b = await Astro.slots.render("default", ["<b>&", "xy"]);
---
<div class="box"><div set:html={a}></div><div set:html={b}></div></div>
"""
EXPR_B = """---
let a = slots.render("default", ["hello", "abcd"])
let b = slots.render("default", ["<b>&", "xy"])
---
<div class="box"><div set:html={a}></div><div set:html={b}></div></div>
"""
TERN_A = """---
const a = await Astro.slots.render("default", ["1"]);
const b = await Astro.slots.render("default", ["2"]);
---
<div><div set:html={a}></div><div set:html={b}></div></div>
"""
TERN_B = """---
let a = slots.render("default", ["1"])
let b = slots.render("default", ["2"])
---
<div><div set:html={a}></div><div set:html={b}></div></div>
"""
COND_A = """---
const a = await Astro.slots.render("default", ["ab"]);
const b = await Astro.slots.render("default", ["hello"]);
---
<div><div set:html={a}></div><div set:html={b}></div></div>
"""
COND_B = """---
let a = slots.render("default", ["ab"])
let b = slots.render("default", ["hello"])
---
<div><div set:html={a}></div><div set:html={b}></div></div>
"""
CAP_A = """---
const a = await Astro.slots.render("default", ["one"]);
const b = await Astro.slots.render("default", ["<i>two</i>"]);
---
<div><div set:html={a}></div><div set:html={b}></div></div>
"""
CAP_B = """---
let a = slots.render("default", ["one"])
let b = slots.render("default", ["<i>two</i>"])
---
<div><div set:html={a}></div><div set:html={b}></div></div>
"""

SA = {
    "components/ExprBox.astro": EXPR_A,
    "components/TernBox.astro": TERN_A,
    "components/CondBox.astro": COND_A,
    "components/CapBox.astro": CAP_A,
}
SB = {
    "src/components/ExprBox.bstro": EXPR_B,
    "src/components/TernBox.bstro": TERN_B,
    "src/components/CondBox.bstro": COND_B,
    "src/components/CapBox.bstro": CAP_B,
}

IA = ("import ExprBox from '../components/ExprBox.astro';\nimport TernBox from '../components/TernBox.astro';\n"
      "import CondBox from '../components/CondBox.astro';\nimport CapBox from '../components/CapBox.astro';")
IB = ("import ExprBox from \"../components/ExprBox.bstro\"\nimport TernBox from \"../components/TernBox.bstro\"\n"
      "import CondBox from \"../components/CondBox.bstro\"\nimport CapBox from \"../components/CapBox.bstro\"")

ITEMS = [
    dict(id="slot_expr_methods", front_astro=IA, front_blood=IB,
         astro="<ExprBox>{(a, b) => <p>{a.toUpperCase()}-{b.length}</p>}</ExprBox>",
         blood="<ExprBox>{(a, b) => <p>{a.upper()}-{b.len()}</p>}</ExprBox>",
         cite="docs.astro.build/en/reference/api-reference#astroslots: slot function arguments used in expressions (JS toUpperCase()/length vs Blood upper()/len())"),
    dict(id="slot_expr_ternary", front_astro=IA, front_blood=IB,
         astro="<TernBox>{(n) => n == '1' ? <b>one</b> : <i>many</i>}</TernBox>",
         blood="<TernBox>{(n) => n == \"1\" ? <b>one</b> : <i>many</i>}</TernBox>"),
    dict(id="slot_expr_cond_len", front_astro=IA, front_blood=IB,
         astro="<CondBox>{(s) => <div><b>{s.length}</b>{s.length > 2 && <em>long</em>}</div>}</CondBox>",
         blood="<CondBox>{(s) => <div><b>{s.len()}</b>{s.len() > 2 && <em>long</em>}</div>}</CondBox>"),
    # outerTag is a frontmatter local of the caller page (slot closures capture the caller's scope, not CapBox's).
    dict(id="slot_outer_local_fallback", front_astro=IA + "\nconst outerTag = 'note';", front_blood=IB + "\nlet outerTag = \"note\"",
         astro="<CapBox>{(x) => <div><span>{x}</span><small>{outerTag}</small></div>}</CapBox>",
         blood="<CapBox>{(x) => <div><span>{x}</span><small>{outerTag}</small></div>}</CapBox>"),
]


def suites():
    return _cmp.pin_ports(twin_suites("compiler_r6_slots", "cr6slots", SA, SB, ITEMS,
                                     suspect="cli/src/codegen.blood gen_slot_body, rt/src/render.blood Slots.render_fn, gen.blood slot_render"))
