#!/usr/bin/env python3
"""Loader files that keep only the ops the islands can emit (cli/src/islandops.blood write_loader_variants), one per page
island set. With the client router a visit keeps the first page's element class; later page loaders add their op
tables (islands/assets/bloodstro-islands.js `__bsW`) and each page names its loader in the manifest (`__loader`), which
the loader imports before an island runs.
Linked, not inlined, so the loader stays out of the HTML (SCOREBOARD #10).
Idempotent. usage: platform-inline-loader.py <cli/src dir>   (gen.blood: island_manifest())"""
import os, sys
path = os.path.join(sys.argv[1], "gen.blood")
s = open(path).read()
if "let lv_site = false" in s:
    print("gen.blood already writes loader variants"); sys.exit(0)
# (an older run of this patch without the before-hydration part is upgraded below)
anchor = '''    out_line(mut r, "    let m = bloodstro.islands.Manifest.new(${blood_str("$abase$loader_url")})")\n'''
assert anchor in s, "anchor not found"
# earlier versions of this patch inlined the loader: take those lines out
for start, marker in (("    // the loader (islands/assets/bloodstro-islands.min.js", "with_inline_loader"),
                      ("    // the loader goes inline (one request less per page)", "loader_parts_lines"),
                      ("    // per-page loader files: only the ops each page's islands can emit", "add_loader_variant"),
                      ("    // the site's loader: only the ops the site's islands can emit", "add_loader_variant"),
                      ("    // loader files with only the ops the islands can emit: one per page island set, or one", "add_loader_variant")):
    if start in s:
        a = s.index(start)
        b = s.index("\n", s.index(marker, a)) + 1
        if marker == "add_loader_variant":
            b = s.index("    }\n", b) + 6
        s = s[:a] + s[b:]
new = anchor + '''    // loader files with only the ops the islands can emit, one per page island set (with the client router a later
    // page's loader adds its ops to the first one's element: the page manifest's `__loader` is imported first)
    let lv_sets: Vec<Vec<str>> = []
    let lv_all: Vec<str> = []
    let lvi: u64 = 0
    while lvi + 1 < heads.len() {
        let lst: Vec<str> = []
        for n in heads[lvi + 1].split(",") {
            if n.is_empty() { continue }
            lst.push(n.clone())
            if !lv_all.contains(n) { lv_all.push(n.clone()) }
        }
        if !lst.is_empty() { lv_sets.push(lst) }
        lvi += 2
    }
    let lv_site = false
    for lv in write_loader_variants(root, fw, if lv_site { [lv_all] } else { lv_sets }, assets_dir)? {
        if !asset_names.contains(lv.1) { asset_names.push(lv.1.clone()) }
        let key = if lv_site { "*" } else { lv.0.clone() }
        out_line(mut r, "    m.add_loader_variant(${blood_str(key)}, ${blood_str("$abase/$aseg/${lv.1}")})")
    }
'''
s = s.replace(anchor, new, 1)
open(path, "w").write(s)
print("gen.blood: per-page loader files")
s = open(path).read()
# before-hydration scripts: only pages with islands, through the loader (instead of every page head)
BH_OLD = "    nav_head.push_str(injected_before(root))\n"
if BH_OLD in s:
    s = s.replace(BH_OLD, "", 1)
    s = s.replace(new, new + '''    let bh = before_hydration_asset(root, assets_dir)?
    if !bh.is_empty() {
        if !asset_names.contains(bh) { asset_names.push(bh.clone()) }
        out_line(mut r, "    m.with_before_hydration(${blood_str("$abase/$aseg/$bh")})")
    }
''', 1)
    open(path, "w").write(s)
    print("gen.blood: before-hydration through the loader")
