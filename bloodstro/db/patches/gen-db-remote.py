#!/usr/bin/env python3
"""Runtime choice of the database provider (round 5 db item 8, pages on a remote database). Usage, from the repo root, after
gen-uses-db.py and gen-db-scope.py:
    python3 bloodstro/db/patches/gen-db-remote.py bloodstro/cli/src/gen.blood
For a site that uses `bloodstro.db`, the generated main no longer fixes SQLite: when the process starts it reads
BLOODSTRO_DB_REMOTE_URL (alias DATABASE_URL) and provides
  * `sql.sqlite.Open(bloodstro.db.db_file(), readers: 4)`   unset, `file:` or `sqlite:` (the local file, as before),
  * `sql.pg.Pooled(pool)` over `sql.pg.Pool.open_url(url)`    `postgres://` / `postgresql://`,
  * `bloodstro.db.hrana.Open(base, BLOODSTRO_DB_APP_TOKEN)`    `libsql://`, `http(s)://`, `wss://` (http.ClientFetch under it),
around the prerender and the server blocks (bodies are copied into each branch: Blood blocks keep their caller's services,
so a wrapper function cannot provide `sql.Db` for a closure). The site package gains deps `sql.pg` and
`bloodstro.db.hrana` (framework copy `_fw/db/hrana`), the workspace its members and the pg/tls grants; `run` needs
`std.sys.Dns, std.sys.TlsRoots`. Sites without `bloodstro.db` are unchanged. Idempotent."""
import sys

p = sys.argv[1]
s = open(p).read()
if "remote_chain(" in s:
    print("already applied"); sys.exit(0)
if "extend_db(" not in s:
    sys.exit("apply gen-uses-db.py and gen-db-scope.py first")


def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit("pattern found %d times: %r" % (s.count(old), old[:90]))
    s = s.replace(old, new)


FN = r'''
const DB_PROVIDE_PREFIX: str = "provide { sql.sqlite.Open(bloodstro.db.db_file(), readers: 4), "

const DB_CHAIN: str = r#"let dbk = bloodstro.db.remote_kind()
let dburl = bloodstro.db.remote_url()
if dbk == "pg" {
    let pool = sql.pg.Pool.open_url(dburl.clone())?
    defer pool.close()
    provide { sql.pg.Pooled(pool), @REST@ } {
@BODY@
    }
} else if dbk == "hrana" {
    let hcfg = http.ClientFetchConfig { allow_http: bloodstro.db.hrana_allow_http(dburl.clone()), allow_private_ips: bloodstro.db.hrana_allow_private(dburl.clone()) }
    provide { http.DnsLookup, http.ClientFetch(hcfg), bloodstro.db.hrana.Open(bloodstro.db.hrana_base(dburl.clone()), bloodstro.db.app_token()), @REST@ } {
@BODY@
    }
} else {
    provide { sql.sqlite.Open(bloodstro.db.db_file(), readers: 4), @REST@ } {
@BODY@
    }
}"#

/// The database provider is chosen when the process starts: every `provide { sql.sqlite.Open(..), <rest> } { body }` of the
/// generated main becomes a branch per provider (sqlite, PostgreSQL, libSQL over HTTP) with the same body.
pub fn remote_chain(text: str) -> str {
    let lines = text.split("\n")
    let out = std.bytes.Bytes.with_capacity(text.len() * 2)
    let i: u64 = 0
    while i < lines.len() {
        let l = lines[i].clone()
        let tl = l.trim()
        if tl.starts_with(DB_PROVIDE_PREFIX) && tl.ends_with("} {") {
            let ind = sub(l, 0, l.len() - tl.len())
            let rest = sub(tl, DB_PROVIDE_PREFIX.len(), tl.len() - 4)
            let body: Vec<str> = []
            let j = i + 1
            while j < lines.len() && lines[j] != "$ind}" { body.push(lines[j].clone()); j += 1 }
            let chain = DB_CHAIN.replace("@REST@", rest).replace("@BODY@", std.text.join(body, "\n"))
            out.push_str(chain)
            out.push_str("\n")
            i = j + 1
            continue
        }
        out.push_str(l)
        out.push_str("\n")
        i += 1
    }
    let r = out.to_str() ?? text
    if text.ends_with("\n") { r } else { sub(r, 0, r.len() - 1) }
}

'''
rep("/// A site that uses bloodstro.db: generated code holds `sql.Db`", FN.lstrip("\n") + "/// A site that uses bloodstro.db: generated code holds `sql.Db`")

# extend_db: the needs of run, then the provider chain once the three provide lines exist
rep('''    // sessions with driver "sql": loaded before the gate''',
    '''    t = t.replace("std.sys.Process, std.os.Libc } fails {", "std.sys.Process, std.os.Libc, std.sys.Dns, std.sys.TlsRoots } fails {")
    t = remote_chain(t)
    // sessions with driver "sql": loaded before the gate''')
# the build failure message of a missing database names both providers
rep("database error (is .bloodstro/content.db there? run bloodstro build or bloodstro db push)",
    "database error (is .bloodstro/content.db there, or is BLOODSTRO_DB_REMOTE_URL reachable? run bloodstro build or bloodstro db push)")

# packaging
rep('''    let db_member: str = if uses_db { "\\"_fw/db\\", " } else { "" }''',
    '''    let db_member: str = if uses_db { "\\"_fw/db\\", \\"_fw/db/hrana\\", " } else { "" }''')
rep('''    if uses_db { out_line(mut ws, "        Grant { via: [\\"sql.sqlite\\", \\"bsqlite\\"], caps: [.Clock, .Fs, .Stdio] }") }''',
    '''    if uses_db {
        out_line(mut ws, "        Grant { via: [\\"sql.sqlite\\", \\"bsqlite\\"], caps: [.Clock, .Fs, .Stdio] }")
        out_line(mut ws, "        Grant { via: [\\"sql.pg\\", \\"pg\\"], caps: [.Clock, .Fs, .Net, .Random] }")
    }''')
rep('''        out_line(mut pk, "        Dep { name: \\"sql.sqlite\\", source: .Blood, caps: [.Clock, .Fs, .Stdio] }")''',
    '''        out_line(mut pk, "        Dep { name: \\"sql.sqlite\\", source: .Blood, caps: [.Clock, .Fs, .Stdio] }")
        out_line(mut pk, "        Dep { name: \\"sql.pg\\", source: .Blood, caps: [.Clock, .Fs, .Net, .Random] }")
        out_line(mut pk, "        Dep { name: \\"bloodstro.db.hrana\\", source: .Path { path: \\"../_fw/db/hrana\\" }, caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio] }")''')
rep('''    if db { names.push("db") }''', '''    if db { names.push("db"); names.push("db/hrana") }''')
open(p, "w").write(s)
print("applied")
