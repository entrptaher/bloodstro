#!/usr/bin/env python3
"""content-agent: wire bloodstro.loaders (HTTP loaders, downloaded fonts, remote images) and AVIF into generated sites.
Idempotent. Applies to cli/src/gen.blood and cli/src/builtins.blood."""
import sys, re
g = sys.argv[1] if len(sys.argv) > 1 else "cli/src/gen.blood"
s = open(g).read()
if "uses_loaders" in s:
    print("gen.blood already patched"); sys.exit(0)

def rep(old, new, count=1):
    global s
    assert s.count(old) >= 1, "missing: " + old[:80]
    if count == 1: assert s.count(old) == 1, "ambiguous: %d x %s" % (s.count(old), old[:80])
    s = s.replace(old, new)

# 1. flags
rep("    let uses_db = false\n", "    let uses_db = false\n    // `bloodstro.loaders` (HTTP loaders, downloaded fonts, remote images): the loaders package and the network effects join the build\n    let uses_loaders = false\n")
rep('            if text.contains("bloodstro.db") { uses_db = true }\n', '            if text.contains("bloodstro.db") { uses_db = true }\n            if text.contains("bloodstro.loaders") { uses_loaders = true }\n')
rep('            if r.bstro.contains("bloodstro.db") { uses_db = true }\n', '            if r.bstro.contains("bloodstro.db") { uses_db = true }\n            if r.bstro.contains("bloodstro.loaders") { uses_loaders = true }\n')
rep('            if btext.contains("bloodstro.db") { uses_db = true }\n', '            if btext.contains("bloodstro.db") { uses_db = true }\n            if btext.contains("bloodstro.loaders") { uses_loaders = true }\n')
# image config with domains: the endpoint fetches remote images
rep('    if cfg_has_image { uses_extras = true }\n', '    if cfg_has_image { uses_extras = true; uses_loaders = true }\n')
rep('image_endpoint_source(if cfg_has_image { "$cfg_ns.image()" } else { "bloodstro.extras.imgsvc.ImageConfig {}" })', 'image_endpoint_source(if cfg_has_image { "$cfg_ns.image()" } else { "bloodstro.extras.imgsvc.ImageConfig {}" }, cfg_has_image)')
# 2. copy
rep("fn copy_framework(fw: str, gen_dir: str, extras: bool, db: bool, redis: bool)", "fn copy_framework(fw: str, gen_dir: str, extras: bool, db: bool, redis: bool, loaders: bool)")
rep('    if redis { names.push("db/rsession") }\n', '    if redis { names.push("db/rsession") }\n    if loaders { names.push("loaders") }\n')
rep("copy_framework(fw, gen_dir, uses_extras, uses_db, uses_redis)?", "copy_framework(fw, gen_dir, uses_extras, uses_db, uses_redis, uses_loaders)?")
# 3. workspace + package
rep('    let redis_member: str = if uses_redis { "\\"_fw/db/rsession\\", " } else { "" }\n', '    let redis_member: str = if uses_redis { "\\"_fw/db/rsession\\", " } else { "" }\n    let loaders_member: str = if uses_loaders { "\\"_fw/loaders\\", " } else { "" }\n')
rep('$ex_member$db_member$redis_member\\"site', '$ex_member$db_member$redis_member$loaders_member\\"site')
rep('    if uses_redis {\n        out_line(mut pk, "        Dep { name: \\"bloodstro.db.rsession\\"', '    if uses_loaders { out_line(mut pk, "        Dep { name: \\"bloodstro.loaders\\", source: .Path { path: \\"../_fw/loaders\\" }, caps: $CAPS }") }\n    if uses_redis {\n        out_line(mut pk, "        Dep { name: \\"bloodstro.db.rsession\\"')
# the loaders package needs extras
rep("    if uses_builtins {\n        uses_extras = true\n", "    if uses_loaders { uses_extras = true }\n    if uses_builtins {\n        uses_extras = true\n")
# 4. rows
rep("    // pages may propagate `bloodstro.extras.img.Error`", "    if uses_loaders {\n        let nx: Vec<(str, str)> = []\n        for g in gen_files {\n            if g.0.starts_with(\"site/\") && !g.0.starts_with(\"site/u/\") { nx.push((g.0.clone(), extend_net(g.1, uses_redis))) } else { nx.push((g.0.clone(), g.1.clone())) }\n        }\n        gen_files = nx\n    }\n    // pages may propagate `bloodstro.extras.img.Error`")
rep("/// Adds `bloodstro.extras.img.Error` to the fails rows", '''/// A site that mentions `bloodstro.loaders`: generated rows also hold what the HTTP client over TLS uses (Net, Dns, Poll,
/// TlsRoots; with redis they are there already) and Process (curl-free, but `avifenc`). The generated main provides them
/// all through `std.sys.Host`.
pub fn extend_net(text: str, redis: bool) -> str {
    let add: str = if redis { "std.sys.Process" } else { "${REDIS_NEEDS}, std.sys.Process" }
    let t = text.clone()
    for base in [NEEDS.clone(), build_pages_needs()] {
        for f in [base.clone(), needs_plus(base, "sql.Db")] {
            let f2: str = if redis { needs_plus(f, REDIS_NEEDS) } else { f.clone() }
            t = t.replace(f2, needs_plus(f2, add))
        }
    }
    if !t.contains("std.sys.Dns, std.sys.TlsRoots } fails {") {
        t = t.replace("std.sys.Process, std.os.Libc } fails {", "std.sys.Process, std.os.Libc, std.sys.Dns, std.sys.TlsRoots } fails {")
    }
    t
}

/// Adds `bloodstro.extras.img.Error` to the fails rows''')
# 5. endpoint
rep("pub fn image_endpoint_source(cfg_code: str) -> str {", "pub fn image_endpoint_source(cfg_code: str, remote: bool) -> str {")
rep('    s.push_str("pub fn answer(st: bloodstro.rt.State, req: http.Request) -> http.Response needs { std.sys.Fs } {\\n")', '    let row: str = if remote { "std.sys.Fs, std.sys.Net, std.sys.Dns, std.sys.Poll, std.sys.TlsRoots, std.sys.Clock, std.sys.Random" } else { "std.sys.Fs" }\n    s.push_str("pub fn answer(st: bloodstro.rt.State, req: http.Request) -> http.Response needs { $row } {\\n")')
rep('    s.push_str("    let r = bloodstro.extras.imgsvc.respond(bloodstro.rt.raw_query(req), cfg)\\n")', '    if remote {\n        s.push_str("    let r = bloodstro.loaders.net.respond(bloodstro.rt.raw_query(req), cfg)\\n")\n    } else {\n        s.push_str("    let r = bloodstro.extras.imgsvc.respond(bloodstro.rt.raw_query(req), cfg)\\n")\n    }')
# 6. Process in the Sys bundle
rep("std.sys.SystemStdio, std.sys.Random.Live }", "std.sys.SystemStdio, std.sys.Random.Live, std.sys.SystemProcess }")
open(g, "w").write(s)
print("patched", g)
