#!/usr/bin/env python3
"""Idempotent security patches for Bloodstro shared files (exact context from master HEAD 4aa5da4).

Usage:
  python3 security/patches/apply.py --check                    # verify contexts without writing
  python3 security/patches/apply.py --root /path/to/checkout   # apply patches (idempotent)
  python3 security/patches/apply.py --only spread-attr,dynamic-tag --root /path/to/checkout
  python3 security/patches/apply.py --diff-dir /path/to/diffs  # also write unified .diff files per patch

Patches (independently selectable with --only):
  spread-attr           GHSA-jrpj-wcv7-9fh9 / GHSA-f48w class: drop invalid dynamic attr names and set:html/set:text spread keys.
  dynamic-tag           GHSA-mh32-jxcr-mh9f / GHSA-f48w-9m4c class: sanitize dynamic <Tag> names like Astro sanitizeElementName.
  redirect-slash        GHSA-cq8c-xv66-36gw / GHSA-r557-wffq class: internal redirect Location never starts with double-slash or backslash-slash.
  multipart             Anchor form-data delimiters (stop boundary-prefix field smuggling), strict quoted boundary, 1024-field cap.
  form-field-cap        Cap urlencoded form pairs at 1024 (bounds O(n^2) dedup in action input handling).
  image-path-normalize  Dot-segment normalization of parse_url pathname before remotePatterns pathname matching (WHATWG URL parity).
  gen-compile-head      Compile gen.blood session/server-island codegen against HEAD's str random_hex and Ctx without random_error.
                        Only for testing HEAD before rt-agent's t3/bs-rt-kmodel-parity-security (commit 4d0d9e7) is merged; that branch
                        supersedes this patch. Skip it after merging 4d0d9e7.
"""
import argparse, difflib, os, sys

PATCHES = [{'edits': [('bloodstro/rt/src/render.blood',
             '/// ` name="value"` with the value escaped for a double-quoted attribute.\n'
             'pub fn attr<T: Display>(mut out: http.HtmlBuf, name: str, v: T) {\n'
             '    out.raw(" ")\n'
             '    out.raw(name)\n'
             '    out.raw("=\\"")\n'
             '    out.text(Display.display(v))\n'
             '    out.raw("\\"")\n'
             '}\n'
             '\n'
             '/// ` name="value"` for a `str` without copying.\n'
             'pub fn attr_str(mut out: http.HtmlBuf, name: str, v: str) {\n'
             '    out.raw(" ")\n'
             '    out.raw(name)\n'
             '    out.raw("=\\"")\n'
             '    out.text(v)\n'
             '    out.raw("\\"")\n'
             '}\n'
             '\n'
             '/// A boolean attribute: ` name` when true, nothing otherwise.\n'
             'pub fn attr_bool(mut out: http.HtmlBuf, name: str, v: bool) {\n'
             '    if v {\n'
             '        out.raw(" ")\n'
             '        out.raw(name)\n'
             '    }\n'
             '}\n'
             '\n',
             "/// Whether `name` is a safe HTML attribute name (Astro's `INVALID_ATTR_NAME_CHAR` set plus `<`, "
             'backtick and control chars).\n'
             'pub fn valid_attr_name(name: str) -> bool {\n'
             '    if name.is_empty() { return false }\n'
             '    for i in 0..name.len() {\n'
             '        let c = name.byte(i)\n'
             '        if c <= 32 || c == 127 || c == \'"\' || c == \'\\\'\' || c == \'`\' || c == \'>\' || c == \'<\' '
             "|| c == '/' || c == '=' { return false }\n"
             '    }\n'
             '    true\n'
             '}\n'
             '\n'
             '/// ` name="value"` with the value escaped for a double-quoted attribute.\n'
             'pub fn attr<T: Display>(mut out: http.HtmlBuf, name: str, v: T) {\n'
             '    if !valid_attr_name(name) { return }\n'
             '    out.raw(" ")\n'
             '    out.raw(name)\n'
             '    out.raw("=\\"")\n'
             '    out.text(Display.display(v))\n'
             '    out.raw("\\"")\n'
             '}\n'
             '\n'
             '/// ` name="value"` for a `str` without copying.\n'
             'pub fn attr_str(mut out: http.HtmlBuf, name: str, v: str) {\n'
             '    if !valid_attr_name(name) { return }\n'
             '    out.raw(" ")\n'
             '    out.raw(name)\n'
             '    out.raw("=\\"")\n'
             '    out.text(v)\n'
             '    out.raw("\\"")\n'
             '}\n'
             '\n'
             '/// A boolean attribute: ` name` when true, nothing otherwise.\n'
             'pub fn attr_bool(mut out: http.HtmlBuf, name: str, v: bool) {\n'
             '    if v && valid_attr_name(name) {\n'
             '        out.raw(" ")\n'
             '        out.raw(name)\n'
             '    }\n'
             '}\n'
             '\n',
             1),
            ('bloodstro/rt/src/render.blood',
             'pub fn attr_dyn<T: AttrValue>(mut out: http.HtmlBuf, name: str, v: T) {\n'
             '    AttrValue.write_attr(v, name, mut out)\n'
             '}',
             'pub fn attr_dyn<T: AttrValue>(mut out: http.HtmlBuf, name: str, v: T) {\n'
             '    if name == "set:html" || name == "set:text" || !valid_attr_name(name) { return }\n'
             '    AttrValue.write_attr(v, name, mut out)\n'
             '}\n'
             '\n'
             'test "attr names reject markup characters and attr_dyn ignores set:html" {\n'
             '    assert valid_attr_name("data-ok")\n'
             '    assert valid_attr_name("onload")\n'
             '    assert !valid_attr_name("")\n'
             '    assert !valid_attr_name("x\\" onmouseover=\\"alert(1)")\n'
             '    assert !valid_attr_name("x><script>alert(1)</script>")\n'
             '    assert !valid_attr_name("a/b")\n'
             '    assert !valid_attr_name("a=b")\n'
             '    assert !valid_attr_name("a b")\n'
             '    let b = http.HtmlBuf.new()\n'
             '    attr(mut b, "x><script>alert(1)</script>", "1")\n'
             '    attr_dyn(mut b, "onload", "alert(2)")\n'
             '    attr_dyn(mut b, "set:html", "<script>alert(1)</script>")\n'
             '    attr_dyn(mut b, "x\\" onclick=\\"alert(1)", "y")\n'
             '    assert b.finish().as_str() == " onload=\\"alert(2)\\""\n'
             '}',
             1)],
  'name': 'spread-attr',
  'summary': 'Reject invalid dynamic/spread attribute names and set:html/set:text spread keys (render.blood)'},
 {'edits': [('bloodstro/rt/src/render.blood',
             '/// Values that can be written as JSON (island props, `define:vars`).',
             'fn tag_name_char(c: u8) -> bool {\n'
             "    (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' "
             "|| c == '.' || c == ':' || c >= 128\n"
             '}\n'
             '\n'
             'fn tag_prefix_len(s: str) -> u64 {\n'
             '    if s.is_empty() { return 0 }\n'
             '    let c0 = s.byte(0)\n'
             "    if !((c0 >= 'a' && c0 <= 'z') || (c0 >= 'A' && c0 <= 'Z')) { return 0 }\n"
             '    let n = s.len()\n'
             '    let i: u64 = 1\n'
             '    while i < n {\n'
             '        if !tag_name_char(s.byte(i)) { return i }\n'
             '        i += 1\n'
             '    }\n'
             '    n\n'
             '}\n'
             '\n'
             "/// Astro's `sanitizeElementName`: `^[a-zA-Z][\\w\\-.:]*` full match on `tag`, else the leading valid "
             'name of `tag.trim()`;\n'
             '/// `div` fallback when neither matches, so a tag value can never inject attributes or markup.\n'
             'pub fn sanitize_tag(tag: str) -> str {\n'
             '    let n0 = tag_prefix_len(tag)\n'
             '    if n0 > 0 && n0 == tag.len() { return tag.clone() }\n'
             '    let t = tag.trim()\n'
             '    let n1 = tag_prefix_len(t)\n'
             '    if n1 > 0 { return t[0..n1].clone() }\n'
             '    "div"\n'
             '}\n'
             '\n'
             'test "dynamic tag names reject markup characters" {\n'
             '    assert sanitize_tag("div") == "div"\n'
             '    assert sanitize_tag("img src=x onerror=alert(1)") == "img"\n'
             '    assert sanitize_tag("img/src/onerror=alert(1)") == "img"\n'
             '    assert sanitize_tag(" div ") == "div"\n'
             '    assert sanitize_tag("><script>alert(1)</script>") == "div"\n'
             '}\n'
             '\n'
             '/// Values that can be written as JSON (island props, `define:vars`).',
             1),
            ('bloodstro/cli/src/codegen.blood',
             '    gen_transition_pre(mut g, n)?\n'
             '    if dynamic {\n'
             '        raw(mut g, "<", n.pos)\n'
             '        emit_line(mut g, "bloodstro.rt.emit(mut ${g.cur}, $tag)", n.pos)',
             '    let tg = if dynamic { fresh(mut g, "__tag") } else { "" }\n'
             '    gen_transition_pre(mut g, n)?\n'
             '    if dynamic {\n'
             '        emit_line(mut g, "let $tg = bloodstro.rt.sanitize_tag($tag)", n.pos)\n'
             '        raw(mut g, "<", n.pos)\n'
             '        emit_line(mut g, "bloodstro.rt.emit(mut ${g.cur}, $tg)", n.pos)',
             1),
            ('bloodstro/cli/src/codegen.blood',
             '    if dynamic {\n'
             '        raw(mut g, "</", n.pos)\n'
             '        emit_line(mut g, "bloodstro.rt.emit(mut ${g.cur}, $tag)", n.pos)',
             '    if dynamic {\n'
             '        raw(mut g, "</", n.pos)\n'
             '        emit_line(mut g, "bloodstro.rt.emit(mut ${g.cur}, $tg)", n.pos)',
             1),
            ('bloodstro/cli/src/codegen_tests.blood',
             '    assert b.contains("bloodstro.rt.emit(mut out, Tag)")',
             '    assert b.contains("bloodstro.rt.sanitize_tag(Tag)")\n'
             '    assert b.contains("bloodstro.rt.emit(mut out, __tag")',
             1)],
  'name': 'dynamic-tag',
  'summary': 'Sanitize dynamic <Tag> element names like Astro sanitizeElementName (render.blood, codegen.blood)'},
 {'edits': [('bloodstro/rt/src/router.blood',
             '/// A redirect response with a `Location` header and a tiny body.',
             '/// Collapse duplicate leading slashes/backslashes on an internal redirect target (`//evil.com` -> '
             '`/evil.com`),\n'
             "/// as Astro's `collapseDuplicateLeadingSlashes` does, so a filled param can never form a "
             'protocol-relative Location.\n'
             'pub fn same_origin_location(loc: str) -> str {\n'
             '    if !loc.starts_with("/") { return loc.clone() }\n'
             '    let i: u64 = 0\n'
             '    while i < loc.len() {\n'
             '        let c = loc.byte(i)\n'
             "        if c != '/' && c != '\\\\' { break }\n"
             '        i += 1\n'
             '    }\n'
             '    "/${loc[i..loc.len()].clone()}"\n'
             '}\n'
             '\n'
             'test "internal redirect locations collapse leading slashes" {\n'
             '    assert same_origin_location("//evil.com") == "/evil.com"\n'
             '    assert same_origin_location("///evil.com/x?a=1") == "/evil.com/x?a=1"\n'
             '    assert same_origin_location("/\\\\evil.com") == "/evil.com"\n'
             '    assert same_origin_location("/ok/path") == "/ok/path"\n'
             '}\n'
             '\n'
             '/// A redirect response with a `Location` header and a tiny body.',
             1),
            ('bloodstro/rt/src/router.blood',
             'let loc = if external { rule.to.clone() } else { encode_uri(fill_pattern(rule.to, params)) }',
             'let loc = if external { rule.to.clone() } else { same_origin_location(encode_uri(fill_pattern(rule.to, '
             'params))) }',
             1),
            ('bloodstro/rt/src/router.blood',
             '        let canon: str = if p.ends_with("/") { p[0..p.len() - 1].clone() } else { "$p/" }\n'
             '        let loc = if q.is_empty() { canon } else { "$canon?$q" }',
             '        let canon: str = if p.ends_with("/") { p[0..p.len() - 1].clone() } else { "$p/" }\n'
             '        let loc = same_origin_location(if q.is_empty() { canon } else { "$canon?$q" })',
             1),
            ('bloodstro/rt/src/server.blood',
             '                let canon: str = raw[0..raw.len() - 1].clone()\n'
             '                return .Some(redirect_response(308, if q.is_empty() { canon } else { "$canon?$q" }))',
             '                let canon: str = raw[0..raw.len() - 1].clone()\n'
             '                return .Some(redirect_response(308, same_origin_location(if q.is_empty() { canon } else '
             '{ "$canon?$q" })))',
             1),
            ('bloodstro/rt/src/server.blood',
             '                let canon = "$raw/"\n'
             '                return .Some(redirect_response(308, if q.is_empty() { canon } else { "$canon?$q" }))',
             '                let canon = "$raw/"\n'
             '                return .Some(redirect_response(308, same_origin_location(if q.is_empty() { canon } else '
             '{ "$canon?$q" })))',
             1)],
  'name': 'redirect-slash',
  'summary': 'Collapse leading slashes on internal redirect Locations (router.blood, server.blood)'},
 {'edits': [('bloodstro/rt/src/actions.blood',
             'fn multipart_fields(content_type_header: str, body: str) -> Vec<(str, str)> {\n'
             '    let out: Vec<(str, str)> = []\n'
             '    let found: Option<u64> = try { .Some(lower(content_type_header).find("boundary=")?) } catch { _ => '
             '.None }\n'
             '    let .Some(at) = found else { return out }\n'
             '    let tail: str = content_type_header[at + 9..content_type_header.len()].clone()\n'
             '    let b: str = tail.split(";")[0].trim().clone()\n'
             '    let boundary = if b.starts_with("\\"") && b.len() > 1 { b[1..b.len() - 1].clone() } else { b }\n'
             '    for part in body.split("--$boundary") {\n'
             '        let p = if part.starts_with("\\r\\n") { part[2..part.len()].clone() } else { part.clone() }\n'
             '        let sep: Option<u64> = try { .Some(p.find("\\r\\n\\r\\n")?) } catch { _ => .None }\n'
             '        let .Some(h_end) = sep else { continue }\n'
             '        let head: str = p[0..h_end].clone()\n'
             '        let value_full: str = p[h_end + 4..p.len()].clone()\n'
             '        let value: str = if value_full.ends_with("\\r\\n") { value_full[0..value_full.len() - 2].clone() '
             '} else { value_full }\n'
             '        let lh = lower(head)\n'
             '        if lh.contains("filename=") { continue }\n'
             '        let name_at: Option<u64> = try { .Some(lh.find("name=\\"")?) } catch { _ => .None }\n'
             '        let .Some(na) = name_at else { continue }\n'
             '        let rest: str = head[na + 6..head.len()].clone()\n'
             '        let q: Option<u64> = try { .Some(rest.find("\\"")?) } catch { _ => .None }\n'
             '        let .Some(qe) = q else { continue }\n'
             '        out.push((rest[0..qe].clone(), value))\n'
             '    }\n'
             '    out\n'
             '}',
             '/// `(found, value_end, content_start, closed)` for the next real `--boundary` delimiter line at or '
             'after `from`.\n'
             '/// A delimiter starts at offset 0 or right after CRLF and is followed by optional SP/HTAB then CRLF, or '
             'by `--` (closing).\n'
             '/// Byte sequences like `--boundaryX` inside field/file content therefore never split a part.\n'
             'fn mp_eq_at(body: str, h: u64, dash: str) -> bool {\n'
             '    for i in 0..dash.len() {\n'
             '        if body.byte(h + i) != dash.byte(i) { return false }\n'
             '    }\n'
             '    true\n'
             '}\n'
             '\n'
             'fn mp_find_delim(body: str, dash: str, from: u64) -> (bool, u64, u64, bool) {\n'
             '    let dlen = dash.len()\n'
             '    let n = body.len()\n'
             '    let h: u64 = from\n'
             '    while h < n {\n'
             "        if (h == 0 || (h >= 2 && body.byte(h - 2) == '\\r' && body.byte(h - 1) == '\\n')) && h + dlen <= "
             'n {\n'
             '            if mp_eq_at(body, h, dash) {\n'
             '                let a = h + dlen\n'
             "                if a + 2 <= n && body.byte(a) == '-' && body.byte(a + 1) == '-' {\n"
             '                    let vend = if h >= 2 { h - 2 } else { h }\n'
             '                    return (true, vend, a + 2, true)\n'
             '                }\n'
             '                let q: u64 = a\n'
             "                while q < n && (body.byte(q) == ' ' || body.byte(q) == '\\t') { q += 1 }\n"
             "                if q + 2 <= n && body.byte(q) == '\\r' && body.byte(q + 1) == '\\n' {\n"
             '                    let vend = if h >= 2 { h - 2 } else { h }\n'
             '                    return (true, vend, q + 2, false)\n'
             '                }\n'
             '            }\n'
             '        }\n'
             '        h += 1\n'
             '    }\n'
             '    (false, 0, 0, false)\n'
             '}\n'
             '\n'
             '/// Parses Content-Disposition params of one part head: `(is_file, found_name, field_name)`.\n'
             'fn mp_disposition(head: str) -> (bool, bool, str) {\n'
             '    for line in head.split("\\r\\n") {\n'
             '        let ll = lower(line)\n'
             '        if !ll.starts_with("content-disposition:") { continue }\n'
             '        let colon: u64 = line.find(":") ?? 19\n'
             '        let cd = line[colon + 1..line.len()].trim()\n'
             '        let is_file = false\n'
             '        let found_name = false\n'
             '        let name = ""\n'
             '        for param in cd.split(";") {\n'
             '            let t = param.trim()\n'
             '            let lt = lower(t)\n'
             '            if lt.starts_with("filename=") { is_file = true; continue }\n'
             '            if !lt.starts_with("name=") || t.len() <= 5 { continue }\n'
             '            if found_name { continue }\n'
             '            let v = t[5..t.len()]\n'
             '            if v.starts_with("\\u{22}") && v.ends_with("\\u{22}") && v.len() >= 2 {\n'
             '                name = v[1..v.len() - 1].clone()\n'
             '            } else {\n'
             '                name = v.clone()\n'
             '            }\n'
             '            found_name = true\n'
             '        }\n'
             '        return (is_file, found_name, name.clone())\n'
             '    }\n'
             '    (false, false, "")\n'
             '}\n'
             '\n'
             'fn multipart_fields(content_type_header: str, body: str) -> Vec<(str, str)> {\n'
             '    let out: Vec<(str, str)> = []\n'
             '    let found: Option<u64> = try { .Some(lower(content_type_header).find("boundary=")?) } catch { _ => '
             '.None }\n'
             '    let .Some(at) = found else { return out }\n'
             '    let tail: str = content_type_header[at + 9..content_type_header.len()].trim().clone()\n'
             '    let bval: str = if tail.starts_with("\\u{22}") {\n'
             '        let rest = tail[1..tail.len()].clone()\n'
             '        let close: u64 = rest.find("\\u{22}") ?? 0\n'
             '        rest[0..close].clone()\n'
             '    } else {\n'
             '        tail.split(";")[0].trim().clone()\n'
             '    }\n'
             '    if bval.is_empty() || bval.len() > 70 { return out }\n'
             '    for i in 0..bval.len() {\n'
             '        let c = bval.byte(i)\n'
             "        if c == '\\r' || c == '\\n' || c == 0 { return out }\n"
             '    }\n'
             '    let dash = "--$bval"\n'
             '    let first = mp_find_delim(body, dash, 0)\n'
             '    if !first.0 || first.3 { return out }\n'
             '    let cstart: u64 = first.2\n'
             "    // Bounded field count also bounds the O(n^2) dedup in read_input's `seen` list (CWE-400).\n"
             '    while out.len() < 1024 {\n'
             '        let nxt = mp_find_delim(body, dash, cstart)\n'
             '        if !nxt.0 { break }\n'
             '        let vend = nxt.1\n'
             '        if vend >= cstart {\n'
             '            let p = body[cstart..vend].clone()\n'
             '            let sep: Option<u64> = try { .Some(p.find("\\r\\n\\r\\n")?) } catch { _ => .None }\n'
             '            if sep is .Some(h_end) {\n'
             '                let head: str = p[0..h_end].clone()\n'
             '                let value: str = p[h_end + 4..p.len()].clone()\n'
             '                let (is_file, has_name, name) = mp_disposition(head)\n'
             '                if !is_file && has_name { out.push((name, value)) }\n'
             '            }\n'
             '        }\n'
             '        if nxt.3 { break }\n'
             '        cstart = nxt.2\n'
             '    }\n'
             '    out\n'
             '}\n'
             '\n'
             'test "multipart rejects delimiter lookalikes inside values and honors quoted semicolon boundaries" {\n'
             '    // `--BNDX` inside an uploaded file is not a delimiter line: it must not smuggle an `admin` field.\n'
             '    let smuggle = "--BND\\r\\nContent-Disposition: form-data; name=\\"f\\"; '
             'filename=\\"a.txt\\"\\r\\n\\r\\nline1\\r\\n--BNDX\\r\\nContent-Disposition: form-data; '
             'name=\\"admin\\"\\r\\n\\r\\n1\\r\\n--BND\\r\\nContent-Disposition: form-data; '
             'name=\\"ok\\"\\r\\n\\r\\nyes\\r\\n--BND--\\r\\n"\n'
             '    let f1 = form_fields("multipart/form-data; boundary=BND", smuggle)\n'
             '    assert f1.len() == 1\n'
             '    assert f1[0].0 == "ok" && f1[0].1 == "yes"\n'
             '    let f2 = form_fields("multipart/form-data; boundary=\\"a;b\\"", "--a;b\\r\\nContent-Disposition: '
             'form-data; name=\\"x\\"\\r\\n\\r\\n42\\r\\n--a;b--\\r\\n")\n'
             '    assert f2.len() == 1 && f2[0].1 == "42"\n'
             '    assert form_fields("multipart/form-data; boundary=", "--\\r\\n\\r\\n--").len() == 0\n'
             '    let pad: str = ""\n'
             '    for _ in 0..1100 { pad = "${pad}--B\\r\\nContent-Disposition: form-data; '
             'name=\\"k\\"\\r\\n\\r\\nv\\r\\n" }\n'
             '    pad = "${pad}--B--\\r\\n"\n'
             '    assert form_fields("multipart/form-data; boundary=B", pad).len() == 1024\n'
             '    assert form_fields("application/x-www-form-urlencoded", url_many()).len() == 1024\n'
             '}\n'
             '\n'
             'fn url_many() -> str {\n'
             '    let s: str = ""\n'
             '    for i in 0..1500 { s = "${s}k${i}=v&" }\n'
             '    s\n'
             '}\n',
             1)],
  'name': 'multipart',
  'summary': 'Anchor multipart delimiters (prevent field smuggling), strict quoted boundary, 1024-field cap '
             '(actions.blood)'},
 {'edits': [('bloodstro/rt/src/actions.blood',
             '    let pairs: Vec<(str, str)> = try { http.parse_query_pairs(body)? } catch { _ => [] }\n    pairs\n}',
             '    let raw_pairs: Vec<(str, str)> = try { http.parse_query_pairs(body)? } catch { _ => [] }\n'
             "    // Bound pair count so read_input's O(n^2) `seen` dedup cannot be amplified by tens of thousands of "
             'distinct keys.\n'
             '    let pairs: Vec<(str, str)> = []\n'
             '    for kv in raw_pairs {\n'
             '        if pairs.len() >= 1024 { break }\n'
             '        pairs.push(kv.clone())\n'
             '    }\n'
             '    pairs\n'
             '}',
             1)],
  'name': 'form-field-cap',
  'summary': 'Cap urlencoded form pair count at 1024 (bounds O(n^2) action input dedup DoS)'},
 {'edits': [('bloodstro/extras/src/imgsvc.blood',
             'fn parse_url(s: str) -> Option<Url> {',
             '/// RFC 3986 dot-segment removal on the URL path, as WHATWG `new URL()` does before Astro matches '
             '`pathname` patterns.\n'
             'fn normalize_url_path(p: str) -> str {\n'
             '    if !p.contains("..") && !p.contains("./") { return p.clone() }\n'
             '    let out: Vec<str> = []\n'
             '    let trailing = p.ends_with("/")\n'
             '    for seg in p.split("/") {\n'
             '        if seg.is_empty() || seg == "." { continue }\n'
             '        if seg == ".." {\n'
             '            if !out.is_empty() { let _removed = out.remove(out.len() - 1) ?? "" }\n'
             '        } else {\n'
             '            out.push(seg.clone())\n'
             '        }\n'
             '    }\n'
             '    let joined = std.text.join(out, "/")\n'
             '    if joined.is_empty() { return "/" }\n'
             '    if trailing { return "/$joined/" }\n'
             '    "/$joined"\n'
             '}\n'
             '\n'
             'test "image remote URL dot segments normalize like WHATWG URL before pathname matching" {\n'
             '    assert normalize_url_path("/img/../secret.png") == "/secret.png"\n'
             '    assert normalize_url_path("/img/./a.png") == "/img/a.png"\n'
             '    assert normalize_url_path("/a/b/../../c.png") == "/c.png"\n'
             '    assert normalize_url_path("/img/a.png") == "/img/a.png"\n'
             '}\n'
             '\n'
             'fn parse_url(s: str) -> Option<Url> {',
             1),
            ('bloodstro/extras/src/imgsvc.blood',
             '    let path = if pe == 0 { "/" } else { tail[0..pe].clone() }\n    if host.is_empty() { return .None }',
             '    let raw_path = if pe == 0 { "/" } else { tail[0..pe].clone() }\n'
             '    let path = normalize_url_path(raw_path)\n'
             '    if host.is_empty() { return .None }',
             1)],
  'name': 'image-path-normalize',
  'summary': 'Normalize dot segments in image remote URL pathnames before pathname allowlist match (imgsvc.blood)'},
 {'edits': [('bloodstro/cli/src/gen.blood',
             '        match bloodstro.rt.random_hex(16) {\n'
             '            .Some(h) => id = h,\n'
             '            .None => {\n'
             '                ctx.random_error = "cannot create a session id: the system random source failed"\n'
             '                return\n'
             '            },\n'
             '        }',
             '        id = bloodstro.rt.random_hex(16)\n        if id.is_empty() { return }',
             2),
            ('bloodstro/cli/src/gen.blood',
             '        out_line(mut r, "        if !ctx.random_error.is_empty() { return st.server_error(ctx, '
             'ctx.random_error.clone()) }")\n',
             '',
             1)],
  'name': 'gen-compile-head',
  'summary': 'Compile gen.blood session/server-island codegen on HEAD (skip once rt-agent 4d0d9e7 is merged)'}]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
    ap.add_argument("--only", default="")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--diff-dir", default="")
    args = ap.parse_args()

    if args.list:
        for p in PATCHES:
            print("%-22s %s" % (p["name"], p["summary"]))
        return 0

    only = [x for x in args.only.split(",") if x]
    unknown = [x for x in only if x not in [p["name"] for p in PATCHES]]
    if unknown:
        print("unknown patch names: %s" % ", ".join(unknown), file=sys.stderr)
        return 2

    selected = [p for p in PATCHES if not only or p["name"] in only]
    failed = False
    for p in selected:
        contents, orig = {}, {}
        ok = True
        for rel, old, new, cnt in p["edits"]:
            fpath = os.path.join(args.root, rel)
            if rel not in contents:
                text = open(fpath, encoding="utf-8").read()
                contents[rel] = text
                orig[rel] = text
            text = contents[rel]
            n_old = text.count(old)
            n_new = text.count(new) if new else 0
            if new and n_new == cnt:
                pass
            elif n_old == cnt:
                contents[rel] = text.replace(old, new)
            elif not new and n_old == 0:
                pass
            else:
                print("FAIL %s: context mismatch in %s (found %d old, expected %d; new present %d)" % (p["name"], rel, n_old, cnt, n_new))
                ok = False
        if not ok:
            failed = True
            continue
        if not args.check:
            for rel, text in contents.items():
                if text != orig[rel]:
                    open(os.path.join(args.root, rel), "w", encoding="utf-8").write(text)
        if args.diff_dir:
            os.makedirs(args.diff_dir, exist_ok=True)
            diff = []
            for rel in orig:
                diff.extend(difflib.unified_diff(orig[rel].splitlines(True), contents[rel].splitlines(True),
                                                fromfile="a/" + rel, tofile="b/" + rel))
            open(os.path.join(args.diff_dir, p["name"] + ".diff"), "w", encoding="utf-8").write("".join(diff))
        print("%s %s: %s" % ("checked" if args.check else "applied", p["name"], p["summary"]))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
