#!/usr/bin/env python3
"""Demo CopyCode without Vec (SCOREBOARD #7): keeps the first block's node id and computes the others (block i: pre =
base + 3i, button + 1, code + 2) with bsclient.Node.of/raw (islands/client/ctx.blood). 3143 -> 1646 B brotli for the
module. Idempotent. usage: demo-copycode-novec.py bloodstro-demo/src/islands/CopyCode.island.blood"""
import sys
p = sys.argv[1]
s = open(p).read()
if "base: u32" in s:
    print("already without Vec"); sys.exit(0)
pairs = [
    ('''pub struct CopyCode {
    codes: Vec<bsclient.Node>
    btns: Vec<bsclient.Node>
}''', '''pub struct CopyCode {
    /// node id of the first block's `<pre>`; block i uses base + 3i (pre), + 1 (button), + 2 (code)
    base: u32
}'''),
    ('CopyCode { codes: [], btns: [] }', 'CopyCode { base: 0 }'),
    ('''                let pre = ctx.query(bsclient.root(), "pre", i)''', '''                let pre = ctx.query(bsclient.root(), "pre", i)
                if i == 0 { isl.base = pre.raw() }'''),
    ('''                isl.codes.push(ctx.query(pre, "code", 0))
                isl.btns.push(btn)
''', '''                let _code = ctx.query(pre, "code", 0)
'''),
    ('ctx.set_text(isl.btns[(token - RESET).to_u64()], "Copy")', 'ctx.set_text(bsclient.Node.of(isl.base + 3 * (token - RESET) + 1), "Copy")'),
    ('ctx.clipboard_node(isl.codes[i.to_u64()])', 'ctx.clipboard_node(bsclient.Node.of(isl.base + 3 * i + 2))'),
    ('ctx.set_text(isl.btns[i.to_u64()], "Copied")', 'ctx.set_text(bsclient.Node.of(isl.base + 3 * i + 1), "Copied")'),
]
for a, b in pairs:
    assert a in s, "anchor not found: %r" % a[:60]
    s = s.replace(a, b, 1)
open(p, "w").write(s)
print("CopyCode: no Vec")
