#!/usr/bin/env python3
"""Wires `bloodstro add` and the deploy files (cli/src/adapters.blood) into main.blood. Idempotent.
usage: platform-deploy.py <cli/src dir>"""
import os, sys
path = os.path.join(sys.argv[1], "main.blood")
text = open(path).read()
EDITS = [
    ('        let dir = dir_arg(args)\n', '        let dir = if cmd == "add" { add_dir_arg(args) } else { dir_arg(args) }\n'),
    ('                "info" => cmd_info(root)?,\n', '                "info" => cmd_info(root)?,\n                "add" => cmd_add(root, add_name_arg(args))?,\n'),
    ('  info [dir]      print the toolchain, system and project setup\n',
     '  info [dir]      print the toolchain, system and project setup\n  add <name> [dir]  static, standalone, docker, systemd (deploy files and output mode) or an integration (robots, or a module in integrations/)\n'),
    ('  new <dir>       create a starter project\n', '  new <dir>       create a starter project (--docker: standalone server, Dockerfile, systemd unit)\n'),
    ('    run_cmd("chmod", ["-R", "u+rwX,go+rX", dist.clone()], "", false)?\n',
     '    write_deploy_files(root, if res.cfg.server { std.path.join(dist.clone(), "client") } else { dist.clone() })?\n    run_cmd("chmod", ["-R", "u+rwX,go+rX", dist.clone()], "", false)?\n'),
]
n = 0
for old, new in EDITS:
    if new in text:
        continue
    if old not in text:
        print("anchor not found: %r" % old[:70]); continue
    text = text.replace(old, new, 1); n += 1
open(path, "w").write(text)
print("main.blood: %d edits" % n)
