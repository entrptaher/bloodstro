#!/usr/bin/env python3
"""All islands of a site in ONE wasm module (one `blood build`, one runtime copy). Idempotent.
usage: platform-one-wasm.py <cli/src dir>
islands.blood: build_islands writes `islands.<digest>.wasm`, the manifest gives `<url>#<k>` per island; the loader
(islands/assets/bloodstro-islands*.js) picks bs_mount<k>/bs_event<k>; entry_exports_many is in islands/src/entry.blood."""
import os, sys
path = os.path.join(sys.argv[1], "islands.blood")
text = open(path).read()
if "entry_exports_many" in text:
    print("islands.blood already builds one module"); sys.exit(0)
a = text.index("    let keep: Vec<str> = [lname.clone()]\n")
b = text.index('    let done = std.path.join(ws_dir, "build.done")\n')
new = '''    let keep: Vec<str> = [lname.clone()]
    // shared across projects: final wasm bytes by digest of (toolchain + client runtime + every island source)
    let shared = std.path.join(store_dir(), "islands-cache")
    std.sys.Fs.make_dir_all(shared.clone())?
    let tool = toolchain_id()
    // ONE module holds every island (exports `bs_mount<k>`/`bs_event<k>`; the manifest URL ends in `#<k>`), so a site
    // pays one `blood build` and one copy of the client runtime however many islands it has. The file name carries
    // the source digest, so the URLs are known before anything is compiled (the site compiles while this builds).
    let script = std.bytes.Bytes.new()
    let jobs: Vec<(str, str)> = []
    if isl.len() > 0 {
        let all = std.bytes.Bytes.new()
        all.push_str("$tool\\n${rt_digest.to_str() ?? ""}")
        let tys: Vec<str> = []
        for k in 0..isl.len() {
            let itext = try { std.sys.Fs.read_text(std.path.join(ws_dir, "isl/i$k.blood"))? } catch { std.Malformed { .. } => "", _ => ? }
            all.push_str("${isl[k].2}$itext\\n")
            tys.push(isl[k].2.clone())
        }
        let dig = hash_hex_of(all.view_of())
        let fname = "islands.${sub(dig, 0, 10)}.wasm"
        let asset_seg = std.path.file_name(assets) ?? "_bs"
        for k in 0..isl.len() { out.push((isl[k].0.clone(), "/$asset_seg/$fname#$k")) }
        keep.push(fname.clone())
        let dst = std.path.join(assets, fname.clone())
        let sh_file = std.path.join(shared.clone(), "$dig.wasm")
        if std.sys.Fs.exists(dst.clone())? {
        } else if std.sys.Fs.exists(sh_file.clone())? {
            std.sys.Fs.write(dst, std.sys.Fs.read(sh_file)?)?
        } else {
            let exports = std.path.join(ws_dir, "entry/exports.all.txt")
            write_if_changed(exports.clone(), entry_exports_many_text("isl_entry", tys))?
            let tmp = std.path.join(assets, "islands.tmp.wasm")
            let opt = std.path.join(assets, "islands.opt.wasm")
            let log = std.path.join(ws_dir, "islands.log")
            let bargs = blood_args_in(ws_dir.clone(), "isl", ["build", "entry", "--target", "wasm32-unknown-unknown", "--emit", "cdylib", "--opt", "z", "-o", tmp.clone()])?
            script.push_str("cp '$exports' entry/exports.blood\\nif blood")
            for x in bargs { script.push_str(" '$x'") }
            script.push_str(" > '$log' 2>&1; then\\n")
            script.push_str("  wasm-opt -Oz --all-features --strip-debug --strip-producers '$tmp' -o '$opt' >/dev/null 2>&1 || cp '$tmp' '$opt'\\n")
            script.push_str("  cp '$opt' '$sh_file.tmp' && mv -f '$sh_file.tmp' '$sh_file'; mv -f '$opt' '$dst'; rm -f '$tmp' '$log'\\nelse rc=1; fi\\n")
            jobs.push(("islands", log.clone()))
        }
    }
'''
text = text[:a] + new + text[b:]
helper = '''/// Text of the entry package's `exports.blood` for one module with every island (same as `bloodstro.islands.entry_exports_many`).
pub fn entry_exports_many_text(entry_ns: str, tys: Vec<str>) -> str {
    let b = std.bytes.Bytes.new()
    b.push_str("namespace ${entry_ns}\\n")
    for k in 0..tys.len() {
        let ty = tys[k].clone()
        b.push_str("\\n@export(\\"bs_mount${k}\\")\\npub fn mount${k}(props: [u8], mode: u32) -> u64 {\\n")
        b.push_str("    provide { bsclient.Sys } { bsclient.mount<${ty}>(props, mode) }\\n}\\n\\n")
        b.push_str("@export(\\"bs_event${k}\\")\\npub fn event${k}(h: u64, token: u32, payload: [u8]) {\\n")
        b.push_str("    provide { bsclient.Sys } { bsclient.dispatch<${ty}>(h, token, payload) }\\n}\\n")
    }
    b.to_str() ?? ""
}

'''
anchor = "fn island_files(root: str)"
text = text.replace(anchor, helper + anchor, 1)
open(path, "w").write(text)
print("islands.blood: one module")
