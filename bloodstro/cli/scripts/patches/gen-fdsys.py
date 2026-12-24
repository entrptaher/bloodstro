#!/usr/bin/env python3
"""ZERO-GAPS #19b: the generated main provides bloodstro.rt.FdSys (dup2, an extern service, so it is provided at the root)
and run() holds it: rt's StopTicker uses it to stop accepting before a dev swap drains the old worker. Idempotent."""
import sys
p = sys.argv[1] if len(sys.argv) > 1 else "bloodstro/cli/src/gen.blood"
s = open(p).read()
if "bloodstro.rt.FdSys" in s:
    print("already applied"); sys.exit(0)
a = 'out_line(mut m, "fn run() needs { std.tasks.Tasks, std.sys.Net,'
b = 'out_line(mut m, "    provide { std.sys.Host, std.os.Libc, std.tasks.Tasks = std.tasks.PoolTasks } {")'
assert s.count(a) == 1 and s.count(b) == 1, "gen.blood changed; update the patch"
s = s.replace(a, 'out_line(mut m, "fn run() needs { std.tasks.Tasks, bloodstro.rt.FdSys, std.sys.Net,')
s = s.replace(b, 'out_line(mut m, "    provide { std.sys.Host, std.os.Libc, bloodstro.rt.FdSys, std.tasks.Tasks = std.tasks.PoolTasks } {")')
open(p, "w").write(s)
print("applied")
