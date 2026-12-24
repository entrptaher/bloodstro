#!/usr/bin/env python3
"""Packaging for sites that use the db package (round 5 db). Usage, from /home/ubuntu/dev:
    python3 bloodstro/db/patches/gen-uses-db.py bloodstro/cli/src/gen.blood
A site uses it when a page, component, endpoint or other Blood file mentions `bloodstro.db` (like `bloodstro.extras`):
the generated workspace then holds `_fw/db`, the site package depends on bloodstro.db, sql and sql.sqlite, and the
grants let bsqlite reach the clock, files and stdio. Idempotent: running it twice changes nothing."""
import sys
p = sys.argv[1]
s = open(p).read()
if "uses_db" in s:
    print("already applied"); sys.exit(0)

def rep(old, new, count=1):
    global s
    if s.count(old) != count:
        sys.exit("pattern not found %d times: %r (found %d)" % (count, old[:80], s.count(old)))
    s = s.replace(old, new)

rep("fn copy_framework(fw: str, gen_dir: str, extras: bool)", "fn copy_framework(fw: str, gen_dir: str, extras: bool, db: bool)")
rep('    if extras { names.push("extras") }\n', '    if extras { names.push("extras") }\n    if db { names.push("db") }\n')
rep("    let uses_builtins = false\n", "    let uses_builtins = false\n    // the db package (and sql, sql.sqlite) join the site build only when a file mentions it\n    let uses_db = false\n")
# .bstro files
rep("            if uses_builtin(text) { uses_builtins = true }\n", "            if uses_builtin(text) { uses_builtins = true }\n            if text.contains(\"bloodstro.db\") { uses_db = true }\n")
# mdx
rep("            if r.bstro.contains(\"bloodstro.extras\") { uses_extras = true }\n", "            if r.bstro.contains(\"bloodstro.extras\") { uses_extras = true }\n            if r.bstro.contains(\"bloodstro.db\") { uses_db = true }\n")
# user blood
rep("            if btext.contains(\"bloodstro.extras\") { uses_extras = true }\n", "            if btext.contains(\"bloodstro.extras\") { uses_extras = true }\n            if btext.contains(\"bloodstro.db\") { uses_db = true }\n")
# workspace
rep('    out_line(mut ws, "    members: [\\"_fw/rt\\", \\"_fw/islands\\", \\"_fw/content\\", $ex_member\\"site\\"]")\n',
    '    let db_member: str = if uses_db { "\\"_fw/db\\", " } else { "" }\n    out_line(mut ws, "    members: [\\"_fw/rt\\", \\"_fw/islands\\", \\"_fw/content\\", $ex_member$db_member\\"site\\"]")\n')
rep('    out_line(mut ws, "        Grant { via: [\\"http\\", \\"tls.io\\"], caps: [.Fs, .Net] }")\n',
    '    out_line(mut ws, "        Grant { via: [\\"http\\", \\"tls.io\\"], caps: [.Fs, .Net] }")\n    if uses_db { out_line(mut ws, "        Grant { via: [\\"sql.sqlite\\", \\"bsqlite\\"], caps: [.Clock, .Fs, .Stdio] }") }\n')
# deps
rep('    out_line(mut pk, "        Dep { name: \\"http\\", source: .Blood, caps: $CAPS }")\n',
    '    if uses_db {\n        out_line(mut pk, "        Dep { name: \\"bloodstro.db\\", source: .Path { path: \\"../_fw/db\\" }, caps: [.Clock, .Fs, .Stdio, .Env] }")\n        out_line(mut pk, "        Dep { name: \\"sql\\", source: .Blood, caps: [.Clock] }")\n        out_line(mut pk, "        Dep { name: \\"sql.sqlite\\", source: .Blood, caps: [.Clock, .Fs, .Stdio] }")\n    }\n    out_line(mut pk, "        Dep { name: \\"http\\", source: .Blood, caps: $CAPS }")\n')
rep("    copy_framework(fw, gen_dir, uses_extras)?\n", "    copy_framework(fw, gen_dir, uses_extras, uses_db)?\n")
open(p, "w").write(s)
print("applied")
