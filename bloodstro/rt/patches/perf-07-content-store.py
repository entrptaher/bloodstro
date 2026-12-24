#!/usr/bin/env python3
"""perf-agent: the build-time content store is written as netstrings (rt/src/fastpath_store.blood) instead of JSON, and the generated
`site.content_store.collection` decodes it with `bloodstro.rt.fastpath.store_decode`: no JSON unescaping of every rendered page per request.
Profile of the demo's SSR `/` (perf, one worker): collection() was 42.6% of the request, Json_for_Store 25.9 points of it.
File names are unchanged (`.bloodstro/content-store.json`, `dist/server.content.json`, the `content.json` archive extra), so build.blood,
main.blood and the --compile path need no change; the bytes are UTF-8 text starting with `BSCS1`.
Patches cli/src/store.blood (compiler-agent; fast-lane rule, RESUME.md). usage: python3 perf-07-content-store.py <bloodstro dir>  (idempotent)"""
import sys, pathlib
p = pathlib.Path(sys.argv[1]) / "cli/src/store.blood"
s = p.read_text()
if "store_push_entry" in s: print("already applied"); sys.exit(0)
def rep(old, new):
    global s
    assert s.count(old) == 1, ("pattern not found or ambiguous", old[:80])
    s = s.replace(old, new)
# writer: one StoredEntry per file instead of a JSON object
rep('''        if count > 0 { b.push_str(",\\n") }
        count += 1
        b.push_str("{\\"dir\\":${js_string(dir)},\\"id\\":${js_string(id)},\\"path\\":${js_string(path)},\\"json\\":${js_string(json)},\\"yaml\\":${js_string(sp.yaml)},")
        b.push_str("\\"html\\":${js_string(html)},\\"bstro\\":${js_string(bstro)},\\"headings\\":[")
        let hf = true
        for h in headings {
            if !hf { b.push_str(",") }
            hf = false
            json_heading(mut b, h)
        }
        b.push_str("],\\"raw\\":${js_string(sp.body)},\\"mtime\\":$mtime,\\"size\\":${src.len()},\\"date\\":${js_string(info.date)},")
        b.push_str("\\"words\\":$words,\\"minutes\\":$minutes,\\"excerpt\\":${js_string(excerpt)},\\"kind\\":${js_string(if is_mdx { "mdx" } else { "md" })}}")''',
'''        count += 1
        let hs: Vec<(u64, str, str)> = []
        for h in headings { hs.push((h.depth, h.slug.clone(), h.text.clone())) }
        bloodstro.rt.fastpath.store_push_entry(mut b, bloodstro.rt.fastpath.StoredEntry {
            dir: dir.clone(), id: id.clone(), path: path.clone(), json: json.clone(), yaml: sp.yaml.clone(), html: html.clone(), bstro: bstro.clone(),
            headings: hs, raw: sp.body.clone(), mtime, size: src.len(), date: info.date.clone(), words, minutes, excerpt: excerpt.clone(),
            kind: if is_mdx { "mdx" } else { "md" },
        })''')
rep('''    d.push_str("{\\"entries\\":[\\n")''', '''    d.push_str(bloodstro.rt.fastpath.STORE_MAGIC)''')
rep('''    d.push_str("\\n]}\\n")\n''', '')
# reader
rep('''    b.push_str("    let store: Store = try { std.json.decode<Store>(text)? } catch { _ => fail bloodstro.content.ContentError { path: $ds, message: \\"content store is not valid JSON\\" } }\\n")''',
    '''    b.push_str("    let .Some(entries) = bloodstro.rt.fastpath.store_decode(text) else { fail bloodstro.content.ContentError { path: $ds, message: \\"content store is damaged (rebuild the site)\\" } }\\n")''')
rep('''    b.push_str("    for e in store.entries {\\n")''', '''    b.push_str("    for e in entries {\\n")''')
rep('''headings: e.headings.clone(),\\n")''', '''headings: site.content_store.headings_of(e.headings),\\n")''')
rep('''    b.push_str("pub fn collection<T: std.Json>(dir: str)''', '''    b.push_str("fn headings_of(hs: Vec<(u64, str, str)>) -> Vec<bloodstro.content.Heading> {\\n    let out: Vec<bloodstro.content.Heading> = []\\n    for h in hs { out.push(bloodstro.content.Heading { depth: h.0, slug: h.1.clone(), text: h.2.clone() }) }\\n    out\\n}\\n\\n")
    b.push_str("pub fn collection<T: std.Json>(dir: str)''')
p.write_text(s); print("applied")
