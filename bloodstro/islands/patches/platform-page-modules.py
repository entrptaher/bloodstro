#!/usr/bin/env python3
"""Per-page island modules (SCOREBOARD #7/#8): a page with two or more islands loads ONE wasm module that exports them
all (`bs_mount<k>`/`bs_event<k>`, islands/src/entry.blood `entry_exports_many`), so the client runtime ships once per
page and the page makes one wasm request. Islands used alone on some page keep their own module; islands that only
appear together with others are not built on their own. Idempotent.
usage: platform-page-modules.py <cli/src dir>
islands.blood: build_islands records each island's job and name/type; new build_page_modules(root, fw, sets, singles)
               rewrites the job script with the needed single modules plus one job per set and returns the set URLs.
gen.blood    : island_manifest() calls build_page_modules with the island sets of the pages and emits m.add_set lines
               (islands/src/manifest.blood add_set; loader_tag picks the set when a page's islands match it exactly)."""
import os, sys

src = sys.argv[1]


def edit(fname, pairs):
    p = os.path.join(src, fname)
    s = open(p).read()
    n = 0
    for old, new, done_marker in pairs:
        if done_marker in s:
            continue
        assert old in s, "%s: anchor not found: %r" % (fname, old[:80])
        s = s.replace(old, new, 1)
        n += 1
    open(p, "w").write(s)
    print("%-13s %d edits" % (fname, n))


ISL_JOB_OLD = '''        script.push_str("cp '$exports' entry/exports.blood\\nif blood")'''
ISL_JOB_NEW = '''        let job_start = script.len()
        script.push_str("cp '$exports' entry/exports.blood\\nif blood")'''
ISL_JOB2_OLD = '''        jobs.push((name.clone(), log.clone()))
    }
    let done = std.path.join(ws_dir, "build.done")'''
ISL_JOB2_NEW = '''        jobs.push((name.clone(), log.clone()))
        // the job of this island alone, for build_page_modules (which drops islands no page uses alone)
        let jtext = try { script.to_str()? } catch { _ => "" }
        write_if_changed(std.path.join(ws_dir, "job.$name.sh"), sub(jtext, job_start, jtext.len()))?
        write_if_changed(std.path.join(ws_dir, "job.$name.log"), log.clone())?
    }
    // name, type and source file of every island, in workspace order (read by build_page_modules)
    let reg = std.bytes.Bytes.new()
    for k in 0..isl.len() { reg.push_str("${isl[k].0}\\t${isl[k].2}\\ti$k.blood\\n") }
    write_if_changed(std.path.join(ws_dir, "islands.txt"), reg.to_str() ?? "")?
    write_if_changed(std.path.join(ws_dir, "digest.txt"), "$tool\\n${rt_digest.to_str() ?? ""}")?
    let done = std.path.join(ws_dir, "build.done")'''

PAGE_FN = '''
/// One wasm module per distinct island set of the pages (`sets`, each with two or more names): returns (names in export
/// order, url). The pending job script is rewritten to build the modules of `singles` (islands some page uses alone)
/// plus one module per set, so an island that only appears together with others is not built on its own.
pub fn build_page_modules(root: str, fw: str, sets: Vec<Vec<str>>, singles: Vec<str>) -> Vec<(Vec<str>, str)> needs { std.sys.Fs, std.sys.Process, std.sys.Env } fails { std.sys.IoError } {
    let out: Vec<(Vec<str>, str)> = []
    let ws_dir = cache_path(root, "isl")
    let reg_text = try { std.sys.Fs.read_text(std.path.join(ws_dir, "islands.txt"))? } catch { _ => "" }
    if reg_text.is_empty() { return out }
    let base_digest = try { std.sys.Fs.read_text(std.path.join(ws_dir, "digest.txt"))? } catch { _ => "" }
    let reg: Vec<(str, str, str)> = []
    for l in reg_text.split("\\n") {
        let f = l.split("\\t")
        if f.len() == 3 { reg.push((f[0].clone(), f[1].clone(), f[2].clone())) }
    }
    let assets = asset_dir(root)
    let seg = std.path.file_name(assets) ?? "_bs"
    let shared = std.path.join(store_dir(), "islands-cache")
    std.sys.Fs.make_dir_all(shared.clone())?
    let script = std.bytes.Bytes.new()
    let jobs = std.bytes.Bytes.new()
    // single modules some page still needs, as build_islands planned them (absent when already built or cached)
    for n in singles {
        let jf = std.path.join(ws_dir, "job.$n.sh")
        if std.sys.Fs.exists(jf.clone())? {
            script.push_str(try { std.sys.Fs.read_text(jf)? } catch { _ => "" })
            let lf = try { std.sys.Fs.read_text(std.path.join(ws_dir, "job.$n.log"))? } catch { _ => "" }
            jobs.push_str("$n\\t$lf\\n")
        }
    }
    for j in 0..sets.len() {
        let names = sets[j].clone()
        let tys: Vec<str> = []
        let dg = std.bytes.Bytes.new()
        dg.push_str(base_digest.clone())
        let ok = true
        for n in names {
            let hit = false
            for r in reg {
                if r.0 == n {
                    tys.push(r.1.clone())
                    dg.push_str(r.1.clone())
                    dg.push_str(try { std.sys.Fs.read_text(std.path.join(ws_dir, "isl/${r.2}"))? } catch { _ => "" })
                    hit = true
                }
            }
            if !hit { ok = false }
        }
        if !ok { continue }
        let dig = hash_hex_of(dg.view_of())
        let fname = "islands.${sub(dig, 0, 10)}.wasm"
        out.push((names.clone(), "/$seg/$fname"))
        let dst = std.path.join(assets, fname.clone())
        if std.sys.Fs.exists(dst.clone())? { continue }
        let sh_file = std.path.join(shared.clone(), "$dig.wasm")
        if std.sys.Fs.exists(sh_file.clone())? {
            std.sys.Fs.write(dst, std.sys.Fs.read(sh_file)?)?
            continue
        }
        let exports = std.path.join(ws_dir, "entry/exports.set$j.txt")
        write_if_changed(exports.clone(), entry_exports_many_text("isl_entry", tys))?
        let tmp = std.path.join(assets, "islands$j.tmp.wasm")
        let opt = std.path.join(assets, "islands$j.opt.wasm")
        let log = std.path.join(ws_dir, "set$j.log")
        let bargs = blood_args_in(ws_dir.clone(), "isl", ["build", "entry", "--target", "wasm32-unknown-unknown", "--emit", "cdylib", "--opt", "z", "-o", tmp.clone()])?
        script.push_str("cp '$exports' entry/exports.blood\\nif blood")
        for x in bargs { script.push_str(" '$x'") }
        script.push_str(" > '$log' 2>&1; then\\n")
        script.push_str("  sh '${std.path.join(fw, "islands/tools/wasm-slim.sh")}' '$tmp' '$opt' >/dev/null 2>&1 || cp '$tmp' '$opt'\\n")
        script.push_str("  cp '$opt' '$sh_file.tmp' && mv -f '$sh_file.tmp' '$sh_file'; mv -f '$opt' '$dst'; rm -f '$tmp' '$log'\\nelse rc=1; fi\\n")
        let label = std.text.join(names, "+")
        jobs.push_str("$label\\t$log\\n")
    }
    let sh = std.path.join(ws_dir, "build.sh")
    let job_file = std.path.join(ws_dir, "build.jobs")
    let jt = jobs.to_str() ?? ""
    if jt.is_empty() {
        if std.sys.Fs.exists(job_file.clone())? { std.sys.Fs.remove(job_file)? }
    } else {
        std.sys.Fs.write(sh, std.bytes.of_str("rc=0\\n${script.to_str() ?? ""}exit $$rc\\n"))?
        std.sys.Fs.write(job_file, std.bytes.of_str(jt))?
    }
    out
}

/// Text of the entry package's `exports.blood` for one module with several islands (same as `bloodstro.islands.entry_exports_many`).
pub fn entry_exports_many_text(entry_ns: str, tys: Vec<str>) -> str {
    let b = std.bytes.Bytes.new()
    b.push_str("namespace ${entry_ns}\\n")
    for k in 0..tys.len() {
        let ty = tys[k].clone()
        b.push_str("\\n@export(\\"bs_event${k}\\")\\npub fn event${k}(h: u64, token: u32, payload: [u8]) {\\n")
        b.push_str("    provide { bsclient.Sys } { bsclient.dispatch<${ty}>(h, token, payload) }\\n}\\n")
    }
    b.to_str() ?? ""
}
'''

ISL_FN_ANCHOR = '''/// Shell command that runs the pending island builds'''

# ABI 3: bs_event with an empty history is the mount, so modules export bs_event only (islands/src/entry.blood)
SINGLE_OLD = '''    b.push_str("@export(\\"bs_mount\\")\\npub fn mount(props: [u8], mode: u32) -> u64 {\\n")
    b.push_str("    provide { bsclient.Sys } { bsclient.mount<${ty}>(props, mode) }\\n}\\n\\n")
'''

ISL_STALE_OLD = '''        let dst = std.path.join(assets, fname.clone())
        if std.sys.Fs.exists(dst.clone())? { continue }'''
ISL_STALE_NEW = '''        let dst = std.path.join(assets, fname.clone())
        // a job file of an earlier run must not be picked up by build_page_modules when nothing needs building
        let old_job = std.path.join(ws_dir, "job.$name.sh")
        if std.sys.Fs.exists(old_job.clone())? { std.sys.Fs.remove(old_job)? }
        if std.sys.Fs.exists(dst.clone())? { continue }'''

edit("islands.blood", [
    (ISL_STALE_OLD, ISL_STALE_NEW, "a job file of an earlier run"),
    (ISL_JOB_OLD, ISL_JOB_NEW, "let job_start = script.len()"),
    (ISL_JOB2_OLD, ISL_JOB2_NEW, 'name, type and source file of every island'),
    (ISL_FN_ANCHOR, PAGE_FN.lstrip("\n") + "\n" + ISL_FN_ANCHOR, "pub fn build_page_modules("),
])
p = os.path.join(src, "islands.blood")
t = open(p).read()
if SINGLE_OLD in t:
    open(p, "w").write(t.replace(SINGLE_OLD, "", 1))
    print("islands.blood: entry_exports_text without bs_mount")

GEN_OLD = '''    for cu in custom_urls { out_line(mut r, "    m.add(${blood_str("client:${cu.0}")}, ${blood_str("$abase${cu.1}")})") }
    out_line(mut r, "    m")'''
GEN_NEW = '''    for cu in custom_urls { out_line(mut r, "    m.add(${blood_str("client:${cu.0}")}, ${blood_str("$abase${cu.1}")})") }
    // per-page modules: the island sets of the pages (two or more islands) each become one wasm module
    let page_sets: Vec<Vec<str>> = []
    let page_singles: Vec<str> = []
    let hj: u64 = 0
    while hj + 1 < heads.len() {
        let pset: Vec<str> = []
        for n in heads[hj + 1].split(",") { if !n.is_empty() && !n.starts_with("client:") && !pset.contains(n) { pset.push(n.clone()) } }
        pset.sort()
        if pset.len() == 1 { if !page_singles.contains(pset[0]) { page_singles.push(pset[0].clone()) } }
        if pset.len() >= 2 && !page_sets.contains(pset) { page_sets.push(pset.clone()) }
        hj += 2
    }
    if page_sets.len() > 0 {
        for st in build_page_modules(root, fw, page_sets, page_singles)? {
            let lst = std.bytes.Bytes.new()
            for k in 0..st.0.len() { if k > 0 { lst.push_str(", ") }; lst.push_str(blood_str(st.0[k])) }
            out_line(mut r, "    m.add_set([${lst.to_str() ?? ""}], ${blood_str("$abase${st.1}")})")
        }
    }
    out_line(mut r, "    m")'''

edit("gen.blood", [(GEN_OLD, GEN_NEW, "build_page_modules(root, fw, page_sets")])
