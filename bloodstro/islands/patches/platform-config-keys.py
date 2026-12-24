#!/usr/bin/env python3
"""Applies the platform config keys (src_dir, public_dir, out_dir, cache_dir, server_entry) to cli sources.
usage: platform-config-keys.py <cli/src dir> [file ...]   (default: every file below). Idempotent; prints what changed.
The helpers (load_cfg, cache_path, asset_dir, out_root, public_root, phys) live in cli/src/project.blood."""
import re, sys, os

SRC = sys.argv[1]
ONLY = set(sys.argv[2:])

def sub(text, pat, rep, name, expect=None, regex=False):
    n = len(re.findall(pat, text)) if regex else text.count(pat)
    if n == 0:
        return text, 0
    if expect is not None and n != expect:
        print("  WARNING %s: %d matches, expected %d" % (name, n, expect))
    return (re.sub(pat, rep, text) if regex else text.replace(pat, rep)), n

EDITS = {
    "gen.blood": [
        ('std.path.join(root, ".bloodstro/assets/_bs")', 'asset_dir(root)'),
        ('std.path.join(root, ".bloodstro/gen")', 'cache_path(root, "gen")'),
        ('let src_dir = std.path.join(root, "src")', 'let src_dir = phys(root, "src")'),
        ('std.path.join(std.path.join(root, "src"), rel)', 'phys(root, "src/$rel")'),
        ('std.path.join(root, file)', 'phys(root, file)'),
        ('std.path.join(root, target)', 'phys(root, target)'),
        ('std.path.join(root, u.file)', 'phys(root, u.file)'),
        ('std.path.join(root, pg.file)', 'phys(root, pg.file)'),
        ('std.path.join(root, rel)', 'phys(root, rel)'),
        ('    if output == "server" { cfg.server = true } else if output == "static" { cfg.server = false }\n',
         '    if output == "server" { cfg.server = true } else if output == "static" { cfg.server = false }\n'
         '    for pr in cfg.problems { errors.push(CompileError { file: "bloodstro.config.blood", line: 0, col: 0, message: pr.clone() }) }\n'),
    ],
    "main.blood": [
        ('let dist = std.path.join(root, "dist")', 'let dist = out_root(root)'),
        ('copy_tree(std.path.join(root, "public"), out_dir)', 'copy_tree(public_root(root), out_dir)'),
        ('std.path.join(root, ".bloodstro/assets")', 'cache_path(root, "assets")'),
        ('std.sys.Fs.copy_file(binary, std.path.join(dist, "server"))', 'std.sys.Fs.copy_file(binary, std.path.join(dist, res.cfg.server_entry))'),
        ('let server = std.path.join(dist, "server")', 'let server = std.path.join(dist, load_cfg(root).server_entry)'),
        ('std.path.join(root, ".bloodstro/bin/site")', 'cache_path(root, "bin/site")'),
        ('let dir = std.path.join(root, ".bloodstro")', 'let dir = cache_root(root)'),
        ('"no dist/ yet: run `bloodstro build` first"', '"no ${load_cfg(root).out_dir}/ yet: run `bloodstro build` first"'),
        ('"  output: ${if res.cfg.server { "dist/client + dist/server" } else { "dist/" }}"',
         '"  output: ${if res.cfg.server { "${res.cfg.out_dir}/client + ${res.cfg.out_dir}/${res.cfg.server_entry}" } else { "${res.cfg.out_dir}/" }}"'),
    ],
    "build.blood": [
        ('std.path.join(root, ".bloodstro/gen")', 'cache_path(root, "gen")'),
        ('std.path.join(root, ".bloodstro/bin")', 'cache_path(root, "bin")'),
        ('std.path.join(root, ".bloodstro/check-store")', 'cache_path(root, "check-store")'),
    ],
    "islands.blood": [
        ('std.path.join(std.path.join(root, "src/islands"), f)', 'std.path.join(phys(root, "src/islands"), f)'),
        ('std.path.join(root, "src/islands")', 'phys(root, "src/islands")'),
        ('std.path.join(root, ".bloodstro/assets/_bs")', 'asset_dir(root)'),
        ('std.path.join(root, ".bloodstro/isl")', 'cache_path(root, "isl")'),
    ],
    "dev.blood": [
        ('for dir in ["src", "public", "islands"] {\n        let files = list_files(std.path.join(root, dir)) catch { _ => [] }\n        for f in files {\n            let full = std.path.join(std.path.join(root, dir), f)',
         'for dir in ["src", "public", "islands"] {\n        let files = list_files(phys(root, dir)) catch { _ => [] }\n        for f in files {\n            let full = std.path.join(phys(root, dir), f)'),
        ('for dir in ["src", "public"] {\n        let files = list_files(std.path.join(root, dir)) catch { _ => [] }\n        for f in files {\n            let bytes = std.sys.Fs.read(std.path.join(std.path.join(root, dir), f)) catch { _ => continue }',
         'for dir in ["src", "public"] {\n        let files = list_files(phys(root, dir)) catch { _ => [] }\n        for f in files {\n            let bytes = std.sys.Fs.read(std.path.join(phys(root, dir), f)) catch { _ => continue }'),
        ('copy_tree(std.path.join(root, "public"), std.path.join(root, ".bloodstro/assets"))', 'copy_tree(public_root(root), cache_path(root, "assets"))'),
        ('std.path.join(root, ".bloodstro/bin/site-$id")', 'cache_path(root, "bin/site-$id")'),
        ('std.path.join(root, ".bloodstro/gen-$id.pid")', 'cache_path(root, "gen-$id.pid")'),
        ('std.path.join(root, ".bloodstro/gen-$id.stop")', 'cache_path(root, "gen-$id.stop")'),
        ('std.path.join(root, ".bloodstro/assets")', 'cache_path(root, "assets")'),
        ('fn log_path(root: str) -> str {', 'fn log_path(root: str) -> str needs { std.sys.Fs } {'),
        ('fn error_page_path(root: str) -> str {', 'fn error_page_path(root: str) -> str needs { std.sys.Fs } {'),
        ('std.path.join(root, ".bloodstro/dev-server.log")', 'cache_path(root, "dev-server.log")'),
        ('std.path.join(root, ".bloodstro/dev-error.html")', 'cache_path(root, "dev-error.html")'),
    ],
}

total = 0
for fname, edits in EDITS.items():
    if ONLY and fname not in ONLY:
        continue
    path = os.path.join(SRC, fname)
    text = open(path).read()
    changed = 0
    for old, new in edits:
        text, n = sub(text, old, new, fname)
        changed += n
    open(path, "w").write(text)
    total += changed
    left = [l for l in text.split("\n") if ".bloodstro/" in l and "config-path" not in l and not l.strip().startswith("//")]
    print("%-14s %2d replacements; %d lines still name .bloodstro/ directly" % (fname, changed, len(left)))
    for l in left:
        print("    " + l.strip()[:140])
