#!/usr/bin/env python3
"""perf-agent: a `--compile` executable has no `<binary>.content.json` next to it: the generated content store reader
asks the embedded archive first (rt/src/embed.blood `embedded_extra`), and `astro:env` takes its frozen public values
from the archive too. Patches cli/src/store.blood (the generator of site/content_store.blood) and rt/src/server.blood.
usage: python3 perf-05-embedded-extras.py <bloodstro dir>   (idempotent)"""
import sys, pathlib
root = pathlib.Path(sys.argv[1])
st = root / "cli/src/store.blood"
s = st.read_text()
old = '''    b.push_str("    let exe: str = try { std.sys.Fs.resolve(\\"/proc/self/exe\\")? } catch { _ => \\"\\" }\\n")\n'''
new = '''    b.push_str("    if bloodstro.rt.embedded_extra(\\"content.json\\") is .Some(emb) { return emb }\\n")\n''' + old
if "embedded_extra" in s: print("store.blood already applied")
else:
    assert old in s, "store.blood pattern not found"
    st.write_text(s.replace(old, new)); print("store.blood applied")
sv = root / "rt/src/server.blood"
s = sv.read_text()
old = '''    let frozen: Option<str> = try { .Some(std.sys.Fs.read_text(env_file(opts.client))?) } catch { _ => .None }'''
new = '''    let frozen: Option<str> = if embedded_extra("env.json") is .Some(e) { .Some(e) } else { try { .Some(std.sys.Fs.read_text(env_file(opts.client))?) } catch { _ => .None } }'''
if new in s: print("server.blood already applied")
else:
    assert old in s, "server.blood pattern not found"
    sv.write_text(s.replace(old, new)); print("server.blood applied")
