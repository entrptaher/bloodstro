#!/usr/bin/env python3
"""perf-agent: cold start. The worker loop spawned a `readlink` process (and a second `-ef` test) before every worker start;
it always ends up running /proc/<supervisor>/exe anyway, so run that directly: one process less on the path to the first 200.
usage: python3 perf-04-supervisor.py <rt/src dir>   (idempotent)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "supervisor.blood"
s = p.read_text()
old = 'P=$$PPID; exe=$$(readlink /proc/$$PPID/exe 2>/dev/null); n=$$1; shift; i=0; while [ $$i -lt $$n ]; do ( while kill -0 $$P 2>/dev/null; do e=\\"$$exe\\"; [ \\"$$e\\" -ef /proc/$$P/exe ] || e=/proc/$$P/exe; \\"$$e\\" \\"$$@\\" </dev/null; sleep 0.2; done ) </dev/null & i=$$((i+1)); done'
new = 'P=$$PPID; n=$$1; shift; i=0; while [ $$i -lt $$n ]; do ( while kill -0 $$P 2>/dev/null; do /proc/$$P/exe \\"$$@\\" </dev/null; sleep 0.2; done ) </dev/null & i=$$((i+1)); done'
if new in s: print("already applied"); sys.exit(0)
assert old in s, "pattern not found"
p.write_text(s.replace(old, new)); print("applied")
