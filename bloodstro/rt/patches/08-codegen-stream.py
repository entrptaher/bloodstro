#!/usr/bin/env python3
"""rt 08 (streamed pages): every generated render function may stream its head, so NEEDS gains bloodstro.rt.Stream
(rt/src/stream.blood) and the `</head>` hook becomes `head_here_streamed`, which may send the head early. Idempotent. Usage: 08-codegen-stream.py cli/src/codegen.blood"""
import sys
p = sys.argv[1]
s = open(p).read()
old = 'pub const NEEDS: str = "needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random }"'
new = 'pub const NEEDS: str = "needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream }"'
call_old = 'emit_line(mut g, "bloodstro.rt.head_here(mut ctx, mut ${g.cur})", n.pos)'
call_new = 'emit_line(mut g, "bloodstro.rt.head_here_streamed(mut ctx, mut ${g.cur})", n.pos)'
if new in s and call_new in s:
    print("08-codegen: already applied"); sys.exit(0)
if new not in s:
    assert old in s, "NEEDS line not found"
    s = s.replace(old, new)
if call_new not in s:
    assert call_old in s, "head_here call not found"
    s = s.replace(call_old, call_new)
open(p, "w").write(s)
print("08-codegen: applied")
