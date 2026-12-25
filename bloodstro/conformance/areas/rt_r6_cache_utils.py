"""rt: U10 config `cache.provider` (custom `entrypoint` and `astro/cache/memory`) and `astro/cache/provider-utils`:
pluggable CacheProvider interface (get/set/invalidate/onRequest/setHeaders), handleCache semantics, provider-utils helpers,
cache/utils.js config normalization, defaultSetHeaders, AstroCache set merging + applyCacheHeaders, cache_key query behavior.
Expected values come from executing real Astro 7.5.3 modules and live Astro 7.5.3 servers with cache.provider configs."""
import json, os, shutil, subprocess
from lib import *
from _twin import AstroServer

REF = ("config.cache.provider + astro/cache/memory + astro/cache/provider-utils: "
       "astro/dist/core/cache/provider-utils.js, cache/utils.js, cache/runtime/{utils,cache}.js, "
       "cache/{provider,handler,memory-provider,vite-plugin}.js, astro/package.json exports")

SEL_HDRS = ["cdn-cache-control", "cache-tag", "cache-control", "last-modified", "etag", "x-swr", "x-onreq", "expires"]

CC_CASES = []
for ma in (None, 0, 60):
    for swr in (None, 0, 30):
        for ex in (None, [], ["public"], ["no-cache", "must-revalidate"]):
            CC_CASES.append({"maxAge": ma, "swr": swr, "extra": ex})

COND_CASES = [
    (None, ""), (None, '"v1"'), (0, 'W/"abc"'), (1709164800000, '"leap"'),
    (1712345678123, 'tag with space'), (1790000000000, ""),
]

TAG_CASES = [
    ("none", None), ("str", "t1"), ("empty", ""), ("arr", ["a", "b", "a"]), ("emptyarr", []),
]
PATHS_TAG = ["/", "/blog/post", "/a b?x=1&y=2", "/ü/😀", "", "/trailing/"]

PROV_NORM_CASES = [
    {"entrypoint": "astro/cache/memory"},
    {"name": "memory", "entrypoint": "astro/cache/memory", "config": {"max": 5, "query": {"sort": False}}},
    {"name": "cdn", "entrypoint": "https://cdn.example.com/cache/p.mjs", "config": {}},
    {"entrypoint": "/opt/providers/custom.mjs", "config": {"ttl": 1}},
]

RULE_CASES = [None, {}, {"maxAge": 0}, {"maxAge": 60, "swr": 30}, {"tags": []}, {"tags": ["a", "b"], "swr": 10}]

CACHE_SEQ_CASES = [
    [
        {"kind": "plain", "maxAge": 60},
        {"kind": "plain", "maxAge": 10, "swr": 5, "tags": ["a", "b", "a"]},
        {"kind": "plain", "swr": 20, "tags": ["b", "c"], "hasEtag": True, "etag": '"e1"'},
        {"kind": "plain", "lastModified": 1700000000000},
        {"kind": "plain", "lastModified": 1600000000000, "hasEtag": True, "etag": ""},
        {"kind": "plain", "lastModified": 1800000000000},
    ],
    [
        {"kind": "plain", "maxAge": 30, "tags": ["x"], "lastModified": 1700000000000},
        {"kind": "disable"},
    ],
    [
        {"kind": "plain", "maxAge": 30, "tags": ["x"]},
        {"kind": "disable"},
        {"kind": "live", "hasHint": False},
    ],
    [
        {"kind": "disable"},
        {"kind": "live", "hasHint": True, "tags": ["live", "x"], "lastModified": 1700000001000},
    ],
    [
        {"kind": "plain", "maxAge": 0, "swr": 0, "tags": []},
    ],
]

INITIAL_HDR_CASES = [
    {},
    {"cache-control": "private"},
    {"expires": "Wed, 21 Oct 2026 07:28:00 GMT"},
    {"etag": '"orig"', "cdn-cache-control": "max-age=999"},
]

DH_CASES = [
    (None, None, [], None, ""),
    (60, None, [], None, ""),
    (0, 0, ["a", "b"], None, ""),
    (None, 30, ["t1"], 1709164800000, '"e"'),
    (120, 60, ["a", "a"], 0, 'W/"x"'),
]

CACHE_KEY_PAIRS = [
    ("/a", "/a"),
    ("/a?b=2&a=1&utm_source=x", "/a?a=1&b=2"),
    ("/a?b=2&a=1&utm_source=x", "/a?b=2&a=1&utm_source=y"),
    ("/a?utm_source=x", "/a?fbclid=1"),
    ("/a?ref=1", "/a"),
    ("/a?UTM_X=1&li_fat_id=9", "/a"),
    ("/a?x=1&x=2", "/a?x=1"),
    ("/a?x=1&x=2", "/a?x=2&x=1"),
    ("/a?b=1&a=2&a=3", "/a?b=1&a=2"),
    ("/a?q=a%20b", "/a?q=a+b"),
    ("/a?q=%C3%BC", "/a?q=%C3%BC&utm_campaign=z"),
    ("/a?_ga=1&_gl=2", "/a?gclid=3"),
    ("/a?z=9", "/b?z=9"),
]


def bq(s):
    out = ['"']
    for ch in s:
        o = ord(ch)
        if ch == '"': out.append('\\"')
        elif ch == '\\': out.append('\\\\')
        elif ch == '\n': out.append('\\n')
        elif ch == '\r': out.append('\\r')
        elif ch == '\t': out.append('\\t')
        elif o < 0x20 or o == 0x7f: out.append('\\u{%x}' % o)
        else: out.append(ch)
    out.append('"')
    return ''.join(out)


def opt_u64_b(v):
    return ".None" if v is None else f".Some({v})"


def opt_str_b(v):
    return ".None" if v is None else f".Some({bq(v)})"


def vec_str_b(lst):
    return "[" + ", ".join(bq(x) for x in (lst or [])) + "]"


def tags_b_from_py(t):
    if t is None:
        return "bloodstro.rt.cacheutil.TagsInput.None"
    if isinstance(t, str):
        return f"bloodstro.rt.cacheutil.TagsInput.One({bq(t)})"
    return f"bloodstro.rt.cacheutil.TagsInput.Many({vec_str_b(t)})"


def cc_opts_b(c):
    return f"bloodstro.rt.cacheutil.CacheControlOptions {{ max_age: {opt_u64_b(c['maxAge'])}, swr: {opt_u64_b(c['swr'])} }}"


def cache_opt_in_b(max_age=None, swr=None, tags=None, last_modified=None, etag=""):
    return ("bloodstro.rt.cacheutil.CacheOptionsInput { "
            f"max_age: {opt_u64_b(max_age)}, swr: {opt_u64_b(swr)}, "
            f"tags: {vec_str_b(tags or [])}, last_modified_ms: {opt_u64_b(last_modified)}, etag: {bq(etag)} }}")


HELPERS = r"""
fn qs(s: str) -> str { bloodstro.rt.json_str(s) }
fn jb(b: bool) -> str { if b { "true" } else { "false" } }

fn jstr_list(v: Vec<str>) -> str {
    let parts: Vec<str> = []
    for s in v { parts.push(qs(s)) }
    "[${std.text.join(parts, ",")}]"
}

fn jmap(pairs: Vec<(str, str)>) -> str {
    let parts: Vec<str> = []
    for kv in pairs { parts.push("${qs(kv.0)}:${kv.1}") }
    "{${std.text.join(parts, ",")}}"
}

fn jhdrs(h: Vec<(str, str)>) -> str {
    let parts: Vec<str> = []
    for kv in h { parts.push("${qs(kv.0.lower())}:${qs(kv.1)}") }
    "{${std.text.join(parts, ",")}}"
}

fn opt_str_json(v: Option<str>) -> str {
    match v { .Some(s) => qs(s), .None => "null" }
}

fn norm_or_null(s: str) -> str {
    if s.is_empty() { "null" } else { s.clone() }
}

fn inv_res_json(r: Result<u64, str>) -> str {
    match r { .Ok(n) => "{\"ok\":${n}}", .Err(e) => "{\"err\":${qs(e)}}" }
}

fn hc_json(r: bloodstro.rt.cacheutil.ProviderResp) -> str {
    jmap([("headers", jhdrs(r.headers)), ("body", qs(r.body))])
}

fn cdn_set_headers(o: bloodstro.rt.cacheutil.CacheOptionsInput) -> Vec<(str, str)> {
    let out: Vec<(str, str)> = []
    if o.max_age is .Some(m) { out.push(("cdn-cache-control", "max-age=${m}")) }
    if o.swr is .Some(s) { out.push(("x-swr", "${s}")) }
    if o.tags.len() > 0 { out.push(("cache-tag", std.text.join(o.tags, "|"))) }
    if o.last_modified_ms is .Some(lm) {
        out.push(("last-modified", bloodstro.rt.http_date(std.time.Timestamp { ns: lm.to_i64() * 1000000i64 })))
    }
    if !o.etag.is_empty() { out.push(("etag", o.etag.clone())) }
    out
}

fn kv_inv(path: str, tags: Vec<str>) -> u64 {
    let pb: u64 = if path.is_empty() { 1 } else { 2 }
    tags.len() * 10 + pb
}

fn on_req_echo(path: str, hdrs: Vec<(str, str)>, inner: str) -> bloodstro.rt.cacheutil.ProviderResp {
    let out = hdrs.clone()
    out.push(("cdn-cache-control", "max-age=5"))
    out.push(("x-onreq", "echo"))
    bloodstro.rt.cacheutil.ProviderResp { headers: out, body: "echo(${path}):${inner}" }
}

fn on_req_fresh(path: str, hdrs: Vec<(str, str)>, inner: str) -> bloodstro.rt.cacheutil.ProviderResp {
    bloodstro.rt.cacheutil.ProviderResp { headers: [("x-onreq", "fresh")], body: "fresh-body" }
}

fn custom_prov(mode: str) -> bloodstro.rt.cacheutil.CacheProvider {
    bloodstro.rt.cacheutil.CacheProvider {
        name: "custom-test", has_set_headers: mode != "noHeaders",
        has_on_request: mode == "echo" || mode == "fresh",
    }
}

fn snap(st: bloodstro.rt.cacheutil.AstroCacheState) -> str {
    let op: Vec<str> = []
    if st.max_age is .Some(m) { op.push("\"maxAge\":${m}") }
    if st.swr is .Some(s) { op.push("\"swr\":${s}") }
    if st.etag is .Some(e) { op.push("\"etag\":${qs(e)}") }
    if st.last_modified_ms is .Some(lm) { op.push("\"lastModified\":${lm}") }
    op.push("\"tags\":${jstr_list(st.tags)}")
    let ojson = "{${std.text.join(op, ",")}}"
    jmap([("options", ojson), ("tags", jstr_list(st.tags)), ("active", jb(bloodstro.rt.cacheutil.is_cache_active(st)))])
}

pub const prerender: bool = false
"""


def build_blood_source():
    L = ["namespace site.api.cache", "", HELPERS.strip(), "", "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {", "    let top: Vec<(str, str)> = []"]

    L.append("    let ptrows: Vec<(str, str)> = []")
    for p in PATHS_TAG:
        L.append(f'    ptrows.push(({bq(p)}, qs(bloodstro.rt.cacheutil.path_tag({bq(p)}))))')
    L.append('    top.push(("pathTag", jmap(ptrows)))')

    L.append("    let ccrows: Vec<(str, str)> = []")
    for i, c in enumerate(CC_CASES):
        ex = "[]" if c["extra"] is None else vec_str_b(c["extra"])
        L.append(f'    ccrows.push(({bq(str(i))}, opt_str_json(bloodstro.rt.cacheutil.build_cache_control_directives({cc_opts_b(c)}, {ex}))))')
    L.append('    top.push(("ccDirectives", jmap(ccrows)))')

    L.append("    let chrows: Vec<(str, str)> = []")
    for i, (lm, et) in enumerate(COND_CASES):
        L.append(f'    chrows.push(({bq(str(i))}, jhdrs(bloodstro.rt.cacheutil.conditional_headers({opt_u64_b(lm)}, {bq(et)}))))')
    L.append('    top.push(("condHeaders", jmap(chrows)))')

    L.append("    let trows: Vec<(str, str)> = []")
    for tname, tval in TAG_CASES:
        ti = tags_b_from_py(tval)
        L.append(f'    trows.push(({bq("n|" + tname)}, jstr_list(bloodstro.rt.cacheutil.normalize_tags({ti}))))')
        for pk, pv in [("undef", ""), ("path", "/foo"), ("q", "/foo?a=1")]:
            key = f"c|{tname}|{pk}"
            L.append(f'    trows.push(({bq(key)}, jstr_list(bloodstro.rt.cacheutil.collect_invalidation_tags({ti}, {bq(pv)}))))')
    L.append('    top.push(("tags", jmap(trows)))')

    L.append("    let curows: Vec<(str, str)> = []")
    for i, c in enumerate(PROV_NORM_CASES):
        nm = opt_str_b(c.get("name"))
        cj = "" if "config" not in c else json.dumps(c["config"], separators=(",", ":"))
        L.append(f'    curows.push(({bq("p" + str(i))}, bloodstro.rt.cacheutil.normalize_cache_provider_json({bq(c["entrypoint"])}, {nm}, {bq(cj)})))')
    for i, r in enumerate(RULE_CASES):
        if r is None:
            ma, swr, tags, ht = ".None", ".None", "[]", "false"
        else:
            ma = opt_u64_b(r.get("maxAge"))
            swr = opt_u64_b(r.get("swr"))
            tags = vec_str_b(r.get("tags") or [])
            ht = "true" if "tags" in r else "false"
        L.append(f'    curows.push(({bq("r" + str(i))}, norm_or_null(bloodstro.rt.cacheutil.normalize_route_rule_cache_json({ma}, {swr}, {tags}, {ht}))))')
    rj1 = "bloodstro.rt.cacheutil.normalize_route_rule_cache_json(.Some(10), .None, [], false)"
    rj_null = "bloodstro.rt.cacheutil.normalize_route_rule_cache_json(.None, .None, [], false)"
    rj2 = "bloodstro.rt.cacheutil.normalize_route_rule_cache_json(.None, .None, [\"z\"], true)"
    pv = f'[("/x", {rj1}), ("/skip", {rj_null}), ("/z", {rj2})]'
    L.append(f'    curows.push(("ex_mix", norm_or_null(bloodstro.rt.cacheutil.extract_cache_routes_json({pv}))))')
    L.append('    curows.push(("ex_none", norm_or_null(bloodstro.rt.cacheutil.extract_cache_routes_json([]))))')
    L.append('    curows.push(("cm_off", norm_or_null(bloodstro.rt.cacheutil.cache_config_to_manifest_json(false, "", "", ""))))')
    L.append('    curows.push(("cm_mem", norm_or_null(bloodstro.rt.cacheutil.cache_config_to_manifest_json(true, "astro/cache/memory", "", ""))))')
    L.append('    curows.push(("cm_full", norm_or_null(bloodstro.rt.cacheutil.cache_config_to_manifest_json(true, "file:///opt/x/p.mjs", "{\\"max\\":3}", "{\\"/cm\\":{\\"maxAge\\":5,\\"tags\\":[\\"p\\"]}}"))))')
    L.append('    top.push(("cacheUtils", jmap(curows)))')

    L.append("    let dhrows: Vec<(str, str)> = []")
    for i, (ma, swr, tg, lm, et) in enumerate(DH_CASES):
        L.append(f'    dhrows.push(({bq(str(i))}, jhdrs(bloodstro.rt.cacheutil.default_set_headers({cache_opt_in_b(ma, swr, tg, lm, et)}))))')
    L.append('    top.push(("defaultHeaders", jmap(dhrows)))')

    L.append("    let acrows: Vec<(str, str)> = []")
    for si, seq in enumerate(CACHE_SEQ_CASES):
        L.append(f"    let st{si}_0 = bloodstro.rt.cacheutil.AstroCacheState {{}}")
        for j, step in enumerate(seq):
            prev = f"st{si}_{j}"
            kind = step["kind"]
            if kind == "disable":
                call = f"{prev}.cache_set(true, .None, .None, \"\", false, .None, [])"
            elif kind == "live":
                call = (f"{prev}.cache_set_live({str(step['hasHint']).lower()}, "
                        f"{opt_u64_b(step.get('lastModified'))}, {vec_str_b(step.get('tags') or [])})")
            else:
                call = (f"{prev}.cache_set(false, {opt_u64_b(step.get('maxAge'))}, {opt_u64_b(step.get('swr'))}, "
                        f"{bq(step.get('etag', ''))}, {str(bool(step.get('hasEtag'))).lower()}, "
                        f"{opt_u64_b(step.get('lastModified'))}, {vec_str_b(step.get('tags') or [])})")
            L.append(f"    let st{si}_{j+1} = {call}")
        accsn = ", ".join(f"snap(st{si}_{j})" for j in range(1, len(seq) + 1))
        L.append(f'    let accsn{si}: Vec<str> = [{accsn}]')
        L.append(f'    acrows.push(({bq("seq" + str(si))}, "[${{std.text.join(accsn{si}, ",")}}]"))')
    L.append('    top.push(("cacheSnapshots", jmap(acrows)))')

    L.append("    let ahrows: Vec<(str, str)> = []")
    for prov_kind in ["default", "custom"]:
        prov_b = ".None" if prov_kind == "default" else '.Some(custom_prov("headersOnly"))'
        for ii, ih in enumerate(INITIAL_HDR_CASES):
            init_b = "[" + ", ".join(f'({bq(k)}, {bq(v)})' for k, v in ih.items()) + "]"
            L.append(f'    let s_full_{prov_kind}_{ii} = bloodstro.rt.cacheutil.AstroCacheState {{ max_age: .Some(45), swr: .Some(15), etag: .Some("\\"cetag\\""), last_modified_ms: .Some(1709164800000), tags: ["ta", "tb"], disabled: false }}')
            L.append(f'    let s_tags_{prov_kind}_{ii} = bloodstro.rt.cacheutil.AstroCacheState {{ tags: ["onlytag"] }}')
            L.append(f'    let s_dis_{prov_kind}_{ii} = bloodstro.rt.cacheutil.AstroCacheState {{ max_age: .Some(10), disabled: true }}')
            for sn in ("s_full", "s_tags", "s_dis"):
                key = f"{prov_kind}|{ii}|{sn}"
                var = f"{sn}_{prov_kind}_{ii}"
                L.append(f'    ahrows.push(({bq(key)}, jhdrs(bloodstro.rt.cacheutil.apply_cache_headers({var}, {prov_b}, {init_b}, cdn_set_headers))))')
    L.append('    top.push(("applyHeaders", jmap(ahrows)))')

    L.append("    let cprows: Vec<(str, str)> = []")
    L.append('    cprows.push(("invTagsPath", inv_res_json(bloodstro.rt.cacheutil.cache_invalidate(.Some(custom_prov("headersOnly")), bloodstro.rt.cacheutil.TagsInput.Many(["a", "b"]), "/p1", kv_inv))))')
    L.append('    cprows.push(("invNoProvider", inv_res_json(bloodstro.rt.cacheutil.cache_invalidate(.None, bloodstro.rt.cacheutil.TagsInput.One("x"), "", kv_inv))))')
    L.append('    cprows.push(("invWithProviderPath", inv_res_json(bloodstro.rt.cacheutil.cache_invalidate(.Some(custom_prov("headersOnly")), bloodstro.rt.cacheutil.TagsInput.None, "/solo", kv_inv))))')
    for hk, hst in [("cached", 'bloodstro.rt.cacheutil.AstroCacheState { max_age: .Some(25), tags: ["hc"] }'),
                    ("tagsOnly", 'bloodstro.rt.cacheutil.AstroCacheState { tags: ["hc"] }'),
                    ("uncached", "bloodstro.rt.cacheutil.AstroCacheState {}"),
                    ("disabled", "bloodstro.rt.cacheutil.AstroCacheState { max_age: .Some(25), disabled: true }")]:
        for pk, m in [("noProvider", None), ("headersOnly", "headersOnly"), ("noHeaders", "noHeaders"), ("echo", "echo"), ("fresh", "fresh")]:
            pexpr = ".None" if m is None else f'.Some(custom_prov("{m}"))'
            onr_fn = "on_req_fresh" if m == "fresh" else "on_req_echo"
            L.append(f'    cprows.push(({bq("hc|" + hk + "|" + pk)}, hc_json(bloodstro.rt.cacheutil.handle_cache({hst}, {pexpr}, "/hc", [("content-type", "text/plain"), ("x-inner", "1")], "BODY", cdn_set_headers, {onr_fn}))))')
    L.append('    top.push(("customProv", jmap(cprows)))')

    L.append("    let krows: Vec<(str, str)> = []")
    for i, (pa, pb) in enumerate(CACHE_KEY_PAIRS):
        for side, full in (("A", pa), ("B", pb)):
            path, _, q = full.partition("?")
            L.append(f'    krows.push(({bq(f"{i}{side}")}, qs(bloodstro.rt.cache_key({bq(path)}, {bq(q)}))))')
    L.append('    top.push(("cacheKey", jmap(krows)))')

    L.append("    http.Response.text(200, jmap(top))")
    L.append("}")
    return "\n".join(L) + "\n"


NODE_PURE = r"""
import * as PU from './node_modules/astro/dist/core/cache/provider-utils.js';
import { normalizeCacheProviderConfig, normalizeRouteRuleCacheOptions, extractCacheRoutesFromRouteRules, cacheConfigToManifest } from './node_modules/astro/dist/core/cache/utils.js';
import { defaultSetHeaders } from './node_modules/astro/dist/core/cache/runtime/utils.js';
import { AstroCache, applyCacheHeaders, isCacheActive } from './node_modules/astro/dist/core/cache/runtime/cache.js';
import memoryDist from './node_modules/astro/dist/core/cache/memory-provider.js';
import memoryPkg from 'astro/cache/memory';

const spec = JSON.parse(process.env.SPEC_JSON);
const out = {};

out.pathTag = {};
for (const p of spec.pathsTag) out.pathTag[p] = PU.pathTag(p);

out.ccDirectives = {};
spec.ccCases.forEach((c, i) => {
  const o = {};
  if (c.maxAge !== null) o.maxAge = c.maxAge;
  if (c.swr !== null) o.swr = c.swr;
  const r = PU.buildCacheControlDirectives(o, c.extra === null ? undefined : c.extra);
  out.ccDirectives[String(i)] = r === undefined ? null : r;
});

out.condHeaders = {};
spec.condCases.forEach(([lm, et], i) => {
  const h = new Headers();
  const o = { etag: et };
  if (lm !== null) o.lastModified = new Date(lm);
  PU.setConditionalHeaders(h, o);
  out.condHeaders[String(i)] = Object.fromEntries(h.entries());
});

out.tags = {};
for (const [name, tv] of spec.tagCases) {
  const val = name === 'none' ? undefined : tv;
  out.tags['n|' + name] = PU.normalizeTags(val);
  for (const pk of ['undef', 'path', 'q']) {
    const o = { tags: Array.isArray(val) ? [...val] : val };
    if (pk === 'path') o.path = '/foo';
    if (pk === 'q') o.path = '/foo?a=1';
    out.tags[`c|${name}|${pk}`] = PU.collectInvalidationTags(o);
  }
}

const cu = {};
spec.provNormCases.forEach((c, i) => {
  const o = { entrypoint: c.entrypoint };
  if (c.name !== undefined) o.name = c.name;
  if ('config' in c) o.config = c.config;
  cu['p' + i] = normalizeCacheProviderConfig(o) ?? null;
});
spec.ruleCases.forEach((r, i) => {
  cu['r' + i] = normalizeRouteRuleCacheOptions(r === null ? undefined : r) ?? null;
});
cu.ex_mix = extractCacheRoutesFromRouteRules({ '/x': { maxAge: 10 }, '/skip': {}, '/z': { tags: ['z'] } }) ?? null;
cu.ex_none = extractCacheRoutesFromRouteRules({}) ?? null;
cu.cm_off = cacheConfigToManifest({}, undefined) ?? null;
cu.cm_mem = cacheConfigToManifest({ provider: { entrypoint: 'astro/cache/memory' } }, undefined) ?? null;
cu.cm_full = cacheConfigToManifest(
  { provider: { entrypoint: new URL('file:///opt/x/p.mjs'), config: { max: 3 } } },
  { '/cm': { maxAge: 5, tags: ['p'] } },
) ?? null;
out.cacheUtils = JSON.parse(JSON.stringify(cu));

out.defaultHeaders = {};
spec.dhCases.forEach(([ma, swr, tg, lm, et], i) => {
  const o = { tags: tg, etag: et };
  if (ma !== null) o.maxAge = ma;
  if (swr !== null) o.swr = swr;
  if (lm !== null) o.lastModified = new Date(lm);
  out.defaultHeaders[String(i)] = Object.fromEntries(defaultSetHeaders(o).entries());
});

function normOpts(o) {
  const r = { tags: [...o.tags] };
  for (const k of ['maxAge', 'swr', 'etag']) if (k in o) r[k] = o[k];
  if ('lastModified' in o) r.lastModified = o.lastModified.getTime();
  return r;
}
out.cacheSnapshots = {};
spec.seqCases.forEach((seq, si) => {
  const c = new AstroCache(undefined);
  const snaps = [];
  for (const s of seq) {
    if (s.kind === 'disable') c.set(false);
    else if (s.kind === 'live') {
      const e = { id: 'l1', data: { x: 1 } };
      if (s.hasHint) {
        const hint = {};
        if (s.lastModified !== undefined && s.lastModified !== null) hint.lastModified = new Date(s.lastModified);
        if (s.tags) hint.tags = s.tags;
        e.cacheHint = hint;
      }
      c.set(e);
    } else {
      const o = {};
      if (s.maxAge !== undefined && s.maxAge !== null) o.maxAge = s.maxAge;
      if (s.swr !== undefined && s.swr !== null) o.swr = s.swr;
      if (s.hasEtag) o.etag = s.etag;
      if (s.lastModified !== undefined && s.lastModified !== null) o.lastModified = new Date(s.lastModified);
      if (s.tags) o.tags = s.tags;
      c.set(o);
    }
    snaps.push({ options: normOpts(c.options), tags: c.tags, active: isCacheActive(c) });
  }
  out.cacheSnapshots['seq' + si] = snaps;
});

function cdnSetHeaders(o) {
  const h = new Headers();
  if (o.maxAge !== undefined) h.set('CDN-Cache-Control', `max-age=${o.maxAge}`);
  if (o.swr !== undefined) h.set('X-Swr', String(o.swr));
  if (o.tags.length) h.set('Cache-Tag', o.tags.join('|'));
  if (o.lastModified) h.set('Last-Modified', o.lastModified.toUTCString());
  if (o.etag) h.set('ETag', o.etag);
  return h;
}
function projHeaders(h) {
  const m = {};
  for (const k of spec.selHdrs) m[k] = h.get(k);
  return m;
}

out.applyHeaders = {};
for (const pk of ['default', 'custom']) {
  for (let ii = 0; ii < spec.initHdrCases.length; ii++) {
    for (const sn of ['s_full', 's_tags', 's_dis']) {
      const provider = pk === 'default' ? undefined : { name: 'cdn', setHeaders: cdnSetHeaders, invalidate() {} };
      const cache = new AstroCache(provider);
      if (sn === 's_full') cache.set({ maxAge: 45, swr: 15, etag: '"cetag"', lastModified: new Date(1709164800000), tags: ['ta', 'tb'] });
      if (sn === 's_tags') cache.set({ tags: ['onlytag'] });
      if (sn === 's_dis') { cache.set({ maxAge: 10 }); cache.set(false); }
      const res = new Response('body', { headers: spec.initHdrCases[ii] });
      applyCacheHeaders(cache, res, new Request('https://fixture.test/'));
      out.applyHeaders[`${pk}|${ii}|${sn}`] = projHeaders(res.headers);
    }
  }
}

const cpr = {};
const cprov = {
  name: 'custom-test',
  invalidate(options) {
    const t = PU.normalizeTags(options.tags);
    return t.length * 10 + (options.path ? 2 : 1);
  },
};
cpr.invTagsPath = { ok: await new AstroCache(cprov).invalidate({ tags: ['a', 'b'], path: '/p1' }) };
try { await new AstroCache(undefined).invalidate({ tags: ['x'] }); }
catch (e) { cpr.invNoProvider = { err: e.name }; }
cpr.invWithProviderPath = { ok: await new AstroCache(cprov).invalidate({ tags: undefined, path: '/solo' }) };

function makeProv(kind) {
  const base = { name: 'p' };
  if (kind === 'headersOnly') base.setHeaders = cdnSetHeaders;
  if (kind === 'noHeaders') {}
  if (kind === 'echo') {
    base.setHeaders = cdnSetHeaders;
    base.onRequest = async (ctx, next) => {
      const r = await next();
      const body = await r.text();
      const h = new Headers(r.headers);
      h.set('CDN-Cache-Control', 'max-age=5');
      h.set('X-OnReq', 'echo');
      return new Response(`echo(${new URL(ctx.request.url).pathname}):${body}`, { status: 200, headers: h });
    };
  }
  if (kind === 'fresh') {
    base.setHeaders = cdnSetHeaders;
    base.onRequest = async (ctx, next) => {
      return new Response('fresh-body', { status: 200, headers: { 'X-OnReq': 'fresh' } });
    };
  }
  return base;
}

for (const [hk, seed] of [
  ['cached', { maxAge: 25, tags: ['hc'] }],
  ['tagsOnly', { tags: ['hc'] }],
  ['uncached', null],
  ['disabled', 'disable'],
]) {
  for (const pk of ['noProvider', 'headersOnly', 'noHeaders', 'echo', 'fresh']) {
    const p = pk === 'noProvider' ? null : makeProv(pk);
    const mkCache = () => {
      const c = new AstroCache(p ?? undefined);
      if (seed === 'disable') { c.set({ maxAge: 25 }); c.set(false); }
      else if (seed) c.set(seed);
      return c;
    };
    const innerRaw = async () => new Response('BODY', { status: 200, headers: { 'content-type': 'text/plain', 'x-inner': '1' } });
    let res;
    if (!p) res = await innerRaw();
    else if (p.onRequest) {
      const inner = async () => {
        const r = await innerRaw();
        applyCacheHeaders(mkCache(), r, new Request('https://fixture.test/hc'));
        return r;
      };
      res = await p.onRequest({ request: new Request('https://fixture.test/hc'), url: new URL('https://fixture.test/hc'), logger: { info() {}, warn() {}, error() {} } }, inner);
      res.headers.delete('CDN-Cache-Control');
      res.headers.delete('Cache-Tag');
    } else {
      res = await innerRaw();
      applyCacheHeaders(mkCache(), res, new Request('https://fixture.test/hc'));
    }
    cpr['hc|' + hk + '|' + pk] = { headers: projHeaders(res.headers), body: await res.text() };
  }
}
out.customProv = cpr;

const DEFAULT_EX = ['fbclid','gclid','gbraid','wbraid','dclid','msclkid','twclid','li_fat_id','mc_cid','mc_eid','_ga','_gl','_hsenc','_hsmi','_ke','oly_anon_id','oly_enc_id','rb_clickid','s_cid','vero_id','wickedid','yclid','__s','ref'];
function expectedKey(full) {
  const u = new URL('https://ex.test' + full);
  const params = new URLSearchParams(u.searchParams);
  for (const key of [...new Set([...params.keys()])]) {
    const lk = key.toLowerCase();
    if (lk.startsWith('utm_') || DEFAULT_EX.includes(lk)) params.delete(key);
  }
  params.sort();
  const qs = params.toString();
  return u.pathname + (qs ? '?' + qs : '');
}
out.cacheKey = {};
spec.keyPairs.forEach(([pa, pb], i) => {
  out.cacheKey[i + 'A'] = expectedKey(pa);
  out.cacheKey[i + 'B'] = expectedKey(pb);
});

async function memHit(fullA, fullB) {
  const p = memoryDist({});
  const next = async () => new Response('fresh', { headers: { 'CDN-Cache-Control': 'max-age=60' } });
  const mk = (u) => ({ request: new Request('https://ex.test' + u), url: new URL('https://ex.test' + u), logger: { info() {}, warn() {}, error() {} } });
  await p.onRequest(mk(fullA), next);
  const r2 = await p.onRequest(mk(fullB), next);
  return r2.headers.get('X-Astro-Cache') === 'HIT';
}
out.memKeyHit = [];
for (const [pa, pb] of spec.keyPairs) out.memKeyHit.push(await memHit(pa, pb));

out.mem = {};
async function runMemSeq(config, steps) {
  const p = memoryDist(config);
  const rows = [];
  for (const s of steps) {
    if (s.inv) { await p.invalidate(s.inv); rows.push({ inv: true }); continue; }
    const u = 'https://ex.test' + s.url;
    const res = await p.onRequest(
      { request: new Request(u, { method: s.method || 'GET' }), url: new URL(u), logger: { info() {}, warn() {}, error() {} } },
      async () => new Response('B' + s.tag, { status: 200, headers: { 'CDN-Cache-Control': 'max-age=60', 'Cache-Tag': (s.tags || []).join(', ') } }),
    );
    rows.push({ st: res.status, x: res.headers.get('x-astro-cache'), body: await res.text() });
  }
  return rows;
}
out.mem.includeQuery = await runMemSeq({ query: { include: ['a', 'b'] } }, [
  { url: '/inc?b=2&a=1&c=9', tag: '1' }, { url: '/inc?b=2&a=1&c=8', tag: '2' },
  { url: '/inc?a=2&b=2', tag: '3' }, { url: '/inc?b=2&a=2', tag: '4' },
]);
out.mem.excludeEmpty = await runMemSeq({ query: { exclude: [] } }, [
  { url: '/ex?b=2&utm_source=x', tag: '1' }, { url: '/ex?b=2', tag: '2' },
  { url: '/ex?b=2&utm_source=x', tag: '3' },
]);
out.mem.sortFalse = await runMemSeq({ query: { sort: false } }, [
  { url: '/s?a=1&b=2', tag: '1' }, { url: '/s?b=2&a=1', tag: '2' }, { url: '/s?a=1&b=2', tag: '3' },
]);
out.mem.lru2 = await runMemSeq({ max: 2 }, [
  { url: '/l/1', tag: '1' }, { url: '/l/2', tag: '2' }, { url: '/l/1', tag: '3' },
  { url: '/l/3', tag: '4' }, { url: '/l/1', tag: '5' }, { url: '/l/2', tag: '6' },
]);
out.mem.nonGet = await runMemSeq({}, [
  { url: '/pg', method: 'POST', tag: 'p1' }, { url: '/pg', method: 'POST', tag: 'p2' },
]);
out.mem.inval = await runMemSeq({}, [
  { url: '/t/1', tag: 'a', tags: ['ta'] }, { url: '/t/2', tag: 'b', tags: ['tb'] },
  { inv: { tags: 'ta' } },
  { url: '/t/1', tag: 'a2', tags: ['ta'] }, { url: '/t/2', tag: 'b2', tags: ['tb'] },
  { inv: { path: '/t/2' } },
  { url: '/t/2', tag: 'b3', tags: ['tb'] },
]);
try { memoryDist({ query: { include: ['a'], exclude: ['b'] } }); out.mem.conflict = { noError: true }; }
catch (e) { out.mem.conflict = { name: e.name, hasMessage: typeof e.message === 'string' && e.message.length > 0 }; }
out.memPkgSame = (memoryPkg === memoryDist);

console.log(JSON.stringify(out));
"""


CUSTOM_PROVIDER_MJS = """
const store = globalThis.__cpStore || (globalThis.__cpStore = new Map());
export default function customProvider(config = {}) {
  const prefix = config.prefix || 'none';
  return {
    name: 'custom-live',
    setHeaders(options) {
      const h = new Headers();
      if (options.maxAge !== undefined) h.set('CDN-Cache-Control', `max-age=${options.maxAge}`);
      if (options.tags && options.tags.length) h.set('Cache-Tag', options.tags.join(', '));
      h.set('X-SetHeaders', prefix);
      return h;
    },
    async invalidate(options) {
      const tags = Array.isArray(options.tags) ? options.tags : (options.tags ? [options.tags] : []);
      globalThis.__cpInvalidations = (globalThis.__cpInvalidations || 0) + 1;
      let dropped = 0;
      for (const [k, v] of store) {
        if (tags.some(t => v.tags.includes(t))) { store.delete(k); dropped++; }
      }
      return { dropped };
    },
    async onRequest(context, next) {
      if (context.request.method !== 'GET') return next();
      const url = new URL(context.request.url);
      if (url.pathname === '/api/seen') {
        return new Response(JSON.stringify({ invalidations: globalThis.__cpInvalidations || 0, seenConfig: config }),
          { status: 200, headers: { 'content-type': 'application/json' } });
      }
      const key = url.pathname + url.search;
      const hit = store.get(key);
      if (hit) {
        return new Response(hit.body, { status: 200, headers: { 'content-type': hit.ct, 'X-Prov': prefix, 'X-Prov-State': 'HIT' } });
      }
      const res = await next();
      const ct = res.headers.get('content-type') || '';
      const body = await res.text();
      if (res.status === 200 && ct.includes('text/html')) {
        const tags = (res.headers.get('Cache-Tag') || '').split(',').map(s => s.trim()).filter(Boolean);
        store.set(key, { body, tags, ct });
        const h = new Headers(res.headers);
        h.set('X-Prov', prefix);
        h.set('X-Prov-State', 'MISS');
        return new Response(body, { status: 200, headers: h });
      }
      return new Response(body, { status: res.status, headers: res.headers });
    },
  };
}
"""

CUSTOM_CFG_EXTRA = ("cache: { provider: { name: 'custom-live', entrypoint: './src/custom-cache-provider.mjs', "
                    "config: { prefix: 'cp', maxAge: 30 } } }")
MEM_CFG_EXTRA = "cache: { provider: { entrypoint: 'astro/cache/memory', config: { max: 2, query: { include: ['a', 'b'] } } } }"

CUSTOM_PAGE = ("---\nexport const prerender = false;\nAstro.cache.set({ maxAge: 30, tags: ['live'] });\n"
               "const id = crypto.randomUUID();\n---\n<p id=\"id\">{id}</p>\n")
CUSTOM_INV = ("export const prerender = false;\nexport const GET = async (ctx) => {\n"
              "  await ctx.cache.invalidate({ tags: ['live'] });\n"
              "  return new Response('inv-ok');\n};\n")
MEM_PAGE = ("---\nexport const prerender = false;\nAstro.cache.set({ maxAge: 60, tags: ['mem'] });\n"
            "const id = crypto.randomUUID();\n---\n<p id=\"id\">{id}</p>\n")


def _proj_blood_headers(h):
    return {k: h.get(k) for k in SEL_HDRS}


def suites():
    s = Site("rt-r6-cache-utils", {"src/pages/api/cache.blood": build_blood_source()}, output="server")
    su = Suite(s, "rt_r6_cache_utils", "rt/src/cache_utils.blood + cache_key U10 cache provider & provider-utils")

    p_cust = fixed_port(__name__, 0)
    p_mem = fixed_port(__name__, 1)
    twins = [
        AstroServer("rt-r6-cache-custom", {
            "src/custom-cache-provider.mjs": CUSTOM_PROVIDER_MJS,
            "src/pages/live.astro": CUSTOM_PAGE,
            "src/pages/api/inv.js": CUSTOM_INV,
        }, p_cust, extra=", " + CUSTOM_CFG_EXTRA),
        AstroServer("rt-r6-cache-mem", {"src/pages/mem.astro": MEM_PAGE}, p_mem, extra=", " + MEM_CFG_EXTRA),
    ]

    cache = {}

    def expected():
        if "a" not in cache:
            spec = {"pathsTag": PATHS_TAG, "ccCases": CC_CASES, "condCases": COND_CASES, "tagCases": TAG_CASES,
                    "provNormCases": PROV_NORM_CASES, "ruleCases": RULE_CASES, "dhCases": DH_CASES,
                    "seqCases": CACHE_SEQ_CASES, "initHdrCases": INITIAL_HDR_CASES, "selHdrs": SEL_HDRS,
                    "keyPairs": CACHE_KEY_PAIRS}
            env = dict(ENV, SPEC_JSON=json.dumps(spec, ensure_ascii=False))
            r = subprocess.run(["node", "--input-type=module", "-e", NODE_PURE], cwd=ASTRO_DIR, env=env,
                               capture_output=True, text=True, timeout=180)
            if r.returncode != 0:
                raise RuntimeError("cache oracle failed: " + r.stderr[-1500:])
            cache["a"] = json.loads(r.stdout)
        return cache["a"]

    def got(st):
        if "b" not in cache:
            resp = st.req("/api/cache")
            if resp.status != 200:
                raise RuntimeError("blood /api/cache %s: %s" % (resp.status, resp.text[:500]))
            cache["b"] = json.loads(resp.text)
        return cache["b"]

    def cmp_map(key, json_values=False, hdr_proj=False):
        def f(st):
            b, a = got(st)[key], expected()[key]
            if hdr_proj:
                b = {k: _proj_blood_headers(v) for k, v in b.items()}
            if json_values:
                b = {k: (json.loads(v) if isinstance(v, str) else v) for k, v in b.items()}
            if b == a:
                return True, "equal (%d entries)" % len(a)
            diffs = {k: [b.get(k), a.get(k)] for k in (set(a) | set(b)) if b.get(k) != a.get(k)}
            return False, json.dumps(diffs, ensure_ascii=False)[:1500]
        return f

    su.t("pathTag exact prefix 'astro-path:' over unicode/spaces/query/empty paths", REF, "equal", cmp_map("pathTag"))
    su.t("buildCacheControlDirectives (maxAge/swr combos, extraDirectives, undefined when empty) vs provider-utils.js", REF,
         "strings or null equal", cmp_map("ccDirectives"))
    su.t("setConditionalHeaders (Last-Modified toUTCString, ETag truthiness) into Headers", REF,
         "lowercased Headers entries equal", cmp_map("condHeaders"))
    su.t("normalizeTags + collectInvalidationTags (undefined, '', string, array, with/without path)", REF,
         "tag arrays equal", cmp_map("tags"))
    su.t("cache/utils.js normalizeCacheProviderConfig / normalizeRouteRuleCacheOptions / extractCacheRoutesFromRouteRules / cacheConfigToManifest", REF,
         "JS objects (undefined -> null) equal", cmp_map("cacheUtils", json_values=True))
    su.t("defaultSetHeaders (CDN-Cache-Control, Cache-Tag, Last-Modified, ETag)", REF, "Headers entries equal", cmp_map("defaultHeaders"))
    su.t("AstroCache.set option merging (last-write-wins scalars, most-recent lastModified, tag Set dedup, set(false) reset, LiveDataEntry cacheHint, isCacheActive)", REF,
         "options/tags/active snapshots equal", cmp_map("cacheSnapshots", json_values=True))
    su.t("applyCacheHeaders + provider setHeaders fallback to defaultSetHeaders + no-cache when Last-Modified/ETag without Cache-Control/Expires", REF,
         "selected headers equal (incl null for absent)", cmp_map("applyHeaders", hdr_proj=True))

    def custom_prov_check(st):
        b = got(st)["customProv"]
        a = expected()["customProv"]
        b2 = {k: (dict(v, headers=_proj_blood_headers(v["headers"])) if k.startswith("hc|") else v) for k, v in b.items()}
        if b2 == a:
            return True, "all %d custom provider checks equal" % len(a)
        diffs = {k: [b2.get(k), a.get(k)] for k in (set(a) | set(b2)) if b2.get(k) != a.get(k)}
        return False, json.dumps(diffs, ensure_ascii=False)[:1500]
    su.t("pluggable CacheProvider invalidate callback, AstroCache.invalidate CacheNotEnabled error, handleCache with/without onRequest and CDN-Cache-Control/Cache-Tag stripping", REF,
         "results, error names, and responses equal handler.js/cache.js", custom_prov_check)

    def cache_key_check(st):
        b, a = got(st)["cacheKey"], expected()["cacheKey"]
        hit_b = [b[str(i) + "A"] == b[str(i) + "B"] for i in range(len(CACHE_KEY_PAIRS))]
        hit_a = expected()["memKeyHit"]
        ok = b == a and hit_b == hit_a
        return ok, json.dumps({"keyDiffs": {k: [b.get(k), a.get(k)] for k in set(a) if b.get(k) != a.get(k)},
                               "bloodKeyHitVsMemoryHitMismatch": [(i, hit_b[i], hit_a[i]) for i in range(len(hit_a)) if hit_b[i] != hit_a[i]]})[:1200]
    su.t("cache_key matches WHATWG URLSearchParams normalized keys and real memoryProvider HIT equivalence (13 URL pairs)", REF,
         "exact normalized cache keys and empirical HIT equivalence", cache_key_check)

    MEM_EXPECTED = {
        "includeQuery": [
            {"st": 200, "x": "MISS", "body": "B1"},
            {"st": 200, "x": "HIT", "body": "B1"},
            {"st": 200, "x": "MISS", "body": "B3"},
            {"st": 200, "x": "HIT", "body": "B3"},
        ],
        "excludeEmpty": [
            {"st": 200, "x": "MISS", "body": "B1"},
            {"st": 200, "x": "MISS", "body": "B2"},
            {"st": 200, "x": "HIT", "body": "B1"},
        ],
        "sortFalse": [
            {"st": 200, "x": "MISS", "body": "B1"},
            {"st": 200, "x": "MISS", "body": "B2"},
            {"st": 200, "x": "HIT", "body": "B1"},
        ],
        "lru2": [
            {"st": 200, "x": "MISS", "body": "B1"},
            {"st": 200, "x": "MISS", "body": "B2"},
            {"st": 200, "x": "HIT", "body": "B1"},
            {"st": 200, "x": "MISS", "body": "B4"},
            {"st": 200, "x": "HIT", "body": "B1"},
            {"st": 200, "x": "MISS", "body": "B6"},
        ],
        "nonGet": [
            {"st": 200, "x": None, "body": "Bp1"},
            {"st": 200, "x": None, "body": "Bp2"},
        ],
        "inval": [
            {"st": 200, "x": "MISS", "body": "Ba"},
            {"st": 200, "x": "MISS", "body": "Bb"},
            {"inv": True},
            {"st": 200, "x": "MISS", "body": "Ba2"},
            {"st": 200, "x": "HIT", "body": "Bb"},
            {"inv": True},
            {"st": 200, "x": "MISS", "body": "Bb3"},
        ],
    }

    def mem_provider_check(st):
        m = expected()["mem"]
        diffs = {}
        for k, exp in MEM_EXPECTED.items():
            if m[k] != exp:
                diffs[k] = [m[k], exp]
        if m["conflict"].get("name") != "CacheQueryConfigConflict":
            diffs["conflict"] = m["conflict"]
        if not expected()["memPkgSame"]:
            diffs["memPkgSame"] = expected()["memPkgSame"]
        return (not diffs), json.dumps(diffs or "memoryProvider custom configs all match")[:1500]
    su.t("astro/cache/memory memoryProvider custom config (query.include, exclude: [], sort: false, max:2 LRU recency, invalidate by tag/path, non-GET bypass, CacheQueryConfigConflict, package export identity)", REF,
         "direct memoryProvider sequences match expected and config conflict throws CacheQueryConfigConflict", mem_provider_check)

    def custom_entrypoint_live(st):
        t = twins[0]
        out = {}
        r1 = t.req("/live")
        b1 = r1.text
        r2 = t.req("/live")
        seen1 = t.req("/api/seen")
        rinv = t.req("/api/inv")
        seen2 = t.req("/api/seen")
        r3 = t.req("/live")
        out["miss"] = [r1.status, r1.h("x-prov"), r1.h("x-prov-state"), r1.h("x-setheaders"),
                       r1.h("cdn-cache-control") or None, r1.h("cache-tag") or None]
        out["hit"] = [r2.status, r2.h("x-prov"), r2.h("x-prov-state"), r2.text == b1]
        out["seen1"] = json.loads(seen1.text) if seen1.status == 200 else seen1.text[:200]
        out["inv"] = [rinv.status, rinv.text]
        out["seen2"] = json.loads(seen2.text) if seen2.status == 200 else seen2.text[:200]
        out["afterInv"] = [r3.status, r3.h("x-prov-state"), r3.text != b1]
        ok = (out["miss"] == [200, "cp", "MISS", "cp", None, None]
              and out["hit"] == [200, "cp", "HIT", True]
              and out["seen1"] == {"invalidations": 0, "seenConfig": {"prefix": "cp", "maxAge": 30}}
              and out["inv"] == [200, "inv-ok"]
              and out["seen2"] == {"invalidations": 1, "seenConfig": {"prefix": "cp", "maxAge": 30}}
              and out["afterInv"] == [200, "MISS", True])
        return ok, json.dumps(out)[:1200]
    su.t("live Astro config.cache.provider custom entrypoint: factory config passed, onRequest MISS/HIT, custom setHeaders called, CDN headers stripped, ctx.cache.invalidate calls custom provider.invalidate by tag", REF,
         "MISS(cp) -> HIT(cp, same body) -> invalidate(tags:['live']) -> fresh MISS, config {prefix:'cp',maxAge:30} passed to factory", custom_entrypoint_live)

    def mem_live(st):
        t = twins[1]
        paths = ["/mem?b=2&a=1&c=9", "/mem?b=2&a=1&c=8", "/mem?b=2&a=1", "/mem?b=2&a=9"]
        rows = []
        for p in paths:
            r = t.req(p)
            rows.append((r.status, r.h("x-astro-cache"), r.text))
        bodies = [x[2] for x in rows]
        xs = [x[1] for x in rows]
        ok = (all(x[0] == 200 for x in rows)
              and xs == ["MISS", "HIT", "HIT", "MISS"]
              and bodies[1] == bodies[0] and bodies[2] == bodies[0] and bodies[3] != bodies[0])
        return ok, json.dumps({"xs": xs, "same01": bodies[0] == bodies[1], "same02": bodies[0] == bodies[2], "new3": bodies[3] != bodies[0]})
    su.t("live Astro config.cache.provider 'astro/cache/memory' with custom config (max:2, query.include:['a','b']) wired via vite-plugin virtual module and manifest", REF,
         "query.include drops c so same a&b HITs, changing a MISSes; X-Astro-Cache sequence MISS,HIT,HIT,MISS", mem_live)

    orig_run = su.run

    def wrapped_run():
        try:
            ok_all = True
            for t in twins:
                if not t.build():
                    ok_all = False
                    break
            if ok_all:
                for t in twins:
                    if not t.start():
                        break
            orig_run()
        finally:
            for t in twins:
                t.stop()
                shutil.rmtree(t.dir, ignore_errors=True)

    su.run = wrapped_run
    return [su]
