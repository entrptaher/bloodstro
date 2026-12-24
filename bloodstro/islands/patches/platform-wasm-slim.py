#!/usr/bin/env python3
"""Island modules through islands/tools/wasm-slim.sh (wasm-opt -Oz, then wasm-metadce drops the allocator exports
when the island never allocates: about 430 B brotli less per such island). Idempotent.
usage: platform-wasm-slim.py <cli/src dir>   (islands.blood: the per-island build script line)"""
import os, sys
path = os.path.join(sys.argv[1], "islands.blood")
s = open(path).read()
old = '''        script.push_str("  wasm-opt -Oz --all-features --strip-debug --strip-producers '$tmp' -o '$opt' >/dev/null 2>&1 || cp '$tmp' '$opt'\\n")'''
if old not in s:
    print("islands.blood already uses wasm-slim.sh"); sys.exit(0)
new = '''        script.push_str("  sh '${std.path.join(fw, "islands/tools/wasm-slim.sh")}' '$tmp' '$opt' >/dev/null 2>&1 || cp '$tmp' '$opt'\\n")'''
s = s.replace(old, new, 1)
# the size pipeline is part of the module's digest, so modules cached before it changed are rebuilt
dig = '''    let keep: Vec<str> = [lname.clone()]
'''
if "islands/tools/wasm-slim.sh\"))? } catch" in s:
    open(path, "w").write(s); print("islands.blood: wasm-slim.sh"); sys.exit(0)
assert dig in s, "digest anchor not found"
s = s.replace(dig, '''    let slim = try { std.sys.Fs.read(std.path.join(fw, "islands/tools/wasm-slim.sh"))? } catch { _ => [] }
    rt_digest.push_str(hash_hex_of(slim.view_of()))
''' + dig, 1)
open(path, "w").write(s)
print("islands.blood: wasm-slim.sh")
