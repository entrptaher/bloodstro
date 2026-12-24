#!/usr/bin/env python3
"""Asset URL parts of `build.assets` and `build.assetsPrefix` (cfg.build_assets, cfg.assets_prefix in cli/src/project.blood).
usage: platform-zz-asset-urls.py <cli/src dir> [file ...]. Idempotent. Run after platform-config-keys.py.
Asset URLs are `<prefix or base>/<assets dir>/<file>`. The bundle and import helpers take `base` as everything up to the
assets directory (`/docs/_bs`, `https://cdn.test/x/_assets`), so their `/_bs/` literals go away."""
import os, sys
SRC = sys.argv[1]
ONLY = set(sys.argv[2:])   # optional file names; default all four
def edit(fname, pairs):
    if ONLY and fname not in ONLY:
        return
    path = os.path.join(SRC, fname)
    text = open(path).read()
    n = 0
    for old, new in pairs:
        c = text.count(old)
        if c == 0:
            continue
        text = text.replace(old, new)
        n += c
    open(path, "w").write(text)
    print("%-16s %2d replacements" % (fname, n))

edit("gen.blood", [
    # extras_asset: the directory name comes from assets_dir (<cache>/assets/<build.assets>)
    ('    "/_bs/$fname"\n}', '    "/${std.path.file_name(assets_dir) ?? "_bs"}/$fname"\n}'),
    ('custom_urls.push((cn.clone(), "/_bs/$fname"))', 'custom_urls.push((cn.clone(), "/$aseg/$fname"))'),
    ('<link rel=\\"stylesheet\\" href=\\"$base/_bs/$fname\\">', '<link rel=\\"stylesheet\\" href=\\"$abase/$aseg/$fname\\">'),
    ('let loader_url = "/_bs/bloodstro-islands.js"', 'let loader_url = "/$aseg/bloodstro-islands.js"'),
    ('<script type=\\"module\\" src=\\"$base$u\\"></script>', '<script type=\\"module\\" src=\\"$abase$u\\"></script>'),
    ('blood_str("$base$loader_url")', 'blood_str("$abase$loader_url")'),
    ('blood_str("$base${iu.1}")', 'blood_str("$abase${iu.1}")'),
    ('blood_str("$base${cu.1}")', 'blood_str("$abase${cu.1}")'),
    ('resolve_asset_imports(root, cfg.base, assets_dir,', 'resolve_asset_imports(root, abase_dir, assets_dir,'),
    ('bundle_add(root, base, assets_dir,', 'bundle_add(root, abase_dir, assets_dir,'),
    ('bundle_emit(bundle, page_entries, base)', 'bundle_emit(bundle, page_entries, abase_dir)'),
    # defined once cfg is final
    ('    for pr in cfg.problems { errors.push(CompileError { file: "bloodstro.config.blood", line: 0, col: 0, message: pr.clone() }) }\n',
     '    for pr in cfg.problems { errors.push(CompileError { file: "bloodstro.config.blood", line: 0, col: 0, message: pr.clone() }) }\n'
     '    let aseg = cfg.build_assets.clone()\n'
     '    let abase = if cfg.assets_prefix.is_empty() { cfg.base.clone() } else { cfg.assets_prefix.clone() }\n'
     '    let abase_dir = "$abase/$aseg"\n'),
])
edit("assetimport.blood", [('"$base/_bs/$name"\n}', '"$base/$name"\n}')])
edit("jsbundle.blood", [
    ('"exports.default=${js_string("$base/_bs/$name")};"', '"exports.default=${js_string("$base/$name")};"'),
    ('src=\\"$base/_bs/$sn\\"', 'src=\\"$base/$sn\\"'),
    ('href=\\"$base/_bs/$rt_name\\"', 'href=\\"$base/$rt_name\\"'),
    ('href=\\"$base/_bs/$c\\"', 'href=\\"$base/$c\\"'),
    ('src=\\"$base/_bs/$nm\\"', 'src=\\"$base/$nm\\"'),
    ('let e = bundle_emit(b, [[1]], "")', 'let e = bundle_emit(b, [[1]], "/_bs")'),
    ('bundle_emit(b, [[1], [2], [3]], "/base")', 'bundle_emit(b, [[1], [2], [3]], "/base/_bs")'),
])
edit("islands.blood", [
    ('out.push(("__loader", "/_bs/$lname"))', 'out.push(("__loader", "/${std.path.file_name(assets) ?? "_bs"}/$lname"))'),
    ('out.push((name.clone(), "/_bs/$fname"))', 'out.push((name.clone(), "/${std.path.file_name(assets) ?? "_bs"}/$fname"))'),
])
