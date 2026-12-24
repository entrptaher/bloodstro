#!/usr/bin/env python3
"""perf-agent: `bloodstro build --compile [--outfile PATH]` writes ONE executable: the deploy binary (rebuilt with --lto thin,
plus --pgo use=$BLOODSTRO_PGO when set) with the client directory, the content store and the frozen env embedded
(cli/src/compile.blood, rt/src/embed.blood). Default output `<outDir>/app`. Needs perf-02-embed.py (rt) and
perf-05-embedded-extras.py (store.blood) for the server side. usage: python3 perf-03-compile.py <cli/src dir>  (idempotent)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "main.blood"
s = p.read_text()
if "compile_dist(" in s: print("already applied"); sys.exit(0)
def rep(old, new):
    global s
    assert s.count(old) == 1, ("pattern not found or ambiguous", old[:70])
    s = s.replace(old, new)
rep("fn cmd_build(root: str, output: str, force: bool, out_arg: str, want_pc: bool) -> u8",
    "fn cmd_build(root: str, output: str, force: bool, out_arg: str, compile_to: str, want_pc: bool) -> u8")
rep('cmd_build(root, output, has_flag(args, "--force"), opt_value(args, "--outDir"),',
    'cmd_build(root, output, has_flag(args, "--force"), opt_value(args, "--outDir"),\n'
    '                    if has_flag(args, "--compile") { if opt_value(args, "--outfile").is_empty() { "app" } else { opt_value(args, "--outfile") } } else { "" },')
rep("""    // files written by the toolchain are mode 0600; web servers running as another user need to read them
    write_deploy_files(""", """    if !compile_to.is_empty() {
        let target = if compile_to.starts_with("/") { compile_to.clone() } else if compile_to == "app" { std.path.join(dist.clone(), "app") } else { std.path.join(root, compile_to) }
        let deploy = build_deploy_binary(root, std.sys.Env.var("BLOODSTRO_PGO") ?? "")?
        if deploy.is_empty() { return 1 }
        let cj = if res.cfg.server { std.path.join(dist.clone(), "${res.cfg.server_entry}.content.json") } else { "" }
        let cc = compile_dist(deploy, out_dir.clone(), res.cfg.build_assets.clone(), target, cj, std.path.join(dist.clone(), ".bs-env.json"))?
        std.sys.Stdio.eprintln("compiled ${cc.out}: ${cc.bytes} bytes (${cc.files} files embedded, archive ${cc.archive_bytes} bytes)")
    }
    // files written by the toolchain are mode 0600; web servers running as another user need to read them
    write_deploy_files(""")
p.write_text(s); print("applied")
