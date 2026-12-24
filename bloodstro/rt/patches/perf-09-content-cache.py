#!/usr/bin/env python3
"""perf-09: per-process content store cache (rt/src/fastpath_cache.blood). Idempotent string edits.
usage: perf-09-content-cache.py <cli/src dir>
 store.blood: generated `collection` asks the Fs layer for `bs-hot://content-store`, uses the cached decoded entries, fills
              the cache on a miss (file read as before when there is no layer/cache).
 gen.blood:   main provides `bloodstro.rt.fastpath.ContentFs(content_box(opts))` beside the Env snapshot."""
import sys, os
d = sys.argv[1]
def edit(name, pairs):
    p = os.path.join(d, name); s = open(p).read(); n = 0
    for old, new, marker in pairs:
        if marker in s: continue
        assert old in s, f'{name}: anchor not found: {old[:60]}'
        s = s.replace(old, new, 1); n += 1
    open(p, 'w').write(s); print(f'{name}: {n} edit(s)')

old_store = '''    b.push_str("    let text = read_store()?\\n")
    b.push_str("    let .Some(entries) = bloodstro.rt.fastpath.store_decode(text) else { fail bloodstro.content.ContentError { path: $ds, message: \\"content store is damaged (rebuild the site)\\" } }\\n")
'''
new_store = '''    b.push_str("    // per-process cache (rt/src/fastpath_cache.blood): the Fs layer answers this path with the cache handle\\n")
    b.push_str("    let hot: Option<str> = try { .Some(std.sys.Fs.read_text(bloodstro.rt.fastpath.HOT_STORE_PATH)?) } catch { _ => .None }\\n")
    b.push_str("    let hit: Option<Vec<bloodstro.rt.fastpath.StoredEntry>> = if hot is .Some(h) { bloodstro.rt.fastpath.cache_get(h, key) } else { .None }\\n")
    b.push_str("    let entries: Vec<bloodstro.rt.fastpath.StoredEntry> = []\\n")
    b.push_str("    if hit is .Some(c) { entries = c } else {\\n")
    b.push_str("        let text = read_store()?\\n")
    b.push_str("        let .Some(all) = bloodstro.rt.fastpath.store_decode(text) else { fail bloodstro.content.ContentError { path: $ds, message: \\"content store is damaged (rebuild the site)\\" } }\\n")
    b.push_str("        if hot is .Some(h) { bloodstro.rt.fastpath.cache_put(h, all.clone()) }\\n")
    b.push_str("        entries = all\\n")
    b.push_str("    }\\n")
'''
edit('store.blood', [(old_store, new_store, 'fastpath.cache_get')])

old_gen = 'out_line(mut m, "      provide { std.sys.Env = std.sys.Env.Snapshot } {")'
new_gen = 'out_line(mut m, "      provide { std.sys.Env = std.sys.Env.Snapshot, bloodstro.rt.fastpath.ContentFs(bloodstro.rt.fastpath.content_box(opts)) } {")'
edit('gen.blood', [(old_gen, new_gen, 'fastpath.ContentFs(')])
