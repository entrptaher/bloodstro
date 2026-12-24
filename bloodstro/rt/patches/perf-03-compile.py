#!/usr/bin/env python3
"""perf-agent: `bloodstro build --compile [--outfile PATH]` writes ONE executable (site binary + embedded client directory;
cli/src/compile.blood, rt/src/embed.blood). Default `<outDir>/app`. Needs perf-02-embed.py in rt for the server side.
usage: python3 perf-03-compile.py <cli/src dir>   (idempotent)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "main.blood"
s = p.read_text()
if "compile_dist(" in s: print("already applied"); sys.exit(0)
def rep(old, new):
    global s
    assert s.count(old) == 1, ("pattern not found or ambiguous", old[:60])
    s = s.replace(old, new)
rep("fn cmd_build(root: str, output: str, force: bool, out_arg: str) -> u8",
    "fn cmd_build(root: str, output: str, force: bool, out_arg: str, compile_to: str) -> u8")
rep('"build" => cmd_build(root, output, has_flag(args, "--force"), opt_value(args, "--outDir"))?,',
    '"build" => cmd_build(root, output, has_flag(args, "--force"), opt_value(args, "--outDir"), if has_flag(args, "--compile") { if opt_value(args, "--outfile").is_empty() { "app" } else { opt_value(args, "--outfile") } } else { "" })?,')
rep("""    // files written by the toolchain are mode 0600; web servers running as another user need to read them
""", """    if !compile_to.is_empty() {
        let target = if compile_to.starts_with("/") { compile_to.clone() } else if compile_to == "app" { std.path.join(dist.clone(), "app") } else { std.path.join(root, compile_to) }
        let cc = compile_dist(binary.clone(), out_dir.clone(), res.cfg.build_assets.clone(), target)?
        std.sys.Stdio.eprintln("compiled ${cc.out}: ${cc.bytes} bytes (${cc.files} files embedded, archive ${cc.archive_bytes} bytes)")
    }
    // files written by the toolchain are mode 0600; web servers running as another user need to read them
""")
p.write_text(s); print("applied")
