"""Compiler: expression forms in templates (ternary `a ? b : c`). Each snippet is diffed against real Astro 7.5.3 output."""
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


def suites():
    return _cmp.pin_ports(twin_suites("compiler_expr", "cexpr", {}, {}, ITEMS, suspect="cli/src/parse.blood rewrite_ternary, codegen.blood gen_markup_code"))
