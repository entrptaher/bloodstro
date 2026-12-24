#!/usr/bin/env python3
"""Router and page loader in one file (SCOREBOARD #8): with the client router (view transitions) a page with islands
links ONE script, `bs-page.<hash>.js` = the router (guarded) + that page's island loader variant, instead of the router
file plus the loader file. The router is wrapped in `if(!globalThis.__bsRouter){globalThis.__bsRouter=1; ...}`: a visit
to another page re-runs that page's file (router scripts are keyed by src), and the guard keeps the router from starting
twice. Pages without islands keep the plain (guarded) router file. Needs platform-inline-loader.py (loader variants).
Idempotent. usage: platform-router-merge.py <cli/src dir>   (gen.blood)"""
import os, sys

path = os.path.join(sys.argv[1], "gen.blood")
s = open(path).read()
if "router_merged" in s:
    print("gen.blood already merges router and page loader"); sys.exit(0)
assert "let lv_site = false" in s, "apply platform-inline-loader.py first"


def sub(old, new, what):
    global s
    assert s.count(old) == 1, what + ": anchor not found/unique"
    s = s.replace(old, new)


# 1. the router asset is guarded, and its tag/name are remembered
sub('''        let u = extras_asset(fw, "bs-router", assets_dir, mut asset_names)?
        nav_head.push_str("<meta name=\\"view-transition\\" content=\\"same-origin\\"><script type=\\"module\\" src=\\"$abase$u\\"></script>")''',
    '''        let u = router_asset(fw, assets_dir, mut asset_names)?
        router_tag = "<script type=\\"module\\" src=\\"$abase$u\\"></script>"
        nav_head.push_str("<meta name=\\"view-transition\\" content=\\"same-origin\\">$router_tag")''', "router asset")
sub('''    let nav_head = std.bytes.Bytes.new()
    if cfg.view_transitions {''', '''    let nav_head = std.bytes.Bytes.new()
    let router_tag = ""
    if cfg.view_transitions {''', "router_tag decl")

# 2. helper
sub('''fn hash_str(t: str) -> str {''', '''const ROUTER_GUARD_OPEN: str = "if(!globalThis.__bsRouter){globalThis.__bsRouter=1;"

/// The client router, guarded so that a second copy (another page's file) never starts it twice.
fn router_bytes(fw: str) -> Vec<u8> needs { std.sys.Fs } fails { std.sys.IoError } {
    let src = std.sys.Fs.read(std.path.join(fw, "extras/assets/dist/bs-router.min.js"))?
    let b = std.bytes.Bytes.new()
    b.push_str(ROUTER_GUARD_OPEN)
    b.push_bytes(src.view_of())
    b.push_str("\\n}\\n")
    b.view_of().to_vec()
}

fn router_asset(fw: str, assets_dir: str, mut names: Vec<str>) -> str needs { std.sys.Fs } fails { std.sys.IoError } {
    let bytes = router_bytes(fw)?
    let fname = "bs-router.${sub(hash_hex(bytes.view_of()), 0, 10)}.js"
    write_bytes_if_changed(std.path.join(assets_dir, fname.clone()), bytes)?
    if !names.contains(fname) { names.push(fname.clone()) }
    "/${std.path.file_name(assets_dir) ?? "_bs"}/$fname"
}

fn hash_str(t: str) -> str {''', "helper")

# 3. loader variants are written before the heads that link them; with the router each is merged with it
old_block_start = s.index("    // loader files with only the ops the islands can emit, one per page island set (with the client router a later")
old_block_end = s.index("    let bh = before_hydration_asset(root, assets_dir)?")
block = s[old_block_start:old_block_end]
s = s[:old_block_start] + '''    // loader files per page island set: see `lv_files` above
    for lv in lv_files {
        let murl = merged_url(merged, lv.0)
        if murl.is_empty() && !asset_names.contains(lv.1) { asset_names.push(lv.1.clone()) }
        out_line(mut r, "    m.add_loader_variant(${blood_str(lv.0)}, ${blood_str(if murl.is_empty() { "$abase/$aseg/${lv.1}" } else { "$abase$murl" })})")
    }
''' + s[old_block_end:]
pre = '''    // loader files with only the ops the islands can emit, one per page island set (with the client router a later
    // page's loader adds its ops to the first one's element: the page manifest's `__loader` is imported first)
    let lv_sets: Vec<Vec<str>> = []
    let lvi: u64 = 0
    while lvi + 1 < heads.len() {
        let lst: Vec<str> = []
        for n in heads[lvi + 1].split(",") {
            if n.is_empty() { continue }
            lst.push(n.clone())
        }
        if !lst.is_empty() { lv_sets.push(lst) }
        lvi += 2
    }
    let lv_files = write_loader_variants(root, fw, lv_sets, assets_dir)?
    // router_merged: with the client router each loader file is merged with the router (one request less per page)
    let merged: Vec<(str, str)> = []
    if !router_tag.is_empty() {
        let rb = router_bytes(fw)?
        for lv in lv_files {
            let lb = std.sys.Fs.read(std.path.join(assets_dir, lv.1.clone()))?
            // the merged file replaces the loader file, which would only ship unreferenced
            std.sys.Fs.remove(std.path.join(assets_dir, lv.1.clone()))?
            let cb = std.bytes.Bytes.new()
            cb.push_bytes(rb.view_of())
            cb.push_bytes(lb.view_of())
            let cname = "bs-page.${hash_hex(cb.view_of())}.js"
            write_bytes_if_changed(std.path.join(assets_dir, cname.clone()), cb.view_of().to_vec())?
            if !asset_names.contains(cname) { asset_names.push(cname.clone()) }
            merged.push((lv.0.clone(), "/${std.path.file_name(assets_dir) ?? "_bs"}/$cname"))
        }
    }
'''
sub("    // heads: one per page\n", pre + "    // heads: one per page\n", "heads anchor")

# 4. island pages drop the plain router tag (their loader file carries the router)
sub('''        let head_text = heads[hi]
        let marks = heads[hi + 1]
        hi += 2
''', '''        let head_text = heads[hi].clone()
        let marks = heads[hi + 1]
        hi += 2
        let mkey = island_set_key_of(marks)
        if !mkey.is_empty() && !merged_url(merged, mkey).is_empty() { head_text = head_text.replace(router_tag, "") }
''', "head emission")

# 5. helpers for the key
sub('''fn hash_str(t: str) -> str {''', '''/// The island set key of a page's marks ("A,B,client:x," -> "A,B"), as write_loader_variants computes it.
fn island_set_key_of(marks: str) -> str {
    let v: Vec<str> = []
    for n in marks.split(",") {
        if n.is_empty() || n.starts_with("client:") { continue }
        if !v.contains(n) { v.push(n.clone()) }
    }
    v.sort()
    std.text.join(v.clone(), ",")
}

fn merged_url(merged: Vec<(str, str)>, key: str) -> str {
    for m in merged { if m.0 == key { return m.1.clone() } }
    ""
}

fn hash_str(t: str) -> str {''', "key helpers")
open(path, "w").write(s)
print("gen.blood: router and page loader in one file")
