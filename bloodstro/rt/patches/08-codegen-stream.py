#!/usr/bin/env python3
"""rt 08 (streamed pages): every generated render function may stream its head, so NEEDS gains bloodstro.rt.Stream
(rt/src/stream.blood; head_here calls Stream). Idempotent. Usage: 08-codegen-stream.py cli/src/codegen.blood"""
import sys
p = sys.argv[1]
s = open(p).read()
old = 'pub const NEEDS: str = "needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random }"'
new = 'pub const NEEDS: str = "needs { std.sys.Clock, std.sys.Fs, std.sys.Env, std.sys.Stdio, std.sys.Random, bloodstro.rt.Stream }"'
if new in s:
    print("08-codegen: already applied"); sys.exit(0)
assert old in s, "NEEDS line not found"
open(p, "w").write(s.replace(old, new))
print("08-codegen: applied")
