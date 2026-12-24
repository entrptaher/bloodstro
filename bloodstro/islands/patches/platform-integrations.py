#!/usr/bin/env python3
"""Wires integrations (cli/src/integrations.blood) into the build.
usage: platform-integrations.py <cli/src dir> [file ...]   Idempotent: an edit whose result is already there is skipped.
gen.blood  : injected routes/middleware join `src` (list_src_files), injected scripts join every page head
main.blood : config:setup/config:done and routes:resolved in `prepare` (build, dev, check, sync), build:start, build:done
dev.blood  : server:setup, server:start, server:done; `integrations/` and watched files restart the build"""
import os, sys
SRC = sys.argv[1]
ONLY = set(sys.argv[2:])

# a file that already calls into integrations was patched (by this script or by hand): leave it alone
MARKERS = {"gen.blood": "list_src_files(root)", "main.blood": "integrations_setup(root, fw", "dev.blood": "integrations_server_hook("}


def edit(fname, pairs):
    if ONLY and fname not in ONLY:
        return
    path = os.path.join(SRC, fname)
    text = open(path).read()
    if MARKERS.get(fname, "\0") in text:
        print("%-12s already patched" % fname)
        return
    done = 0
    for old, new in pairs:
        if new in text:
            continue
        if old not in text:
            print("  %s: anchor not found: %r" % (fname, old[:70]))
            continue
        text = text.replace(old, new, 1)
        done += 1
    open(path, "w").write(text)
    print("%-12s %d edits" % (fname, done))

edit("gen.blood", [
    ("    let files = list_files(src_dir)?\n", "    let files = list_src_files(root)?\n"),
    ("    let nav_head = std.bytes.Bytes.new()\n", "    let nav_head = std.bytes.Bytes.new()\n    nav_head.push_str(injected_before(root))\n"),
    ("    let nav_text = nav_head.to_str() ?? \"\"\n", "    nav_head.push_str(injected_head(root))\n    let nav_text = nav_head.to_str() ?? \"\"\n"),
])
edit("main.blood", [
    ("    let isl = build_islands(root, fw)?\n    let t1 = std.sys.Clock.now()\n    let r = generate(root, fw, dev, isl, output)?\n",
     "    let ierr = integrations_setup(root, fw, dev)?\n"
     "    if !ierr.is_empty() { return GenResult { errors: integration_compile_errors(ierr), cfg: load_cfg(root), routes: 0, pages: [], assets: [], changed: false } }\n"
     "    let isl = build_islands(root, fw)?\n    let t1 = std.sys.Clock.now()\n    let r = generate(root, fw, dev, isl, output)?\n"
     "    if r.errors.is_empty() { for e in integration_compile_errors(integrations_routes_resolved(root, fw, route_patterns(r.pages.clone()), dev)) { r.errors.push(e.clone()) } }\n"),
    ("    let t_gen = ms_since(t0)\n    let t1 = std.sys.Clock.now()\n",
     "    let t_gen = ms_since(t0)\n"
     "    let bs_err = integrations_build_start(root, fw)\n"
     "    if !bs_err.is_empty() { for e in bs_err { std.sys.Stdio.eprintln(\"error: $e\") }; let _ = finish_islands(root)?; return 1 }\n"
     "    let t1 = std.sys.Clock.now()\n"),
    ("    run_cmd(\"chmod\", [\"-R\", \"u+rwX,go+rX\", dist.clone()], \"\", false)?\n    let total = ms_since(t0)\n",
     "    run_cmd(\"chmod\", [\"-R\", \"u+rwX,go+rX\", dist.clone()], \"\", false)?\n"
     "    let bd_err = integrations_build_done(root, fw, dist.clone(), page_patterns(res.pages.clone()))\n"
     "    if !bd_err.is_empty() { for e in bd_err { std.sys.Stdio.eprintln(\"error: $e\") }; return 1 }\n"
     "    let total = ms_since(t0)\n"),
])
edit("dev.blood", [
    ("    for dir in [\"src\", \"public\", \"islands\"] {", "    for dir in [\"src\", \"public\", \"islands\", \"integrations\"] {"),
    ("    let cfg = config_file(root)\n    if std.sys.Fs.exists(cfg) ?? false {\n        let st = std.sys.Fs.stat(cfg) catch { _ => return h.finish() }\n        h.update(std.bytes.of_str(\"cfg:${st.len}:${st.modified.ns}\"))\n    }\n",
     "    let cfg = config_file(root)\n    if std.sys.Fs.exists(cfg) ?? false {\n        let st = std.sys.Fs.stat(cfg) catch { _ => return h.finish() }\n        h.update(std.bytes.of_str(\"cfg:${st.len}:${st.modified.ns}\"))\n    }\n"
     "    for wf in injected_watch(root) {\n        let st = std.sys.Fs.stat(wf.clone()) catch { _ => continue }\n        h.update(std.bytes.of_str(\"watch:$wf:${st.len}:${st.modified.ns}\"))\n    }\n"),
    ("            let res = prepare(root, fw, true, output)?\n",
     "            let res = prepare(root, fw, true, output)?\n"
     "            if first && res.errors.is_empty() { for h in [\"server:setup\", \"server:start\"] { for e in integrations_server_hook(root, fw, h) { std.sys.Stdio.eprintln(\"error: $e\") } } }\n"),
    ("    if current is .Some(g) { retire(g)? }\n    0\n}\n",
     "    if current is .Some(g) { retire(g)? }\n    for e in integrations_server_hook(root, fw, \"server:done\") { std.sys.Stdio.eprintln(\"error: $e\") }\n    0\n}\n"),
])
