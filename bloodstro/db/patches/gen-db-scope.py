#!/usr/bin/env python3
"""Per-request database scope (round 5 db item 9). Usage, from /home/ubuntu/dev, after gen-uses-db.py:
    python3 bloodstro/db/patches/gen-db-scope.py bloodstro/cli/src/gen.blood
For a site that uses `bloodstro.db` (`uses_db`), the generated code (not the user's own Blood files) gets:
  * `sql.Db` in every generated `needs` row and `sql.Error` in every generated `fails` row, so page frontmatter calls
    `bloodstro.db.select(..).all<T>()?` and `bloodstro.db.transaction { .. }?` directly, with no `provide` of its own;
  * one SQLite pool per server process around the app (`sql.sqlite.Open(bloodstro.db.db_file(), readers: 4)`), opened
    before prerendering or serving and closed on exit: every request and every prerendered page share it;
  * an arm in every generated catch: a database failure in a page is a 500 ("database error while rendering <file>"),
    in a prerender it fails the build.
Endpoints and middleware are user Blood files: they declare `needs { sql.Db }` themselves and get it from the same pool.
Idempotent."""
import sys

p = sys.argv[1]
s = open(p).read()
if "extend_db(" in s:
    print("already applied"); sys.exit(0)
if "uses_db" not in s:
    sys.exit("apply gen-uses-db.py first")


def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit("pattern found %d times: %r" % (s.count(old), old[:90]))
    s = s.replace(old, new)


FN = r'''
const SQL_ERROR_ARMS: str = "sql.Error.Connection | sql.Error.Busy | sql.Error.Timeout | sql.Error.UniqueViolation | sql.Error.ForeignKeyViolation | sql.Error.Constraint | sql.Error.Syntax { .. } | sql.Error.NotFound | sql.Error.Decode | sql.Error.Transaction | sql.Error.MigrationMismatch { .. } | sql.Error.Usage | sql.Error.Internal"

/// A site that uses bloodstro.db: generated code holds `sql.Db` (one pool per process, provided in main) and may fail with
/// `sql.Error`, which generated catches answer (route: 500, prerender: build failure). User Blood files are left alone.
pub fn extend_db(text: str) -> str {
    let t = text.replace("std.sys.Random }", "std.sys.Random, sql.Db }")
    t = t.replace("std.json.Bad }", "sql.Error, std.json.Bad }")
    t = t.replace("    provide { SiteApp(st) } {", "    provide { sql.sqlite.Open(bloodstro.db.db_file(), readers: 4), SiteApp(st) } {")
    let out = std.bytes.Bytes.with_capacity(t.len() + 512)
    for l in t.split("\n") {
        let tl = l.trim()
        let ind = sub(l, 0, l.len() - tl.len())
        if tl.starts_with("std.json.Bad { .. } => st.server_error(ctx, \"bad JSON while rendering ") || tl.starts_with("std.json.Bad { .. } => return st.server_error(ctx, \"bad JSON while rendering ") {
            let ret: str = if tl.contains("=> return ") { "return " } else { "" }
            let at = index_from(tl, "while rendering ", 0) + 16
            let file = sub(tl, at, index_from(tl, "\"", at))
            out.push_str("${ind}$SQL_ERROR_ARMS => ${ret}st.server_error(ctx, \"database error while rendering $file\"),\n")
        } else if tl.starts_with("std.json.Bad { .. } => { std.sys.Stdio.eprintln(\"bad JSON\"); 1 },") {
            out.push_str("${ind}$SQL_ERROR_ARMS => { std.sys.Stdio.eprintln(\"database error (is .bloodstro/content.db there? run bloodstro build or bloodstro db push)\"); 1 },\n")
        }
        out.push_str(l)
        out.push_str("\n")
    }
    let r = out.to_str() ?? t
    if text.ends_with("\n") { r } else { sub(r, 0, r.len() - 1) }
}
'''
rep("/// Adds `bloodstro.extras.img.Error` to the fails rows of generated code", FN.lstrip("\n") + "\n/// Adds `bloodstro.extras.img.Error` to the fails rows of generated code")
rep("    // pages may propagate `bloodstro.extras.img.Error` (get_image)",
    "    if uses_db {\n        let dbx: Vec<(str, str)> = []\n        for g in gen_files {\n            if g.0.starts_with(\"site/\") && !g.0.starts_with(\"site/u/\") { dbx.push((g.0.clone(), extend_db(g.1))) } else { dbx.push((g.0.clone(), g.1.clone())) }\n        }\n        gen_files = dbx\n    }\n    // pages may propagate `bloodstro.extras.img.Error` (get_image)")
open(p, "w").write(s)
print("applied")
